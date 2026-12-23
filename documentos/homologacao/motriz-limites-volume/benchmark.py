"""Calibrated mathematical center-projection fixtures only."""
from pathlib import Path
import sys,os,json,types,subprocess,copy
import numpy as np
from PIL import Image,ImageDraw
D=Path(__file__).resolve().parent;r=Path(os.getenv("SCAN3D_REPO",D.parent));sys.path.insert(0,str(r))
from scan3d import revisao_virtual as B
from scan3d.limites_volume import limites
p=r/'scan3d/revisao_virtual_prev.py'
src=p.read_bytes() if p.exists() else subprocess.check_output(['git','-C',str(r),'show','88b9464f8a3f6d19ecb002946652152622235ea2:scan3d/revisao_virtual.py'])
A=types.ModuleType('scan3d.revisao_virtual_prev');A.__package__='scan3d';exec(compile(src,'previous.py','exec'),A.__dict__)
def shape(f,i):
 xs=range(-3,3+i);ys=range(-2,3+i);zs=range(-3,4)
 full={(x,y,z) for x in xs for y in ys for z in zs if f!=1 or not (x>=1 and y>=1)}
 if f==2:full|={(max(xs)+1,y,z) for y in [0] for z in [0,1]}
 # A sparse ray cover: choose one voxel in each required ray, union three axes.
 cover=set()
 for axes in ((0,1),(1,2),(0,2)):
  rays={}
  for q in sorted(full):rays.setdefault(tuple(q[a] for a in axes),q)
  cover.update(rays.values())
 assert cover<full
 return full,cover
def payload(points,i=0):
 scale=2+i%2;views=[]
 for axis in ['front','side','top']:
  m=np.zeros((80,80),np.uint8);cx=39+i;cy=41-i
  for x,y,z in points:
   u,v=(x,-y) if axis=='front' else (-z,-y) if axis=='side' else (x,z)
   m[cy+scale*v,cx+scale*u]=1
  views.append({'axis':axis,'mascara':m.tolist(),'pixels_per_unit':scale,'cx':cx,'cy':cy})
 return {'schema':'scan3d.virtual-volume-bounds/1','origem':'sintetica','modelo':'projecao_exata_centros_discretos','grid_shape':[17,17,17],'grid_min':[-8,-8,-8],'vistas':views}
def old_input(q):
 angles={'front':(0,0),'side':(90,0),'top':(0,90)}
 return {'schema':'scan3d.virtual-hull/1','origem':'sintetica','grid_shape':q['grid_shape'],'grid_min':q['grid_min'],'vistas':[{**{k:v for k,v in w.items() if k!='axis'},'yaw':angles[w['axis']][0],'pitch':angles[w['axis']][1]} for w in q['vistas']]}
rows=[];parities=0
for f in range(3):
 for i in range(3):
  full,cover=shape(f,i);q=payload(full,i);assert q==payload(cover,i)
  p=old_input(q);a=A.casca(p,motriz=True);b=B.casca(p,motriz=True);assert a==b;parities+=1;assert A.casca(p)==B.casca(p);parities+=1
  out=limites(q,motriz=True);assert out['estado']=='limites_discretos',out
  vol=out['volume_virtual'];forced=set(map(tuple,out['ocupacao_forcada']));excluded=set(map(tuple,out['ocupacao_excluida']));unknown=set(map(tuple,out['ocupacao_indeterminada']))
  assert not forced&excluded and not forced&unknown and not excluded&unknown and len(forced|excluded|unknown)==17**3
  assert payload(forced|unknown,i)==q # upper set attains all required foreground rays
  for label,truth in [('full',full),('ray_cover',cover)]:
   assert forced<=truth and not excluded&truth and vol['inferior']<=len(truth)<=vol['superior']
   assert vol['ponto'] is None,vol
   rows.append(dict(family=f,variant=i,kind=label,split='holdout' if i>=1 else 'calib',truth=len(truth),baseline=a.get('count'),baseline_state=a['estado'],baseline_abs_error=None if 'count' not in a else abs(a['count']-len(truth)),bounds=vol,forced=len(forced),excluded=len(excluded),unknown=len(unknown)))
  if f==2 and i==2:
   (D/'example.json').write_text(json.dumps(q,separators=(',',':')))
   # Three exact center masks, plus analytic occupations of both models as 2D slice mosaic.
   sheet=Image.new('RGB',(480,140),(17,26,40));draw=ImageDraw.Draw(sheet)
   for j,v in enumerate(q['vistas']):
    m=Image.fromarray(np.array(v['mascara'],np.uint8)*255).convert('RGB')
    sheet.paste(m,(j*100+10,25));draw.text((j*100+10,5),v['axis'],fill='white')
   for j,pts in enumerate((full,cover)):
    k=np.zeros((17,17),np.uint8)
    for x,y,z in pts:
     if z==0:k[y+8,x+8]=255
    m=Image.fromarray(k).convert('RGB').resize((70,70),Image.Resampling.NEAREST);sheet.paste(m,(300+j*85,25));draw.text((300+j*85,5),('full','cover')[j],fill='white')
   sheet.save(D/'same-masks.png')
# Thin plane has unique matching center for all top/side rays; point volume identifiable.
plan={(x,y,0) for x in range(-3,4) for y in range(-2,3)};pl=limites(payload(plan),motriz=True)
assert pl['volume_virtual']=={'inferior':len(plan),'superior':len(plan),'ponto':len(plan)}
guards={}
p=payload(shape(0,1)[0])
def guard(n,q,flag=True):
 try:o=limites(q,motriz=flag);guards[n]=o.get('motivo','NOT_REJECTED')
 except ValueError as ex:guards[n]=str(ex)
guard('opt_in',p,False);guard('origin',dict(p,origem='real'));guard('semantics',dict(p,modelo='continuous'))
q=copy.deepcopy(p);q['vistas'][1]=q['vistas'][0];guard('duplicate',q)
q=copy.deepcopy(p);q['vistas'][0]['cx']=0;guard('clipped_grid',q)
q=copy.deepcopy(p);q['vistas'][0]['mascara'][0][0]=2;guard('nonbinary',q)
q=copy.deepcopy(p);q['vistas'][0]['mascara'][40][40]=1;guard('off_center_pixel',q)
q=copy.deepcopy(p);v=q['vistas'][0];v['mascara'][v['cy']-v['pixels_per_unit']*5][v['cx']]=1;guard('incompatible_ray',q)
q=copy.deepcopy(p);q['grid_min']=[-3,-8,-8];guard('truncated_hull',q)
assert all(v!='NOT_REJECTED' for v in guards.values()),guards
dep=str(Path(np.__file__).resolve().parent.parent)
code="""import sys,runpy
sys.path.insert(0,sys.argv.pop(1));sys.path.insert(0,sys.argv.pop(1));sys.argv=['scan3d.revisao_virtual',*sys.argv[1:]]
runpy.run_module('scan3d.revisao_virtual',run_name='__main__')
"""
q=subprocess.run([sys.executable,'-B','-I','-c',code,str(r),dep,'limites-volume',str(D/'example.json'),'--motriz'],capture_output=True,text=True)
assert q.returncode==0,q.stderr
assert json.loads(q.stdout)==limites(json.loads((D/'example.json').read_text()),motriz=True)
h=[v for v in rows if v['split']=='holdout']
metrics={'holdout_count':len(h),'interval_coverage':sum(v['bounds']['inferior']<=v['truth']<=v['bounds']['superior'] for v in h),'scalar_correct':sum(v['baseline']==v['truth'] for v in h),'scalar_abstained':sum(v['baseline'] is None for v in h),'ambiguous_point_none':sum(v['bounds']['ponto'] is None for v in h),'mean_interval_width':float(np.mean([v['bounds']['superior']-v['bounds']['inferior'] for v in h]))}
rec={'metrics':metrics,'cases':rows,'plane_identifiable':pl['volume_virtual'],'guards':guards,'previous_shell_default_parities':parities,'cli_api_parity':True,'scope':'finite exact orthographic voxel center model only'}
(D/'receipt.json').write_text(json.dumps(rec,indent=2));print(json.dumps({k:v for k,v in rec.items() if k!='cases'},indent=2))
assert metrics['interval_coverage']==12 and metrics['ambiguous_point_none']==12
