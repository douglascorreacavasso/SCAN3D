"""Independent synthetic SCAN3D consumer gate: calibrated voxel centers and analytic masks."""
import json,os,sys,subprocess,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scan3d import modelagem,render
from scan3d.revisao_virtual import silhueta,casca
from scan3d.motriz_virtual.silhueta.motor import raster_union
ROOT=Path(__file__).resolve().parent
N6=[(-1,0,0),(1,0,0),(0,-1,0),(0,1,0),(0,0,-1),(0,0,1)]

def planar_cells(family,seed):
    n=2 if seed%2 else 3
    if family=="ring":
        return {(x,y) for x in range(-n,n+1) for y in range(-n,n+1) if abs(x)==n or abs(y)==n}
    if family=="cross":
        return {(x,y) for x in range(-n,n+1) for y in range(-n,n+1) if x==0 or abs(y)<=1}
    if family=="stair":
        return {(x,y) for x in range(-n,n+1) for y in range(-n, min(n, x+1)+1)}
    raise ValueError(family)
def extrude(cells,depth):
    # Independent construction: closed front/back tile faces and exposed perimeter walls.
    v=[];f=[];index={}
    def quad(points):
        ids=[]
        for p in points:
            if p not in index:index[p]=len(v);v.append(list(p))
            ids.append(index[p])
        f.extend([[ids[0],ids[1],ids[2]],[ids[0],ids[2],ids[3]]])
    z0,z1=-depth/2,depth/2
    for x,y in sorted(cells):
        X=x+1;Y=y+1
        quad([(x,y,z1),(X,y,z1),(X,Y,z1),(x,Y,z1)])
        quad([(x,y,z0),(x,Y,z0),(X,Y,z0),(X,y,z0)])
        if (x-1,y) not in cells:quad([(x,y,z0),(x,y,z1),(x,Y,z1),(x,Y,z0)])
        if (x+1,y) not in cells:quad([(X,y,z0),(X,Y,z0),(X,Y,z1),(X,y,z1)])
        if (x,y-1) not in cells:quad([(x,y,z0),(X,y,z0),(X,y,z1),(x,y,z1)])
        if (x,y+1) not in cells:quad([(x,Y,z0),(x,Y,z1),(X,Y,z1),(X,Y,z0)])
    return v,f
def reference(cells):
    # Known orthographic camera, scale 8 px/unit; pixel center inclusion.
    yy,xx=np.indices((96,96))
    x=np.floor((xx+.5-48)/8).astype(int);y=np.floor((48-(yy+.5))/8).astype(int)
    return np.array([[(u,v) in cells for u,v in zip(rowx,rowy)] for rowx,rowy in zip(x,y)],dtype=np.uint8)
def view(points,orientation):
    # Known voxel-center calibration; cardinal projections computed analytically, not the motor.
    m=np.zeros((64,64),dtype=np.uint8);scale=3;c=32
    for x,y,z in points:
        if orientation=="front":u,v=x,-y
        elif orientation=="side":u,v=-z,-y
        else:u,v=x,z
        px,py=c+scale*u,c+scale*v;m[py-1:py+2,px-1:px+2]=1
    yaw,pitch={"front":(0,0),"side":(90,0),"top":(0,90)}[orientation]
    return {"mascara":m.tolist(),"yaw":yaw,"pitch":pitch,"pixels_per_unit":scale,"cx":c,"cy":c}
def voxel_shape(family,seed):
    if family=="annular":
        return {(x,y,z) for x,y in planar_cells("ring",seed) for z in range(-2,3)}
    if family=="tiered":
        return {(x,y,z) for y in range(-3,4) for x in range(-(4 if y<0 else 2), (4 if y<0 else 2)+1) for z in range(-(3 if y<0 else 1),(3 if y<0 else 1)+1)}
    if family=="separated":
        return {(x,y,z) for x in list(range(-5,-1))+list(range(2,6)) for y in range(-3,4) for z in range(-2,3)}
    if family=="hidden":
        return {(x,y,z) for x in range(-3,4) for y in range(-3,4) for z in range(-3,4) if not(abs(x)<=1 and abs(y)<=1 and abs(z)<=1)}
    raise ValueError(family)
def exposed_area(points):return sum((x+a,y+b,z+c) not in points for x,y,z in points for a,b,c in N6)
def hull_input(points):return {"schema":"scan3d.virtual-hull/1","origem":"sintetica","grid_shape":[21,21,21],"grid_min":[-10,-10,-10],"vistas":[view(points,k) for k in ("front","side","top")]}
def main(out):
    cases=[];hulls=[];seeds=((211,"train"),(442,"holdout"),(773,"holdout"))
    for seed,split in seeds:
        for family in ("ring","cross","stair"):
            cells=planar_cells(family,seed);depth=1.5+(seed%3)*.5;v,f=extrude(cells,depth);ref=reference(cells)
            p={"schema":"scan3d.virtual-silhouette/1","origem":"sintetica","vertices":v,"faces":f,"reference":ref.tolist()}
            base=silhueta(p);cand=silhueta(p,motriz=True);c=cand.pop("motriz")
            assert base==cand and base["edge_closed"] and abs(base["signed_volume_unit3"]-len(cells)*depth)<1e-6
            assert not base["homologado"] and c["scope"]=="orthographic_auto_fit_not_metric_registration"
            cases.append({"seed":seed,"split":split,"family":family,"faces":len(f),"analytic_volume":len(cells)*depth,"native_volume":base["signed_volume_unit3"],"baseline":base["baseline"],"candidate":c})
            if seed==442 and family=="ring":
                m=modelagem.Malha(v,f);ys,xs=np.nonzero(ref);old=render.silhueta(m,lado=96,tamanho=(96,96),caixa=[int(xs.min()),int(ys.min()),int(xs.max()-xs.min()+1),int(ys.max()-ys.min()+1)])
                new=raster_union(v,f,ref);sheet=Image.new("RGB",(288,116),(20,29,40));d=ImageDraw.Draw(sheet)
                for i,(arr,label) in enumerate([(ref,"Referência"),(old,"SCAN3D"),(new,"MOTRIZ")]):
                    sheet.paste(Image.fromarray((arr.astype(np.uint8)*255)).convert("RGB"),(i*96,20));d.text((i*96+5,3),label,fill="white")
                sheet.save(out/"silhueta-ab.png");(out/"example-silhueta.json").write_text(json.dumps(p,separators=(",",":")),encoding="utf8")
        for family in ("annular","tiered","separated"):
            pts=voxel_shape(family,seed);p=hull_input(pts);r=casca(p,motriz=True)
            assert r["estado"]=="voxel_shell",str(r.get("reason",r.get("erro")))
            m=r["native_mesh"];ok=abs(m["signed_volume_unit3"]-len(pts))<1e-6 and abs(m["surface_area_unit2"]-exposed_area(pts))<1e-6
            hulls.append({"seed":seed,"split":split,"family":family,"analytic_count":len(pts),"measured_count":r["count"],"analytic_area":exposed_area(pts),"native_volume":m["signed_volume_unit3"],"native_area":m["surface_area_unit2"],"edge_closed":m["edge_closed"],"ok":ok,"triangles":len(r["faces"])})
            if seed==442 and family=="annular":
                (out/"example-casca.json").write_text(json.dumps(p,separators=(",",":")),encoding="utf8")
                (out/"example-casca-result.json").write_text(json.dumps(r,separators=(",",":")),encoding="utf8")
                mesh=modelagem.Malha(r["vertices"],r["faces"],nome="casca_virtual_annular")
                Image.fromarray(render.imagem(mesh,yaw=35,pitch=20,lado=400)[:,:,::-1]).save(out/"casca-virtual.png")
    hidden=voxel_shape("hidden",442);hidden_result=casca(hull_input(hidden),motriz=True)
    assert hidden_result["estado"]=="voxel_shell" and hidden_result["count"]>len(hidden)
    counter={"family":"hidden_cavity","true_voxels":len(hidden),"visual_hull_voxels":hidden_result["count"],"overcount":hidden_result["count"]-len(hidden),"interpretation":"silhouettes cannot observe sealed cavity; not geometry certification"}
    p=hull_input(voxel_shape("annular",442))
    duplicate=dict(p,vistas=[p["vistas"][0],p["vistas"][0]])
    clipped=dict(p,grid_min=[-3,-10,-10])
    nonbinary=json.loads(json.dumps(p));nonbinary["vistas"][0]["mascara"][0][0]=3
    guards={"duplicate_view":casca(duplicate,motriz=True).get("estado")=="abster","clipped":casca(clipped,motriz=True).get("estado")=="abster","nonbinary":bool(casca(nonbinary,motriz=True).get("erro")),"opt_in":casca(p).get("estado")=="abster"}
    try:casca(dict(p,origem="real"),motriz=True);guards["reject_real"]=False
    except ValueError:guards["reject_real"]=True
    # Native CLI, same declared input and baseline report.
    env=os.environ.copy();env["PYTHONPATH"]=os.pathsep.join(sys.path[:2]);env["PYTHONDONTWRITEBYTECODE"]="1"
    q=out/"example-silhueta.json";raw=json.loads(q.read_text("utf8"))
    cmd=[sys.executable,"-B","-m","scan3d.revisao_virtual","silhueta",str(q),"--motriz"]
    cli=json.loads(subprocess.check_output(cmd,cwd=ROOT,env=env,text=True));assert cli==silhueta(raw,motriz=True)
    summary={}
    for split in ("train","holdout"):
        g=[c for c in cases if c["split"]==split];hv=[c for c in hulls if c["split"]==split]
        a=[c["baseline"]["iou"] for c in g];b=[c["candidate"]["iou"] for c in g]
        summary[split]={"silhouettes":len(g),"baseline_mean_iou":sum(a)/len(a),"candidate_mean_iou":sum(b)/len(b),"min_delta":min(y-x for x,y in zip(a,b)),"hulls_ok":sum(c["ok"] for c in hv),"hulls_total":len(hv)}
    h=summary["holdout"];gate=h["candidate_mean_iou"]-h["baseline_mean_iou"]>=.10 and h["candidate_mean_iou"]>=.85 and h["min_delta"]>=-.02 and h["hulls_ok"]==h["hulls_total"] and all(guards.values())
    receipt={"schema":"scan3d.motriz.virtual-consumer.v1","predeclared":{"iou_gain_min":.10,"candidate_mean_iou_min":.85,"case_degrade_max":.02,"holdout_seeds":[442,773],"volume_error_max":1e-6},"summary":summary,"silhouettes":cases,"hulls":hulls,"counterexample":counter,"guards":guards,"default_report_unchanged":True,"cli_parity":True,"gate":gate,
      "limits":["synthetic known orthographic calibration","silhouette auto-fit not metric registration","casca voxel distinct from marching cubes; original MC not executed, scipy/skimage absent","sealed cavities not recovered","no hardware, real images or fabrication"]}
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf8");print(json.dumps({"summary":summary,"counterexample":counter,"guards":guards,"gate":gate}));return 0 if gate else 2
if __name__=="__main__":raise SystemExit(main(Path(sys.argv[1])))

