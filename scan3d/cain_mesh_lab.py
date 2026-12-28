'''SCAN3D synthetic geometric mesh repair laboratory only. No scanned people, devices or exports.'''
import argparse, hashlib, json, os, subprocess
from pathlib import Path
from collections import Counter
import numpy as np
from .modelagem import Malha
BRIDGE=Path(__file__).resolve().parent/'cain_repair'/'bridge.cjs'
SCHEMA='scan3d.cain-synthetic-mesh/1'
ACTIONS=['dedup','degenerate','compact','orient']
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def bridge(x):
 r=subprocess.run(['node',str(BRIDGE)],input=json.dumps(x,allow_nan=False),capture_output=True,text=True,check=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
 return json.loads(r.stdout)
def orient(v,f):
 q=f.copy();center=v[np.unique(f)].mean(0)
 for i,t in enumerate(q):
  a,b,c=v[t];d=float(np.dot(np.cross(b-a,c-a),(a+b+c)/3-center))
  if d<0:q[i]=t[::-1]
 return q
def reference(shape):
 if shape=='cube':
  v=np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]],np.float32)
  f=np.array([[0,1,2],[0,2,3],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[3,2,6],[3,6,7],[0,3,7],[0,7,4],[1,2,6],[1,6,5]])
 elif shape=='octahedron':
  v=np.array([[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]],np.float32)
  f=np.array([[0,2,4],[1,2,4],[1,3,4],[0,3,4],[0,2,5],[1,2,5],[1,3,5],[0,3,5]])
 else:raise ValueError('Synthetic shape only')
 return Malha(v,orient(v,f))
def fixture(shape,mask,seed,missing=False):
 if not isinstance(mask,list) or len(mask)!=4 or not all(type(x) is int and x in (0,1) for x in mask) or type(seed) is not int or not 0<=seed<=10**9 or type(missing) is not bool:raise ValueError('Synthetic brief')
 ref=reference(shape);v=ref.v.copy();f=ref.f.copy();i=seed%len(f)
 if mask[3]:f[i]=f[i][::-1]
 if mask[0]:f=np.vstack([f,f[(i+1)%len(f)]])
 if mask[1]:f=np.vstack([f,[0,0,1]])
 if mask[2]:v=np.vstack([v,[2,2,2]])
 if missing:f=np.delete(f,(i+2)%len(ref.f),axis=0)
 return Malha(v,f),ref
def topology(m):
 edges=Counter();directed=Counter()
 for tri in m.f.tolist():
  for i,j in [(tri[0],tri[1]),(tri[1],tri[2]),(tri[2],tri[0])]:
   edges[tuple(sorted((i,j)))]+=1;directed[(i,j)]+=1
 return edges,directed
def canon(m):
 # Coordinate triangles, preserving orientation up to cyclic order.
 return sorted(min(tuple(tuple(float(x) for x in m.v[j]) for j in [t[i],t[(i+1)%3],t[(i+2)%3]]) for i in range(3)) for t in m.f.tolist())
def oracle(m,ref):
 edges,directed=topology(m);closed=bool(edges) and all(n==2 for n in edges.values())
 opposite=all(directed[(i,j)]==1 and directed[(j,i)]==1 for i,j in edges)
 unique=len({tuple(sorted(t)) for t in m.f.tolist()})==len(m.f)
 deg=bool(len(m.f)) and bool((m.normais_faces()[1]>1e-7).all())
 used=len(np.unique(m.f))==len(m.v)
 analytic_area=24.0 if len(ref.v)==8 else 4*np.sqrt(3);analytic_volume=8.0 if len(ref.v)==8 else 4/3
 facts={'analytic_area':float(analytic_area),'analytic_volume':float(analytic_volume),'native_closed':m.fechada(),'oracle_closed':closed,'opposite_winding':opposite,'unique_faces':unique,'no_degenerate':deg,'all_vertices_used':used,'euler':int(len(m.v)-len(edges)+len(m.f)),'area':m.area(),'volume':m.volume(),'reference_area':ref.area(),'reference_volume':ref.volume(),'coordinates_exact':canon(m)==canon(ref)}
 ok=bool(closed and facts['native_closed'] and opposite and unique and deg and used and facts['euler']==2 and facts['coordinates_exact'] and abs(facts['area']-facts['reference_area'])<1e-6 and abs(facts['volume']-facts['reference_volume'])<1e-6 and abs(facts['area']-analytic_area)<1e-5 and abs(facts['volume']-analytic_volume)<1e-6)
 return facts,ok
def apply(m,path):
 v=m.v.copy();f=m.f.copy()
 for op in path:
  if op=='degenerate':
   z=v[f];f=f[np.linalg.norm(np.cross(z[:,1]-z[:,0],z[:,2]-z[:,0]),axis=1)>1e-7]
  elif op=='dedup':
   _,indices=np.unique(np.sort(f,axis=1),axis=0,return_index=True);f=f[np.sort(indices)]
  elif op=='compact':
   keep=np.unique(f);mapped=np.full(len(v),-1);mapped[keep]=np.arange(len(keep));v=v[keep];f=mapped[f]
  elif op=='orient':f=orient(v,f)
  else:raise ValueError('Unknown synthetic operation')
 return Malha(v,f)
def contract(mask,shape,seed,budget):
 actions=[{'id':'dedup','role':'dedup','requires':[[0,1,1]],'assign':[[0,0]],'delta':[]},{'id':'degenerate','role':'degenerate','requires':[[1,1,1]],'assign':[[1,0]],'delta':[]},{'id':'compact','role':'compact','requires':[[2,1,1],[1,0,0]],'assign':[[2,0]],'delta':[]},{'id':'orient','role':'orient','requires':[[3,1,1],[0,0,0],[1,0,0]],'assign':[[3,0]],'delta':[]}]
 return {'version':3,'id':'mesh-'+digest([shape,seed,mask])[:20],'goal':'plan','context':{'domain':'synthetic-mesh','initial':mask,'limits':[1]*4,'target':[[i,0,0] for i in range(4)],'actions':actions,'horizon':4},'constraints':{'budget':budget,'alternatives':3}}
def scope(shape,mask):return shape+'/'+''.join(map(str,mask))
def verify(r):
 if r.get('schema')!=SCHEMA or r.get('synthetic_only') is not True or r.get('export') is not False:raise ValueError('Scope')
 m,ref=fixture(r['shape'],r['mask'],r['seed']);q=contract(r['mask'],r['shape'],r['seed'],r['budget']);alt=r['alternative'];path=alt.get('path')
 if not isinstance(path,list) or not path or len(path)>4 or not all(x in ACTIONS for x in path) or not bridge({'op':'inspect','q':q,'alt':alt}):raise ValueError('Plan')
 facts,ok=oracle(apply(m,path),ref)
 if not ok or facts!=r['proof']:raise ValueError('Reference mismatch')
 copy=dict(r);h=copy.pop('sha256')
 if digest(copy)!=h:raise ValueError('Receipt')
 return True
def load(profile):
 if not profile.exists():return {'schema':'scan3d.cain-synthetic-profile/1','recipes':[],'graph':None,'neural':None}
 d=json.loads(profile.read_text(encoding='utf8'))
 if d.get('schema')!='scan3d.cain-synthetic-profile/1' or not isinstance(d.get('recipes'),list) or len(d['recipes'])>64 or not all(verify(r) for r in d['recipes']):raise ValueError('Foreign/corrupt profile')
 return d
def save(profile,d):
 profile.parent.mkdir(parents=True,exist_ok=True);tmp=profile.with_name(profile.name+'.tmp')
 with tmp.open('x',encoding='utf8') as f:json.dump(d,f,indent=2,allow_nan=False);f.flush();os.fsync(f.fileno())
 os.replace(tmp,profile)
def _run(profile,shape,mask,seed,budget=300,missing=False):
 profile=Path(profile);m,ref=fixture(shape,mask,seed,missing)
 if type(budget) is not int or not 16<=budget<=1500:raise ValueError('Budget')
 state=load(profile);descriptor=mask+[int(missing),min(len(m.f)/20,1),min(len(m.v)/12,1),min(len(topology(m)[0])/30,1)]
 nn=bridge({'op':'neural','descriptor':descriptor,'state':state['neural']});assert nn['classification']['status']=='cold_start' and nn['training']['status']=='cold_start'
 state['neural']=nn['state'] # empty cold-start only; synthetic labels excluded
 facts,ok=oracle(m,ref)
 if ok:return {'status':'native_preserved','proof':facts,'neural':'cold_start','samples':0}
 if missing:return {'status':'abstained_missing_evidence','neural':'cold_start','samples':0}
 q=contract(mask,shape,seed,budget);p=bridge({'op':'plan','q':q});context=scope(shape,mask)
 if not 0<=p['used']<=budget:raise ValueError('Planner budget')
 seen={'>'.join(r['alternative']['path']) for r in state['recipes'] if scope(r['shape'],r['mask'])==context}
 alts=[a for a in p['alternatives'] if '>'.join(a['path']) not in seen]
 if not alts:return {'status':'abstained_no_new_sequence','neural':'cold_start','samples':0,'planner_used':p['used']}
 prefs=bridge({'op':'prefs','graph':state['graph'],'context':shape,'paths':['>'.join(a['path']) for a in alts]});alts.sort(key=lambda a:(-prefs['>'.join(a['path'])],len(a['path'])))
 for alt in alts:
  facts,ok=oracle(apply(m,alt['path']),ref)
  if not ok:continue
  r={'schema':SCHEMA,'shape':shape,'mask':mask,'seed':seed,'alternative':alt,'proof':facts,'synthetic_only':True,'export':False,'budget':budget,'used':p['used']}
  r['sha256']=digest(r);assert verify(r)
  if len(state['recipes'])>=64:raise ValueError('Profile full')
  state['recipes'].append(r);save(profile,state)
  return {'status':'verified','receipt':r,'neural':'cold_start','samples':0}
 return {'status':'abstained_reference_mismatch','neural':'cold_start','samples':0}
def _feedback(profile,receipt,useful):
 profile=Path(profile);state=load(profile);matches=[r for r in state['recipes'] if r['sha256']==receipt]
 if type(useful) is not bool or len(matches)!=1:raise ValueError('Verified local receipt required')
 r=matches[0];out=bridge({'op':'feedback','graph':state['graph'],'context':r['shape'],'path':'>'.join(r['alternative']['path']),'receipt':receipt,'useful':useful})
 if out['status']=='recorded':state['graph']=out['graph'];save(profile,state)
 return out['status']
def locked(profile,fn,*args):
 p=Path(profile).resolve();p.parent.mkdir(parents=True,exist_ok=True);lock=p.with_name(p.name+'.lock')
 with lock.open('x',encoding='ascii') as f:f.write('SCAN3D-CAIN-R24')
 try:return fn(p,*args)
 finally:lock.unlink()
def run(profile,shape,mask,seed,budget=300,missing=False):return locked(profile,_run,shape,mask,seed,budget,missing)
def feedback(profile,receipt,useful):return locked(profile,_feedback,receipt,useful)
def main():
 p=argparse.ArgumentParser(description='Synthetic mesh lab; no object loading, device or printing')
 p.add_argument('--profile',type=Path,required=True);p.add_argument('--shape',choices=['cube','octahedron'],default='cube');p.add_argument('--defects',default='1111');p.add_argument('--seed',type=int,default=42);p.add_argument('--budget',type=int,default=300);p.add_argument('--missing',action='store_true');p.add_argument('--feedback');p.add_argument('--useful',choices=['yes','no']);a=p.parse_args()
 if a.feedback:
  if a.useful is None:p.error('explicit feedback required')
  r={'status':feedback(a.profile,a.feedback,a.useful=='yes')}
 else:r=run(a.profile,a.shape,[int(x) for x in a.defects],a.seed,a.budget,a.missing)
 print(json.dumps(r,indent=2,allow_nan=False))
if __name__=='__main__':main()
