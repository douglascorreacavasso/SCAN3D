"""Oráculo por enumeração de ocupações, independente da busca do refinador."""
from itertools import product
from pathlib import Path
import sys,json,copy,time,types,importlib.util
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
# The geometry modules themselves depend only on NumPy. On a cloud without
# OpenCV the application package is not initialized; this is a numerical test,
# not a GUI or application startup test. No geometry module is mocked.
if importlib.util.find_spec("cv2") is None:
    pkg=types.ModuleType("scan3d");pkg.__path__=[str(ROOT/"scan3d")]
    sys.modules["scan3d"]=pkg
from scan3d.limites_volume import limites
from scan3d.limites_refinados import limites_refinados

def signature(points, axes):
    # Oráculo usa índices em planos, não o solver de cobertura de raios.
    pairs={"front":(0,1),"side":(2,1),"top":(0,2)}
    return tuple(frozenset((p[pairs[a][0]],p[pairs[a][1]]) for p in points) for a in axes)

def cases(dims,axes,shift):
    pts=[tuple(x+d for x,d in zip(p,shift)) for p in product(*(range(n) for n in dims))]
    groups={}
    for flag in range(1,1<<len(pts)):
        obj=[p for i,p in enumerate(pts) if flag&(1<<i)]
        key=signature(obj,axes)
        if key not in groups:groups[key]=[len(obj),len(obj),obj,1]
        else:
            rec=groups[key]
            rec[0]=min(rec[0],len(obj));rec[1]=max(rec[1],len(obj));rec[3]+=1
    return groups

def payload(points,axes,shape,low):
    views=[]
    for i,a in enumerate(axes):
        scale=i+1;cx=24-i;cy=22+i
        m=np.zeros((48,48),np.uint8)
        for x,y,z in points:
            u,v=(x,-y) if a=="front" else (-z,-y) if a=="side" else (x,z)
            m[cy+scale*v,cx+scale*u]=1
        views.append({"axis":a,"mascara":m.tolist(),"pixels_per_unit":scale,"cx":cx,"cy":cy})
    return {"schema":"scan3d.virtual-volume-bounds/1","origem":"sintetica","modelo":"projecao_exata_centros_discretos","grid_shape":shape,"grid_min":low,"vistas":views}

def check(dims,axes,shift):
    groups=cases(dims,axes,shift)
    stats={"groups":len(groups),"total_occupations":sum(v[3] for v in groups.values()),"exact":0,"tightened":0,"baseline_width":0,"refined_width":0,"evaluated_subsets":0}
    low=[x-1 for x in shift];shape=[x+2 for x in dims]
    # For 2 views, the unobserved axis is still bounded by intersection of observed rays.
    for n,(minimum,maximum,obj,count) in enumerate(groups.values()):
        p=payload(obj,axes,shape,low)
        a=limites(p,motriz=True);b=limites_refinados(p,motriz=True)
        assert a["estado"]==b["estado"]=="limites_discretos",(a,b)
        av=a["volume_virtual"];bv=b["volume_virtual"]
        assert bv["inferior"]==minimum and bv["superior"]==maximum,(dims,axes,n,minimum,maximum,av,bv)
        assert bv["inferior"]>=av["inferior"] and bv["superior"]==av["superior"]
        assert bv["ponto"]==(minimum if minimum==maximum else None)
        for k in ("ocupacao_forcada","ocupacao_excluida","ocupacao_indeterminada"):
            assert a[k]==b[k]
        stats["exact"]+=1;stats["tightened"]+=bv["inferior"]>av["inferior"]
        stats["baseline_width"]+=av["superior"]-av["inferior"]
        stats["refined_width"]+=bv["superior"]-bv["inferior"]
        stats["evaluated_subsets"]+=b["refinamento"]["combinacoes"]
    return stats

def main():
    start=time.perf_counter();rows={}
    for name,dims,axes,shift in [
      ("cube3",(2,2,2),("front","side","top"),(0,0,0)),
      ("asym3",(3,2,2),("top","front","side"),(-2,1,2)),
      ("asym2",(3,2,2),("side","front"),(-2,1,2)),
    ]:
        rows[name]=check(dims,axes,shift)
        print(name,rows[name],flush=True)
    gain=rows["asym3"]["tightened"]>0
    p=payload(list(product(range(3),range(3),range(3))),("front","side","top"),[5,5,5],[-1,-1,-1])
    old=limites(p,motriz=True);new=limites_refinados(p,motriz=True)
    assert new["volume_virtual"]==old["volume_virtual"] and new["refinamento"]["estado"]=="limite_conservador"
    assert limites_refinados(p)==limites(p)
    bad=copy.deepcopy(p);v=bad["vistas"][0];v["mascara"][v["cy"]-v["pixels_per_unit"]*3][v["cx"]]=1
    assert limites_refinados(bad,motriz=True)==limites(bad,motriz=True)
    assert limites(bad,motriz=True)["estado"]=="abster"
    rec={"families":rows,"approved":gain,"gate_tightening":gain,"guard_large":True,"guard_optin":True,"guard_incompatible":True,"elapsed_s":round(time.perf_counter()-start,3),"scope":"virtual exact discrete cardinal rays only"}
    print(json.dumps(rec,indent=2))
    (Path(__file__).parent/"receipt.json").write_text(json.dumps(rec,indent=2)+"\n")
if __name__=="__main__":main()
