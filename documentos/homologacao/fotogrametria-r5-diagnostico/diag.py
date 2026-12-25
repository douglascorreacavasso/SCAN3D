from pathlib import Path
import itertools, collections, argparse, json, hashlib, inspect, sys, math
import numpy as np, cv2, scipy
from scan3d import fotogrametria as FG
from scan3d import contorno, modelagem
SOURCE={'scan3d/fotogrametria.py':'f4ce9da89f3a45c68d6f11425973360f7f50272e','scan3d/contorno.py':'3a6c2b5e1d403d6f1048a889f747acc7cf81fcc7','scan3d/modelagem.py':'2bf39683dce27fcdff7a9b1e79eb9e2beaecb10c','qualidade/checkpoints.py':'7564aeda69ca5c620e8c8497295c4f2e427add8e'}
def gitblob(p):
 b=Path(p).read_bytes();return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def cam(yaw,el,rad,size=640):
 a,e=np.radians([yaw,el]);C=rad*np.array([np.sin(a)*np.cos(e),np.sin(e),np.cos(a)*np.cos(e)]); z=-C/np.linalg.norm(C);x=np.cross(z,[0,1,0]);x/=np.linalg.norm(x);y=np.cross(z,x); R=np.stack([x,y,z]);t=-R@C
 return C,R,t,np.array([[.9*size,0,size/2],[0,.9*size,size/2],[0,0,1.]])
def intersect(pix,pose,dim,kind):
 C,R,t,K=pose; p=np.asarray(pix,np.float64)
 rays=np.stack([(p[...,0]-K[0,2])/K[0,0],(p[...,1]-K[1,2])/K[1,1],np.ones(p.shape[:-1])],axis=-1)@R
 h=dim/2
 if kind=='box':
  with np.errstate(divide='ignore',invalid='ignore'):
   a=(-h-C)/rays;b=(h-C)/rays;near=np.minimum(a,b);far=np.maximum(a,b)
  q=np.max(near,axis=-1);f=np.min(far,axis=-1);m=(q>0)&(q<=f)&np.isfinite(q);side=np.argmax(near,axis=-1)
 else:
  a=np.sum((rays/h)**2,axis=-1); b=2*np.sum(C*rays/h**2,axis=-1);c=np.sum((C/h)**2)-1;delta=b*b-4*a*c
  q=(-b-np.sqrt(np.maximum(delta,0)))/(2*a); m=(delta>=0)&(q>0);side=np.zeros(q.shape,np.int32)
 P=C+rays*np.where(m,q,0)[...,None]
 return P,m,side
def textures(seed,kind):
 rng=np.random.default_rng(seed);n=6 if kind=='box' else 1; texs=[]
 for i in range(n):
  tex=np.full((840,840,3),[70,120,155],np.uint8)
  for j in range(900):
   p=tuple(map(int,rng.integers(5,835,2)));col=tuple(map(int,rng.integers(15,230,3)));r=int(rng.integers(3,23))
   if j%4: cv2.circle(tex,p,r,col,-1,cv2.LINE_AA)
   else: cv2.rectangle(tex,p,(min(839,p[0]+r),min(839,p[1]+2*r)),col,-1)
   if j%11==0:cv2.line(tex,p,(min(839,p[0]+2*r),max(0,p[1]-r)),(20,60,220),2,cv2.LINE_AA)
  texs.append(tex)
 return np.stack(texs)
def render(pose,dim,kind,tx):
 y,x=np.mgrid[:640,:640];P,m,side=intersect(np.stack([x,y],-1),pose,dim,kind);im=np.full((640,640,3),247,np.uint8)
 if kind=='box':
  for k in range(3):
   a,b=[i for i in range(3) if i!=k]
   u=np.float32((P[...,a]/dim[a]+.5)*839);v=np.float32((P[...,b]/dim[b]+.5)*839)
   for s in [-1,1]:
    sel=m&(side==k)&(P[...,k]*s>0);rgb=cv2.remap(tx[k*2+int(s>0)],u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT);im[sel]=rgb[sel]
 else:
  norm=P/(dim/2); u=np.float32((np.arctan2(norm[...,2],norm[...,0])/(2*np.pi)+.5)*839);v=np.float32((np.arcsin(np.clip(norm[...,1],-1,1))/np.pi+.5)*839);rgb=cv2.remap(tx[0],u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP);im[m]=rgb[m]
 return im,m.astype(np.uint8)
def truth(fa,fb,pa,pb,dim,kind,pares):
 if pares is None or len(pares)==0:return dict(total=0,visible=0,consistent=0,discrepant=0,source_miss=0,occluded_or_outside=0,p50_visible_px=None,p95_visible_px=None)
 pairs=np.asarray(pares).reshape(-1,2); P,src,_=intersect(fa.kp[pairs[:,0]],pa,dim,kind)
 C,R,t,K=pb;Q=P@R.T+t;uv=(Q[:,:2]/np.maximum(Q[:,2:],1e-9))*K[0,0]+K[:2,2]
 P2,m2,_=intersect(uv,pb,dim,kind)
 # 0.02 mm depth tolerance only to discriminate near/far analytic surface at exact subpixel
 visible=src&m2&(Q[:,2]>0)&((uv>=0)&(uv<640)).all(1)&(np.linalg.norm(P-P2,axis=1)<=.02)
 err=np.linalg.norm(uv-fb.kp[pairs[:,1]],axis=1)[visible]
 return dict(total=len(pairs),visible=int(visible.sum()),consistent=int((err<=3).sum()),discrepant=int((err>3).sum()),source_miss=int((~src).sum()),occluded_or_outside=int((src&~visible).sum()),p50_visible_px=float(np.percentile(err,50)) if len(err) else None,p95_visible_px=float(np.percentile(err,95)) if len(err) else None)
def one(seed,dim,kind,yaws,out):
 dim=np.array(dim,np.float64);cv2.setRNGSeed(seed); poses=[cam(y,5 if i%2 else -5,max(dim)*2.15) for i,y in enumerate(yaws)]; tx=textures(seed,kind)
 imgs=[render(p,dim,kind,tx) for p in poses]
 fotos=[FG.Foto(im,m,str(i),'fotos') for i,(im,m) in enumerate(imgs)]
 cv2.imwrite(str(out/f'{seed}_{kind}.png'),imgs[3][0]);FG.caracteristicas(fotos)
 pairs={}; seed_rows=[]; current={}; calls={}; counters=collections.Counter()
 def tr_match(fr,event,arg):
  if event=='return':
   loc=fr.f_locals;fa,fb=loc['fa'],loc['fb'];i,j=int(fa.nome),int(fb.nome);prs=loc.get('pares')
   rec={'ratio_forward':len(loc.get('ida',{})),'ratio_reverse':len(loc.get('volta',{})),'reciprocal':0 if prs is None else len(prs),'fundamental_inlier':int(np.asarray(loc.get('ok',[])).sum()) if 'ok' in loc and loc['ok'] is not None else None,'homography_ratio':None if arg is None else arg['razao_h'],'accepted_pair':arg is not None}
   rec['truth_reciprocal']=truth(fa,fb,poses[i],poses[j],dim,kind,prs)
   rec['truth_F']=None if arg is None else truth(fa,fb,poses[i],poses[j],dim,kind,arg['pares'])
   pairs[f'{i}-{j}']=rec
  return tr_match
 def tr_seed(fr,ev,arg):
  if ev=='line':
   l=fr.f_lineno;loc=fr.f_locals
   if l==300:
    current.clear();current.update(pair=[int(loc['i']),int(loc['j'])],homography=float(loc['r']['razao_h']),pair_matches=len(loc['r']['pares']),stage='attempt',tri={})
    seed_rows.append(current.copy()); current.clear(); current.update(seed_rows[-1])
   elif l==301:current['stage']='homography'
   elif l==307:current['stage']='essential_invalid'
   elif l==309:
    current['recoverPose_count']=int(loc['n']);current['essential_inliers']=int(np.asarray(loc['ok']).astype(bool).sum()) if loc['ok'] is not None else None
   elif l==310:current['stage']='cheirality'
   elif l==316:current['triangulated']=int(loc['novas'])
   elif l==317:current['stage']='seed_accepted'
   elif l==318:current['stage']='fewer_than_30_tracks'
   if l in [301,307,309,310,316,317,318]:seed_rows[-1].update(current)
  return tr_seed
 def tr_tri(fr,ev,arg):
  if ev=='line':
   l=fr.f_lineno
   if l==277:
    if len(fr.f_locals['regs'])>=2:counters['eligible']+=1
   elif l==278:counters['not_both_registered']+=1
   elif l==282:counters['dlt_invalid']+=1
   elif l==285:
    loc=fr.f_locals;X=loc['X'];self=loc['self']; behind=any((self.fotos[i].R@X+self.fotos[i].t)[2]<=1e-6 for i,_ in loc['regs']); counters['behind_camera' if behind else 'reprojection_gt4']+=1
   elif l==291:counters['parallax_lt2']+=1
   elif l==292:counters['accepted']+=1
  elif ev=='return':
   current['tri']=dict(counters);seed_rows[-1]['tri']=dict(counters);counters.clear()
  return tr_tri
 def tracer(fr,ev,arg):
  if ev!='call':return None
  if fr.f_code is FG._casar_par.__code__:return tr_match
  if fr.f_code is FG.Cena.iniciar.__code__:return tr_seed
  if fr.f_code is FG.Cena.triangular_trilhas.__code__:return tr_tri
  return None
 sys.settrace(tracer)
 try:
  matches=FG.casar_todos(fotos);tr=FG.trilhas(fotos,matches);cena=FG.Cena(fotos,tr,{'fotos':576.});ini=cena.iniciar(matches)
 finally:sys.settrace(None)
 for row in seed_rows:
  tri=row['tri']
  if tri:
   assert tri.get('eligible',0)==sum(tri.get(k,0) for k in ('dlt_invalid','behind_camera','reprojection_gt4','parallax_lt2','accepted')),row
   assert tri.get('accepted',0)==row.get('triangulated',0),row
 # independently tally raw matched edges vs eligible tracks; can be smaller/larger due transitive merges.
 seed_order=sorted(matches.items(),key=lambda kv:-len(kv[1]['pares'])*(1.2-min(1.,kv[1]['razao_h'])))
 return dict(seed=seed,kind=kind,dimensions=dim.tolist(),yaws=yaws,kps=[len(f.kp) for f in fotos],mask_pixels=[int(m.sum()) for _,m in imgs],total_pairs=len(pairs),accepted_pairs=len(matches),pair_stats=pairs,tracks=len(tr),track_lengths=dict(collections.Counter(str(len(x)) for x in tr)),ordered_candidate_pairs=[[int(i),int(j)] for (i,j),_ in seed_order],seed_stages=seed_rows,seed_found=None if ini is None else list(map(int,ini)),native_registered=sum(f.registrada for f in fotos))
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--repo',required=True);ap.add_argument('--out',required=True);a=ap.parse_args();out=Path(a.out);out.mkdir(exist_ok=False);actual={p:gitblob(Path(a.repo)/p) for p in SOURCE};assert actual==SOURCE
 cv2.setNumThreads(2)
 rec=dict(source_pins=actual,criteria_sha=sha(Path(__file__).with_name('criterios.md')),benchmark_sha=sha(__file__),versions=dict(cv2=cv2.__version__,np=np.__version__,scipy=scipy.__version__),scenes=[])
 for args in [(73501,[92,65,51],'box',list(range(-42,43,14))),(73502,[88,67,54],'ellipsoid',list(range(-48,49,16)))]:
  r=one(*args,out);rec['scenes'].append(r); print(r['kind'],r['accepted_pairs'],r['tracks'],r['seed_found'],r['seed_stages'],flush=True)
 (out/'receipt.json').write_text(json.dumps(rec,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
