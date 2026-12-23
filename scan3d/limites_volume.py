"""Discrete exact-center orthographic volume bounds; no invisible geometry invented."""
import numpy as np

def limites(payload,*,motriz=False):
    if not isinstance(payload,dict) or payload.get("schema")!="scan3d.virtual-volume-bounds/1" or payload.get("origem")!="sintetica" or payload.get("modelo")!="projecao_exata_centros_discretos":
        raise ValueError("somente grade e centros virtuais exatos declarados")
    def stop(reason):return {"estado":"abster","motivo":reason,"volume_virtual":None,"homologado":False}
    if not motriz:return stop("opt_in_required")
    if set(payload)!={"schema","origem","modelo","grid_shape","grid_min","vistas"}:return stop("invalid_fields")
    shape=payload["grid_shape"];low=payload["grid_min"]
    if not isinstance(shape,list) or len(shape)!=3 or any(type(x) is not int or not 3<=x<=32 for x in shape):return stop("grid_shape")
    if not isinstance(low,list) or len(low)!=3 or any(type(x) is not int or abs(x)>256 for x in low):return stop("grid_min")
    vs=payload["vistas"]
    if not isinstance(vs,list) or not 2<=len(vs)<=3:return stop("views_count")
    grid=np.indices(shape).reshape(3,-1).T+np.array(low)
    x,y,z=grid.T;dirs={"front":(x,-y),"side":(-z,-y),"top":(x,z)}
    views=[];used=set();H=np.ones(len(grid),bool)
    for v in vs:
        if not isinstance(v,dict) or set(v)!={"axis","mascara","pixels_per_unit","cx","cy"}:return stop("view_fields")
        axis=v["axis"];s=v["pixels_per_unit"];cx=v["cx"];cy=v["cy"]
        if not isinstance(axis,str) or axis not in dirs or axis in used:return stop("duplicate_or_noncardinal")
        used.add(axis)
        if any(type(k) is not int for k in (s,cx,cy)) or not 1<=s<=16:return stop("calibration_integer")
        try:m=np.asarray(v["mascara"])
        except (ValueError,TypeError):return stop("binary_mask")
        if m.ndim!=2 or min(m.shape)<16 or max(m.shape)>128 or not np.isin(m,[0,1]).all() or not np.any(m):return stop("binary_mask")
        h,w=m.shape;u,vi=dirs[axis];px=s*u+cx;py=s*vi+cy
        if np.any(px<0) or np.any(px>=w) or np.any(py<0) or np.any(py>=h):return stop("grid_projection_clipped")
        rid=py*w+px;required=np.flatnonzero(m.ravel())
        ids=set(map(int,rid));req=set(map(int,required))
        if not req.issubset(ids):return stop("foreground_not_on_grid_center")
        H &= m[py,px].astype(bool)
        views.append((axis,rid,required))
    if not H.any():return stop("empty_intersection")
    allowed=grid[H]
    if np.any(allowed==np.array(low)) or np.any(allowed==np.array(low)+np.array(shape)-1):return stop("upper_set_touches_grid_boundary")
    forced=np.zeros(len(grid),bool)
    ray_counts=[]
    for axis,rid,required in views:
        present=np.bincount(rid[H],minlength=int(max(rid.max(),required.max()))+1)
        if np.any(present[required]==0):return stop("incompatible_foreground_ray")
        one=required[present[required]==1]
        forced |= H & np.isin(rid,one)
        ray_counts.append({"axis":axis,"required":len(required),"singleton_rays":int(len(one))})
    # Disjoint rays in the same view, uncovered ones need distinct occupied voxels beyond forced.
    uncovered=[]
    for (axis,rid,required),q in zip(views,ray_counts):
        n=int(np.count_nonzero(~np.isin(required,rid[forced])));q["uncovered_by_forced"]=n;uncovered.append(n)
    f=int(forced.sum());upper=int(H.sum());lower=f+max(uncovered)
    if lower>upper:return stop("inconsistent_bound")
    return {"estado":"limites_discretos","scope":"exact_virtual_center_projections_not_physical","volume_virtual":{"inferior":lower,"superior":upper,"ponto":lower if lower==upper else None},"ocupacao_forcada":grid[forced].tolist(),"ocupacao_excluida":grid[~H].tolist(),"ocupacao_indeterminada":grid[H&~forced].tolist(),"contagens":{"forcada":f,"excluida":int((~H).sum()),"indeterminada":int((H&~forced).sum()),"grid":len(grid)},"raios":ray_counts,"homologado":False}
