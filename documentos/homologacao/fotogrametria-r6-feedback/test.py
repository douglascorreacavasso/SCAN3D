from pathlib import Path
import importlib.util, copy, json, sys, hashlib
import numpy as np, cv2, scipy
from scan3d import fotogrametria as base
from diag import cam, textures, render, gitblob
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('scan3d.r6_candidate', ROOT/'fotogrametria.py')
cand=importlib.util.module_from_spec(spec);spec.loader.exec_module(cand)
SOURCE={'scan3d/fotogrametria.py':'f4ce9da89f3a45c68d6f11425973360f7f50272e','scan3d/contorno.py':'3a6c2b5e1d403d6f1048a889f747acc7cf81fcc7','scan3d/modelagem.py':'2bf39683dce27fcdff7a9b1e79eb9e2beaecb10c','qualidade/checkpoints.py':'7564aeda69ca5c620e8c8497295c4f2e427add8e'}
repo=Path(sys.argv[1]); out=Path(sys.argv[2]);out.mkdir(exist_ok=False)
checks={}; results={}
def ck(k,v):checks[k]=bool(v)
def counted(d):
 return d['pares_tentados']==sum(d[k] for k in ('homografia','essencial','pose','trilhas','sementes_aceitas')) and d['pares_tentados']<=min(12,d['pares_disponiveis'])
def make(kind,seed,dims,yaws):
 d=np.array(dims,float); tx=textures(seed,kind)
 poses=[cam(y,4 if i%2 else -3,max(d)*2.2) for i,y in enumerate(yaws)]
 imgs=[render(p,d,kind,tx) for p in poses]
 cv2.imwrite(str(out/f'{seed}_{kind}.png'),imgs[len(imgs)//2][0])
 return [base.Foto(im,mask,str(i),'fotos') for i,(im,mask) in enumerate(imgs)]
def failure(mod,fotos,seed):
 cv2.setRNGSeed(seed)
 try:
  mod.achar_cameras(copy.deepcopy(fotos),foco_rel=.9,foco_livre=False)
 except ValueError as e:
  return {'kind':type(e).__name__,'message':str(e),'code':getattr(e,'codigo',None),'diagnostic':getattr(e,'diagnostico',None)}
 return {'kind':'unexpected_success'}
def compare_seed(fotos,cas,trs,seed):
 def run(mod):
  cv2.setRNGSeed(seed)
  f=copy.deepcopy(fotos);c=mod.Cena(f,trs,{'fotos':576.})
  init=c.iniciar(cas)
  poses=[None if not x.registrada else [x.R.tolist(),x.t.tolist()] for x in f]
  return {'init':None if init is None else list(map(int,init)),'poses':poses,
          'points':{str(k):v.tolist() for k,v in c.X.items()},
          'diag':getattr(c,'diagnostico_semente',None)}
 a,b=run(base),run(cand);return a,b
cv2.setNumThreads(2)
ck('four_source_pins', {p:gitblob(repo/p) for p in SOURCE}==SOURCE)
blank=[base.Foto(np.full((640,640,3),120,np.uint8),np.ones((640,640),np.uint8),str(i),'fotos') for i in range(3)]
a,b=failure(base,blank,73600),failure(cand,blank,73600);results['blank']={'baseline':a,'candidate':b}
ck('blank_both_refuse',a['kind']=='ValueError' and b['kind']=='FalhaCaptura')
ck('blank_code',b['code']=='sem_pares' and b['diagnostic']==dict(pares_disponiveis=0,pares_tentados=0))
ck('blank_hint','sobreposição' in b['message'])
p=make('box',73601,[85,59,57],[-34,-17,0,17,34])
a,b=failure(base,p,73601),failure(cand,p,73601);results['planar']={'baseline':a,'candidate':b}
ck('planar_both_refuse',a['kind']=='ValueError' and b['kind']=='FalhaCaptura')
d=b.get('diagnostic') or {}
ck('planar_count',bool(d) and counted(d) and d['pares_tentados']>0 and d['homografia']==d['pares_tentados'])
ck('planar_specific_code',b['code']=='planaridade_dominante')
ck('planar_hint','canto' in b['message'] and 'outra face' in b['message'] and 'sobreposição' in b['message'])
e=make('ellipsoid',73602,[96,73,62],[-54,-36,-18,0,18,36,54])
cv2.setRNGSeed(73602);base.caracteristicas(e);cas=base.casar_todos(e); trs=base.trilhas(e,cas)
a,b=compare_seed(e,cas,trs,73602)
results['nonplanar']={'pairs':len(cas),'tracks':len(trs),'baseline_seed':a['init'],'candidate_seed':b['init'],'diagnostic':b['diag'],'exact_pose_and_points':a['poses']==b['poses'] and a['points']==b['points']}
ck('nonplanar_both_accept',a['init'] is not None and a['init']==b['init'])
ck('positive_identical_pose_points',a['poses']==b['poses'] and a['points']==b['points'])
ck('positive_count',counted(b['diag']) and b['diag']['sementes_aceitas']==1)
a,b=compare_seed(e,cas,[],73602)
d=b['diag'];err=cand._falha_semente(d)
results['no_tracks']={'baseline_seed':a['init'],'candidate_seed':b['init'],'diagnostic':d,'code':err.codigo,'message':str(err)}
ck('no_tracks_both_refuse',a['init'] is None and b['init'] is None and a['poses']==b['poses'] and a['points']==b['points'])
ck('tracks_count',counted(d) and d['trilhas']>0 and d['sementes_aceitas']==0)
ck('mixed_not_planar_only',err.codigo=='geometria_inicial_insuficiente' and 'poucas trilhas trianguladas' in str(err))
# Deliberately inconsistent seed correspondences, separate from image evidence.
rng=np.random.default_rng(73603); dummy=blank[:2]; dummy[0].kp=rng.uniform(90,550,(64,2)).astype(np.float32);dummy[1].kp=rng.uniform(90,550,(64,2)).astype(np.float32)
cas_bad={(0,1):dict(pares=np.stack([np.arange(64),np.arange(64)],1),razao_h=.3)}
a,b=compare_seed(dummy,cas_bad,[],73603);d=b['diag'];results['controlled_inconsistent']={'baseline_seed':a['init'],'candidate_seed':b['init'],'diagnostic':d}
ck('controlled_both_refuse',a['init'] is None and b['init'] is None)
ck('controlled_count',counted(d) and d['sementes_aceitas']==0)
ck('exception_compatible',issubclass(cand.FalhaCaptura,ValueError))
receipt=dict(versions=dict(cv2=cv2.__version__,np=np.__version__,scipy=scipy.__version__),source_pins=SOURCE,criteria_sha=hashlib.sha256((ROOT/'criterios.md').read_bytes()).hexdigest(),candidate_sha=hashlib.sha256((ROOT/'fotogrametria.py').read_bytes()).hexdigest(),checks=checks,passed=sum(checks.values()),total=len(checks),results=results)
(out/'receipt.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False))
print(json.dumps(receipt,indent=2,ensure_ascii=False),flush=True)
assert all(checks.values())
