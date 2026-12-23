"""Medidor 3D virtual: NumPy union raster, orthographic fit and virtual segment-AABB.
No camera, no hardware, no physical path, no mesh-mesh collision or metrological claim.
"""
import numpy as np
from .projection_pure import projetar,_encaixar
def raster_union(v,f,reference):
    ref=np.asarray(reference)
    if ref.ndim!=2 or min(ref.shape)<16 or max(ref.shape)>128 or not np.isin(ref,[0,1]).all():raise ValueError('binary reference 16-128')
    v=np.asarray(v,float);f=np.asarray(f)
    if v.ndim!=2 or v.shape[1]!=3 or not 3<=len(v)<=512 or not np.isfinite(v).all() or np.max(abs(v))>1e6:raise ValueError('vertices')
    if f.ndim!=2 or f.shape[1]!=3 or not 1<=len(f)<=256 or f.dtype.kind not in 'iu' or f.min()<0 or f.max()>=len(v):raise ValueError('faces')
    ys,xs=np.nonzero(ref)
    if len(xs)<20:raise ValueError('empty reference')
    h,w=ref.shape
    pts,_,_,_=_encaixar(projetar(v),h,caixa=[xs.min(),ys.min(),xs.max()-xs.min()+1,ys.max()-ys.min()+1])
    yy,xx=np.indices((h,w));out=np.zeros((h,w),bool)
    for a,b,c in pts[f]:
        if abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))<1e-9:continue
        q=[]
        for p0,p1 in ((a,b),(b,c),(c,a)):
            q.append((p1[0]-p0[0])*(yy-p0[1])-(p1[1]-p0[1])*(xx-p0[0]))
        out|=((q[0]>=-1e-8)&(q[1]>=-1e-8)&(q[2]>=-1e-8))|((q[0]<=1e-8)&(q[1]<=1e-8)&(q[2]<=1e-8))
    return out
def executar(e,p=None):
    if not isinstance(e,dict):return {'erro':'objeto'}
    try:
        ref=np.asarray(e.get('reference'),dtype=np.uint8)
        # Validate original values before casting too.
        if not np.isin(np.asarray(e.get('reference')),[0,1]).all():raise ValueError('binary reference')
        pred=raster_union(e.get('vertices'),e.get('faces'),ref)
        union=np.count_nonzero(pred|ref.astype(bool))
        return {'iou':float(np.count_nonzero(pred&ref.astype(bool))/union),'missing_px':int(np.count_nonzero(~pred&ref.astype(bool))),'extra_px':int(np.count_nonzero(pred&~ref.astype(bool))),'scope':'orthographic_auto_fit_not_metric_registration','collision_status':'not_in_native_candidate'}
    except (ValueError,TypeError,IndexError,OverflowError) as ex:return {'erro':str(ex)}
