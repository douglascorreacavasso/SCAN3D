"""Bounded synthetic visual hull; original SCAN3D projection+carve, voxel boundary."""
import math,numpy as np
from collections import Counter
from .scan_puros import Vista,_carvar
# Face corners scaled by 2, outward CCW.
F=[((-1,0,0),[(-1,-1,-1),(-1,-1,1),(-1,1,1),(-1,1,-1)]),
((1,0,0),[(1,-1,-1),(1,1,-1),(1,1,1),(1,-1,1)]),
((0,-1,0),[(-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,-1,1)]),
((0,1,0),[(-1,1,-1),(-1,1,1),(1,1,1),(1,1,-1)]),
((0,0,-1),[(-1,-1,-1),(-1,1,-1),(1,1,-1),(1,-1,-1)]),
((0,0,1),[(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)])]
def shell(points):
    filled=set(points);V=[];T=[];idx={}
    for x,y,z in sorted(filled):
        for (a,b,c),corners in F:
            if (x+a,y+b,z+c) in filled:continue
            ids=[]
            for i,j,k in corners:
                key=(2*x+i,2*y+j,2*z+k)
                if key not in idx:idx[key]=len(V);V.append([u/2 for u in key])
                ids.append(idx[key])
            T.extend(([ids[0],ids[1],ids[2]],[ids[0],ids[2],ids[3]]))
    edges=Counter(tuple(sorted((a,b))) for tri in T for a,b in zip(tri,tri[1:]+tri[:1]))
    # A closed edge count alone misses two components touching at a single vertex.
    if not edges or any(c!=2 for c in edges.values()):return V,T,False
    links={}
    for tri in T:
        for i,v in enumerate(tri):
            a,b=tri[(i+1)%3],tri[(i+2)%3]
            link=links.setdefault(v,{})
            link.setdefault(a,set()).add(b);link.setdefault(b,set()).add(a)
    for link in links.values():
        if any(len(neighbors)!=2 for neighbors in link.values()):return V,T,False
        seen=set();todo=[next(iter(link))]
        while todo:
            v=todo.pop()
            if v in seen:continue
            seen.add(v);todo.extend(link[v]-seen)
        if len(seen)!=len(link):return V,T,False
    return V,T,True
def executar(e,p=None):
    if not isinstance(e,dict) or e.get('origem')!='sintetica':return {'erro':'somente mascaras sinteticas calibradas'}
    try:
        shape=e['grid_shape'];low=e['grid_min'];vs=e['vistas']
        if not isinstance(shape,list) or len(shape)!=3 or any(type(x) is not int or not 3<=x<=32 for x in shape):raise ValueError('grid dims 3-32')
        if not isinstance(low,list) or len(low)!=3 or any(type(x) is not int or abs(x)>256 for x in low):raise ValueError('grid origin')
        if not isinstance(vs,list) or not 2<=len(vs)<=6:raise ValueError('two to six views')
        views=[]
        for q in vs:
            m=np.asarray(q['mascara'])
            if m.ndim!=2 or min(m.shape)<16 or max(m.shape)>128 or not np.isin(m,[0,1]).all():raise ValueError('binary silhouette')
            v=Vista(m,yaw=float(q['yaw']),pitch=float(q.get('pitch',0)))
            v.s=float(q['pixels_per_unit']);v.cu=float(q['cx']);v.cv=float(q['cy'])
            if not np.isfinite([v.s,v.cu,v.cv,v.yaw,v.pitch]).all() or not 0<v.s<=64:raise ValueError('calibration')
            views.append(v)
        angles={(v.yaw%180,v.pitch%180) for v in views}
        if len(angles)<2:return {'estado':'abster','reason':'distinct views required'}
        grid=np.indices(shape).reshape(3,-1).T+np.asarray(low)
        occ=_carvar(views,grid.astype(np.float32));points=grid[occ]
        if len(points)==0:return {'estado':'abster','reason':'empty hull'}
        if np.any(points==np.asarray(low)) or np.any(points==np.asarray(low)+np.asarray(shape)-1):return {'estado':'abster','reason':'hull touches search boundary'}
        V,T,closed=shell([tuple(map(int,x)) for x in points])
        if not closed:return {'estado':'abster','reason':'nonmanifold edge union'}
        if len(T)>30000:return {'estado':'abster','reason':'mesh budget'}
        return {'estado':'voxel_shell','count':len(points),'vertices':V,'faces':T,'watertight':closed,'surface_area_unit2':len(T)/2,'volume_voxel_unit3':len(points),'homologado':False,'scope':'visual_hull_not_hidden_geometry_no_metric_registration'}
    except (ValueError,TypeError,KeyError,IndexError,OverflowError):return {'erro':'invalid fixture'}

