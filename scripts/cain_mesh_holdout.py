import json,tempfile
from pathlib import Path
from scan3d.cain_mesh_lab import run,verify
rows=[]
for shape in ['cube','octahedron']:
 for seed,mask in zip([9271,66113,54077,108103,70411,17251],[[1,1,0,0],[1,0,1,1],[0,1,1,1],[1,1,1,1],[0,0,0,0],[1,1,1,1]]):
  with tempfile.TemporaryDirectory() as d:
   r=run(Path(d)/'synthetic-profile.json',shape,mask,seed,missing=seed==17251)
   if r['status']=='verified':assert verify(r['receipt'])
   rows.append({'shape':shape,'seed':seed,'mask':mask,'missing':seed==17251,'status':r['status'],'samples':r['samples'],'neural':r['neural']})
print(json.dumps({'scope':'Synthetic convex geometry only; no external data or fabrication.','cases':len(rows),'native_preserved':sum(r['status']=='native_preserved' for r in rows),'fallback_verified':sum(r['status']=='verified' for r in rows),'abstained_missing':sum(r['status']=='abstained_missing_evidence' for r in rows),'rows':rows},indent=2))
