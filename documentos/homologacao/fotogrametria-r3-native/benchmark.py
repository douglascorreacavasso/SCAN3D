import argparse, json, hashlib, time, math, sys, os
from pathlib import Path
import cv2, numpy as np, scipy, skimage
from scan3d import fotogrametria as FG
from scan3d import modelagem as M

PIN='198ff37ce1dbb61be6d3e388688fcc5c551c5ac1'
SOURCE={'scan3d/fotogrametria.py':'f4ce9da89f3a45c68d6f11425973360f7f50272e','scan3d/contorno.py':'3a6c2b5e1d403d6f1048a889f747acc7cf81fcc7','scan3d/modelagem.py':'2bf39683dce27fcdff7a9b1e79eb9e2beaecb10c','qualidade/checkpoints.py':'7564aeda69ca5c620e8c8497295c4f2e427add8e'}
def gitblob(d): return hashlib.sha1(b'blob '+str(len(d)).encode()+b'\0'+d).hexdigest()
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def unit(x): return x/np.linalg.norm(x)
def frame(size, yaw, el, radius, focal, dim, seed, texture):
    # camera convention: x right, y down, z forward. World y up.
    a,e=np.radians([yaw,el])
    C=radius*np.array([np.sin(a)*np.cos(e),np.sin(e),np.cos(a)*np.cos(e)])
    z=unit(-C); x=unit(np.cross(z,[0,1,0])); y=np.cross(z,x); R=np.stack([x,y,z]); t=-R@C
    K=np.array([[focal,0,size/2],[0,focal,size/2],[0,0,1.]])
    yy,xx=np.mgrid[0:size,0:size]; rays=np.stack([(xx-size/2)/focal,(yy-size/2)/focal,np.ones_like(xx)],axis=-1)@R
    half=np.asarray(dim)/2
    with np.errstate(divide='ignore',invalid='ignore'):
        t1=(-half-C)/rays; t2=(half-C)/rays; near=np.minimum(t1,t2); far=np.maximum(t1,t2)
    n=np.max(near,axis=-1); f=np.min(far,axis=-1)
    m=(n>0)&(n<=f)&np.isfinite(n)
    P=C+rays*np.where(m,n,0)[...,None]
    side=np.argmax(near,axis=-1); img=np.full((size,size,3),248,np.uint8)
    for k in range(3):
        j,l=[i for i in range(3) if i!=k]
        # face coordinates fixed in world, independent of view
        U=np.float32((P[...,j]/dim[j]+.5)*(texture.shape[-2]-1))
        V=np.float32((P[...,l]/dim[l]+.5)*(texture.shape[-3]-1))
        for sign in [-1,1]:
            sel=m&(side==k)&((P[...,k]*sign)>0)
            tex=texture[k*2+int(sign>0)]
            col=cv2.remap(tex,U,V,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
            img[sel]=col[sel]
    return img,m.astype(np.uint8),C,R,t,K

def scene(dim, seed, size=640):
    rng=np.random.default_rng(seed); textures=[]
    for i in range(6):
        tex=np.full((700,700,3),[65,90,135],np.uint8)
        for j in range(450):
            p=tuple(map(int,rng.integers(10,690,2))); c=tuple(map(int,rng.integers(15,185,3)))
            r=int(rng.integers(4,24))
            cv2.circle(tex,p,r,c,-1,cv2.LINE_AA)
            if j%9==0: cv2.line(tex,p,(min(699,p[0]+2*r),max(0,p[1]-r)),(210,170,60),2,cv2.LINE_AA)
        textures.append(tex)
    textures=np.stack(textures)
    # 8 azimuths, alternating elevation +/-, balanced for exact Y-up
    return [frame(size, yaw, 8 if i%2==0 else -8, max(dim)*2.15, .9*size, np.array(dim),seed,textures)
            for i,yaw in enumerate(range(0,360,45))]
def volume(m):
    v=np.asarray(m.v,dtype=float); f=np.asarray(m.f)
    a,b,c=v[f[:,0]],v[f[:,1]],v[f[:,2]]
    return abs(float(np.einsum('ij,ij->i',a,np.cross(b,c)).sum()/6))
def measure(m,dim):
    est=np.sort(np.ptp(m.v,axis=0)); truth=np.sort(dim)
    ve=abs(volume(m)/np.prod(dim)-1)
    return dict(dimensions_sorted_mm=est.tolist(),truth_sorted_mm=truth.tolist(),max_dimension_error_pct=float(max(abs(est/truth-1))*100),volume_mm3=volume(m),truth_volume_mm3=float(np.prod(dim)),volume_error_pct=float(ve*100),closed=bool(m.fechada()),finite=bool(np.isfinite(m.v).all()),vertices=len(m.v),faces=len(m.f))

def calibrated(views,dim,seed):
    rng=np.random.default_rng(seed+900); P=[]
    for axis in range(3):
        for sign in [-1,1]:
            x=rng.uniform(-.49,.49,(100,3))*dim; x[:,axis]=sign*dim[axis]/2; P.extend(x)
    P=np.float64(P); tracks=[{} for _ in P]; photos=[]
    for i,(img,mask,C,R,t,K) in enumerate(views):
        f=FG.Foto(img,mask,f'vista{i}','fotos'); f.R=R; f.t=t
        uv,_=cv2.projectPoints(P,cv2.Rodrigues(R)[0],t,K,None); uv=uv.reshape(-1,2)
        # points on visible box face: its outward normal faces camera; corners excluded
        normal=np.zeros_like(P)
        for axis in range(3):
            sel=np.isclose(np.abs(P[:,axis]),dim[axis]/2); normal[sel,axis]=np.sign(P[sel,axis])
        seen=((C-P)*normal).sum(1)>0
        ids=np.flatnonzero(seen)
        f.kp=uv[ids].astype(np.float32); photos.append(f)
        for j,p in enumerate(ids): tracks[p][i]=j
    selected=[j for j,tr in enumerate(tracks) if len(tr)>=2]
    cena=FG.Cena(photos,[tracks[j] for j in selected],{'fotos':views[0][-1][0,0]})
    n=cena.triangular_trilhas()
    errs=np.array([np.linalg.norm(x-P[selected[t]]) for t,x in cena.X.items()])
    m,r=FG.reconstruir(cena,{'altura_mm':dim[1]},res=72)
    met=measure(m,dim); met.update(triangulated=n,eligible=len(selected),coverage=n/len(selected),median_error_mm=float(np.median(errs)),p95_error_mm=float(np.percentile(errs,95)),n_views=len(views),step_mm=r['passo_mm'])
    met['gates']={'triangulation_coverage':met['coverage']>=.9,'triangulation_median':met['median_error_mm']<=.001,'triangulation_p95':met['p95_error_mm']<=.005,'dimensions':met['max_dimension_error_pct']<=8,'volume':met['volume_error_pct']<=20,'closed_finite':met['closed'] and met['finite']}
    return met

def similarity(A,B):
    ma,mb=A.mean(0),B.mean(0); a,b=A-ma,B-mb
    U,S,Vt=np.linalg.svd(b.T@a/len(A)); D=np.eye(3); D[2,2]=np.linalg.det(U@Vt)
    R=U@D@Vt; s=np.sum(S*np.diag(D))/(a*a).sum(1).mean()
    return s,R,mb-s*R@ma

def auto(views,dim,out):
    log=[]; fotos=[]
    for i,(im,m,C,R,t,K) in enumerate(views):
        yy,xx=np.nonzero(m); x0,y0=max(0,int(xx.min()-15)),max(0,int(yy.min()-15))
        fotos.append(dict(imagem=im,nome=f'vista{i}',caixa=[x0,y0,int(xx.max()+16-x0),int(yy.max()+16-y0)]))
    try:
        malha,rel,cena=FG.escanear(fotos,medidas={'altura_mm':dim[1]},pasta_saida=str(out),res=72,ao_progredir=lambda s:(log.append(s),print(s,flush=True)))
        met=measure(malha,dim); names={c['nome']:np.array(c['centro_mm']) for c in rel['cameras_mm']}
        ids=[i for i in range(len(views)) if f'vista{i}' in names]
        A=np.array([names[f'vista{i}'] for i in ids]); B=np.array([views[i][2] for i in ids])
        s,R,t=similarity(A,B); ec=np.linalg.norm(s*A@R.T+t-B,axis=1)
        relpos=float(np.median(ec)/np.linalg.norm(B-B.mean(0),axis=1).mean()*100)
        median=rel['cameras']['ajuste']['erro_mediano_px_depois']
        files={p.name:dict(size=p.stat().st_size,sha256=sha(p)) for p in out.glob('*') if p.is_file()}
        met.update(camera_count=len(ids),camera_relative_error_pct=relpos,reproj_median_component_px=median,files=files,log=log)
        met['gates']={'cameras':len(ids)>=6,'camera_relative_error':relpos<=5,'reprojection':median<=2,'dimensions':met['max_dimension_error_pct']<=15,'volume':met['volume_error_pct']<=25,'closed_finite':met['closed'] and met['finite'],'exports':all(f'escaneado.{ext}' in files for ext in ('stl','obj','ply','json'))}
        return met
    except Exception as e:
        return dict(exception=type(e).__name__,reason=str(e),log=log,gates={'native_pipeline_completed':False})
def negative(view,out):
    im,m,*_=view
    yy,xx=np.nonzero(m); x0,y0=int(xx.min()-15),int(yy.min()-15)
    f=[dict(imagem=im.copy(),nome=f'dup{i}',caixa=[x0,y0,int(xx.max()+16-x0),int(yy.max()+16-y0)]) for i in range(3)]
    try:
        FG.escanear(f,medidas={'altura_mm':64},pasta_saida=str(out),res=48)
        return dict(gates={'identical_view_rejected':False,'no_mesh_export':not out.exists()})
    except ValueError as e:
        return dict(reason=str(e),gates={'identical_view_rejected':True,'no_mesh_export':not out.exists() or not any(out.glob('*.stl'))})

def main():
    ap=argparse.ArgumentParser();ap.add_argument('out');ap.add_argument('--repo',required=True);args=ap.parse_args()
    out=Path(args.out); out.mkdir(parents=True,exist_ok=False)
    pins={p:gitblob((Path(args.repo)/p).read_bytes()) for p in SOURCE}; assert pins==SOURCE,(pins,SOURCE)
    cv2.setNumThreads(2); cv2.setRNGSeed(901)
    dims=[np.array([96.,64.,48.]),np.array([74.,103.,57.])]; seeds=[13701,13702]
    receipt=dict(source_commit=PIN,source_pins=pins,criteria_sha=sha(Path(__file__).with_name('criterios.md')),benchmark_sha=sha(__file__),versions=dict(opencv=cv2.__version__,scipy=scipy.__version__,numpy=np.__version__,skimage=skimage.__version__,python=sys.version),calibrated=[],auto=None,negative=None)
    a=None
    for k,(dim,seed) in enumerate(zip(dims,seeds)):
        vs=scene(dim,seed)
        if k==0: a=vs
        cv2.imwrite(str(out/f'scene{k}_view.png'),vs[1][0])
        print('calibrated',k,flush=True)
        r=calibrated(vs,dim,seed);print(r,flush=True);receipt['calibrated'].append(r)
    receipt['auto']=auto(a,dims[0],out/'native')
    receipt['negative']=negative(a[0],out/'negative')
    receipt['total_gates']=sum(len(v['gates']) for v in receipt['calibrated']+[receipt['auto'],receipt['negative']])
    receipt['gates_passed']=sum(sum(v['gates'].values()) for v in receipt['calibrated']+[receipt['auto'],receipt['negative']])
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(receipt,indent=1,ensure_ascii=False),flush=True)
if __name__=='__main__': main()
