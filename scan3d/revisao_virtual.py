"""SCAN3D virtual review: native Malha/render, opt-in CPU motors, no camera or physical dimensions."""
import json
from pathlib import Path
import numpy as np
from . import modelagem,render

def _mesh(raw):
    v=np.asarray(raw["vertices"],dtype=float);f=np.asarray(raw["faces"])
    if v.ndim!=2 or v.shape[1]!=3 or not 3<=len(v)<=512 or not np.isfinite(v).all() or np.max(abs(v))>1e6:raise ValueError("vertices")
    if f.ndim!=2 or f.shape[1]!=3 or not 1<=len(f)<=256 or f.dtype.kind not in "iu" or f.min()<0 or f.max()>=len(v):raise ValueError("faces")
    m=modelagem.Malha(v,f,nome="malha_virtual")
    if not m.fechada() or not np.all(m.normais_faces()[1]>1e-9):raise ValueError("malha fechada por arestas e faces não degeneradas exigida")
    return m

def _score(pred,ref):
    p=np.asarray(pred,dtype=bool);r=np.asarray(ref,dtype=bool)
    u=np.count_nonzero(p|r)
    return {"iou":float(np.count_nonzero(p&r)/u) if u else None,"missing_px":int(np.count_nonzero(~p&r)),"extra_px":int(np.count_nonzero(p&~r))}

def silhueta(payload,*,motriz=False):
    if not isinstance(payload,dict) or set(payload)!={"schema","origem","vertices","faces","reference"} or payload["schema"]!="scan3d.virtual-silhouette/1" or payload["origem"]!="sintetica":
        raise ValueError("somente geometria virtual declarada")
    m=_mesh(payload);ref=np.asarray(payload["reference"])
    if ref.ndim!=2 or min(ref.shape)<16 or max(ref.shape)>128 or not np.isin(ref,[0,1]).all() or np.count_nonzero(ref)<20:raise ValueError("máscara binária")
    ys,xs=np.nonzero(ref);h,w=ref.shape
    # Native SCAN3D baseline: orthographic auto-fit to exactly same reference box.
    pred=render.silhueta(m,lado=h,tamanho=(w,h),caixa=[int(xs.min()),int(ys.min()),int(xs.max()-xs.min()+1),int(ys.max()-ys.min()+1)])
    report={"schema":"scan3d.virtual-silhouette-result/1","baseline":_score(pred,ref),"edge_closed":m.fechada(),
            "signed_volume_unit3":m.volume(),"scope":"ortográfica auto-fit; não registro métrico ou certificação física","homologado":False}
    if motriz:
        from .motriz_virtual.silhueta.motor import executar
        candidate=executar({"vertices":payload["vertices"],"faces":payload["faces"],"reference":payload["reference"]})
        report["motriz"]=candidate if "erro" not in candidate else {"estado":"abster","reason":candidate["erro"]}
    return report

def casca(payload,*,motriz=False):
    if not isinstance(payload,dict) or set(payload)!={"schema","origem","grid_shape","grid_min","vistas"} or payload["schema"]!="scan3d.virtual-hull/1" or payload["origem"]!="sintetica":
        raise ValueError("máscaras virtuais calibradas declaradas somente")
    if not motriz:return {"estado":"abster","reason":"casca voxel é opção explícita; marching cubes permanece padrão","homologado":False}
    from .motriz_virtual.hull.motor import executar
    raw={k:v for k,v in payload.items() if k!="schema"}
    r=executar(raw)
    if r.get("estado")!="voxel_shell":return {**r,"homologado":False}
    m=modelagem.Malha(r["vertices"],r["faces"],nome="casca_virtual")
    volume=m.volume();area=m.area()
    if not m.fechada() or abs(volume-r["volume_voxel_unit3"])>1e-6*max(1,r["volume_voxel_unit3"]) or abs(area-r["surface_area_unit2"])>1e-6*max(1,r["surface_area_unit2"]) or not np.all(m.normais_faces()[1]>0):
        return {"estado":"abster","reason":"Malha nativa não confirmou área/volume/arestas","homologado":False}
    return {**r,"native_mesh":{"edge_closed":True,"signed_volume_unit3":volume,"surface_area_unit2":area},
            "scope":"casca voxel em unidade virtual; geometria oculta não observada; não marching cubes nem fabricação","homologado":False}

def main():
    import argparse
    p=argparse.ArgumentParser(description="Revisão 3D virtual (sem dispositivo ou medição física)")
    p.add_argument("operation",choices=["silhueta","casca","limites-volume"]);p.add_argument("input");p.add_argument("--motriz",action="store_true");a=p.parse_args()
    q=Path(a.input)
    if not q.is_file() or q.stat().st_size>2000000:raise ValueError("JSON inválido ou grande")
    raw=json.loads(q.read_text(encoding="utf8"))
    if a.operation=="limites-volume":
        from .limites_volume import limites
        result=limites(raw,motriz=a.motriz)
    else:result=(silhueta if a.operation=="silhueta" else casca)(raw,motriz=a.motriz)
    print(json.dumps(result,ensure_ascii=True,allow_nan=False))
    return 0
if __name__=="__main__":raise SystemExit(main())

