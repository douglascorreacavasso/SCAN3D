import sys, math, re, json, hashlib, importlib.util, argparse
from pathlib import Path
from itertools import combinations
import cv2, numpy as np
from scan3d import fotogrametria as BASE
from scan3d import modelagem
# R3 helpers, only geometry/render functions used with NEW inputs; benchmark main is never called.
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def hashfile(x): return hashlib.sha256(Path(x).read_bytes()).hexdigest()
def gitblob(x):
    b=Path(x).read_bytes(); return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def camera(yaw,elev,radius):
    yaw,elev=np.radians([yaw,elev]); C=radius*np.array([np.sin(yaw)*np.cos(elev),np.sin(elev),np.cos(yaw)*np.cos(elev)])
    z=-C/np.linalg.norm(C); x=np.cross(z,[0,1,0]);x/=np.linalg.norm(x);y=np.cross(z,x);R=np.stack([x,y,z]); t=-R@C
    return C,R,t

def graph(seed,kind):
    rng=np.random.default_rng(seed); size=640; focal=576.
    K=np.array([[focal,0,size/2],[0,focal,size/2],[0,0,1.]])
    poses=[camera(yaw,ele,210+seed%3*8) for yaw,ele in [(0,3),(-28,-6),(26,10),(52,-4)]]
    if kind=='island':
        groups=[(140+(seed%5),[0,1]),(70+(seed%7),[1,2,3])]
    elif kind=='healthy':
        groups=[(140,[0,1]),(80,[0,1,2,3])]
    else:
        groups=[(140,[0,1]),(55,[2,3])]
    points=[]; tracks=[]; kp=[[] for _ in poses]
    for count,seen in groups:
        for P in rng.uniform([-38,-34,-27],[38,34,27],(count,3)):
            tr={}
            for i in seen:
                C,R,t=poses[i]; uv,_=cv2.projectPoints(P.reshape(1,3),cv2.Rodrigues(R)[0],t,K,None)
                tr[i]=len(kp[i]);kp[i].append(uv.reshape(2))
            points.append(P); tracks.append(tr)
    kp=[np.float32(x) for x in kp]
    cas={}
    cv2.setRNGSeed(seed)
    for i,j in combinations(range(4),2):
        pares=np.array([(t[i],t[j]) for t in tracks if i in t and j in t],dtype=np.int64)
        if len(pares)<25: continue
        # same native homography scorer (true projected data, no asserted artificial ratio)
        _,inl=cv2.findHomography(kp[i][pares[:,0]],kp[j][pares[:,1]],cv2.RANSAC,4.)
        h=float(inl.sum()/len(pares)) if inl is not None else 1.
        cas[(i,j)]=dict(pares=pares,razao_h=h)
    return kp,tracks,cas,poses,focal

def run_graph(mod,data,seed):
    kp,tracks,cas,poses,focal=data
    cv2.setRNGSeed(seed)
    fotos=[]
    for i in range(4):
        f=mod.Foto(np.zeros((640,640,3),np.uint8),np.ones((640,640),np.uint8),f'cam{i}','fotos')
        f.kp=kp[i].copy(); fotos.append(f)
    cena=mod.Cena(fotos,[dict(tr) for tr in tracks],{'fotos':focal},False)
    ini=cena.iniciar(cas)
    if ini is None: return dict(seed=None,registered=0,median_reprojection_px=None)
    cena.ajuste_de_feixes(voltas=30)
    new=[]
    while True:
        r=cena.registrar_proxima()
        if r is None: break
        new.append(r);cena.triangular_trilhas()
        cena.ajuste_de_feixes(voltas=20);cena.limpar_pontos()
    cena.triangular_trilhas();cena.ajuste_de_feixes(voltas=60);cena.limpar_pontos();cena.triangular_trilhas();cena.ajuste_de_feixes(voltas=40)
    errs=[cena.erro_px(i,X,k) for ti,X in cena.X.items() for i,k in cena.trilhas[ti].items() if fotos[i].registrada]
    return dict(seed=[int(x) for x in ini],registered=sum(f.registrada for f in fotos),added=[[int(x) for x in r] for r in new],triangulated=len(cena.X),median_reprojection_px=float(np.median(errs)) if errs else None)

def scene(helpers,dim,seed,n,elev):
    rng=np.random.default_rng(seed); textures=[]
    for i in range(6):
        tex=np.full((700,700,3),[55,105,145],np.uint8)
        for j in range(500):
            p=tuple(map(int,rng.integers(10,690,2))); c=tuple(map(int,rng.integers(15,190,3)));r=int(rng.integers(4,24))
            cv2.circle(tex,p,r,c,-1,cv2.LINE_AA)
            if j%7==0: cv2.line(tex,p,(min(699,p[0]+2*r),max(0,p[1]-r)),(215,160,60),2,cv2.LINE_AA)
        textures.append(tex)
    textures=np.stack(textures)
    return [helpers.frame(640,360*i/n,elev if i%2==0 else -elev,max(dim)*2.2,.9*640,np.array(dim),seed,textures) for i in range(n)]

def camera_count(r):
    if 'camera_count' in r:return r['camera_count']
    c=0
    for s in r.get('log',[]):
        if s.startswith('começo:'):c=max(c,2)
        m=re.search(r'; (\d+) de \d+ fotos com câmera',s)
        if m:c=max(c,int(m.group(1)))
    return c

def main():
    ap=argparse.ArgumentParser();ap.add_argument('out');ap.add_argument('--repo',required=True);ap.add_argument('--candidate',required=True);ap.add_argument('--r3',required=True);a=ap.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    expected='f4ce9da89f3a45c68d6f11425973360f7f50272e'
    assert gitblob(Path(a.repo)/'scan3d/fotogrametria.py')==expected
    assert hashfile(a.candidate)=='19f7094a9b215dda8b5fa1f93b22072e22b2348272aeb02ec8fde066513ca068'
    helper=load('scan3d.r3_helper',a.r3); CAN=load('scan3d.fotogrametria_r4',a.candidate)
    assert helper.SOURCE=={p:gitblob(Path(a.repo)/p) for p in helper.SOURCE}
    cv2.setNumThreads(2)
    result=dict(source_pins=helper.SOURCE,candidate_sha256=hashfile(a.candidate),r3_helper_sha256=hashfile(a.r3),criteria_sha256=hashfile(Path(__file__).with_name('criterios.md')),benchmark_sha256=hashfile(__file__),opencv=cv2.__version__,numpy=np.__version__,worlds=[],photo_worlds=[])
    for seed,kind in [(73101,'island'),(73102,'island'),(73103,'healthy'),(73104,'unsupported')]:
        d=graph(seed,kind); b,c=run_graph(BASE,d,seed),run_graph(CAN,d,seed)
        gates={'no_camera_loss':c['registered']>=b['registered'],'reprojection_absolute':c['median_reprojection_px'] is not None and c['median_reprojection_px']<=2.,'reprojection_no_degrade':c['median_reprojection_px'] is not None and b['median_reprojection_px'] is not None and c['median_reprojection_px']<=b['median_reprojection_px']+.5}
        if kind=='island':gates['grow_viable_component']=c['registered']>=3 and c['registered']>=b['registered']+1
        elif kind=='healthy':gates['preserve_all']=b['registered']==c['registered']==4
        else:gates['preserve_seed_abstain']=b['registered']==c['registered']==2 and b['seed']==c['seed']
        rec=dict(seed=seed,kind=kind,pair_homography={f'{i}-{j}':dict(ratio=x['razao_h'],pairs=len(x['pares'])) for (i,j),x in d[2].items()},baseline=b,candidate=c,gates=gates);result['worlds'].append(rec);print(rec,flush=True)
    for seed,dim,n,elev in [(73201,[81.,72.,53.],10,14),(73202,[112.,57.,69.],12,18)]:
        vs=scene(helper,dim,seed,n,elev)
        cv2.imwrite(str(out/f'scene_{seed}.png'),vs[1][0])
        arms=[]
        for mod,label in [(BASE,'baseline'),(CAN,'candidate')]:
            cv2.setRNGSeed(seed);helper.FG=mod
            r=helper.auto(vs,np.array(dim),out/f'{seed}_{label}')
            r['camera_count_observed']=camera_count(r)
            arms.append(r)
        b,c=arms;bc,cc=b['camera_count_observed'],c['camera_count_observed'];okb='exception' not in b;okc='exception' not in c
        gates={'no_camera_loss':cc>=bc,'no_completion_loss':not okb or okc}
        if okb and okc:
            gates.update(camera_error_no_degrade=c['camera_relative_error_pct']<=b['camera_relative_error_pct']+2.,reprojection_no_degrade=c['reproj_median_component_px']<=b['reproj_median_component_px']+.5,dimension_no_degrade=c['max_dimension_error_pct']<=b['max_dimension_error_pct']+3.,volume_no_degrade=c['volume_error_pct']<=b['volume_error_pct']+5.,output_valid=c['gates']['exports'] and c['closed'] and c['finite'])
        rec=dict(seed=seed,dimensions_mm=dim,n_views=n,elev=elev,baseline=b,candidate=c,gain=cc>bc or(okc and not okb),gates=gates);result['photo_worlds'].append(rec);print('photo',seed,'base',bc,okb,'cand',cc,okc,'gates',gates,flush=True)
    result['graph_gate']=all(all(r['gates'].values()) for r in result['worlds'])
    result['photo_no_degrade']=all(all(r['gates'].values()) for r in result['photo_worlds'])
    result['photo_gain']=any(r['gain'] for r in result['photo_worlds'])
    result['candidate_gate']=result['graph_gate'] and result['photo_no_degrade'] and result['photo_gain']
    (out/'receipt.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print('SUMMARY',result['graph_gate'],result['photo_no_degrade'],result['photo_gain'],result['candidate_gate'],flush=True)
if __name__=='__main__':main()
