import tempfile,unittest,hashlib
from pathlib import Path
from scan3d.cain_mesh_lab import *
class CainMesh(unittest.TestCase):
 def test_real_native_and_missing_abstain(self):
  with tempfile.TemporaryDirectory() as d:
   t=Path(d)/'state.json';self.assertEqual(run(t,'cube',[0,0,0,0],1)['status'],'native_preserved');self.assertEqual(run(t,'cube',[1,1,1,1],1,missing=True)['status'],'abstained_missing_evidence');self.assertFalse(t.exists())
 def test_repair_oracle_and_no_duplicate_paths(self):
  with tempfile.TemporaryDirectory() as d:
   t=Path(d)/'state.json';a=run(t,'cube',[1,1,1,1],42);self.assertEqual(a['status'],'verified');r=a['receipt'];self.assertTrue(verify(r));self.assertTrue(r['proof']['coordinates_exact']);self.assertEqual(r['proof']['euler'],2);self.assertEqual(r['proof']['analytic_volume'],8)
   b=run(t,'cube',[1,1,1,1],43);self.assertEqual(b['status'],'verified');self.assertNotEqual(b['receipt']['alternative']['path'],r['alternative']['path']);self.assertEqual(run(t,'cube',[1,1,1,1],44)['status'],'abstained_no_new_sequence')
 def test_graph_and_neural_cold_start_restart(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);t=root/'state.json';alpha=root/'alpha.json';alpha.write_text('original')
   r=run(t,'octahedron',[1,1,1,1],4)['receipt'];self.assertEqual(feedback(t,r['sha256'],True),'recorded');self.assertEqual(feedback(t,r['sha256'],False),'duplicate')
   next=run(t,'octahedron',[0,1,1,1],5);self.assertEqual(next['status'],'verified');self.assertTrue(verify(next['receipt']));self.assertEqual(next['samples'],0);p1=r['alternative']['path'];p2=next['receipt']['alternative']['path'];self.assertEqual(p1.index('compact')<p1.index('orient'),p2.index('compact')<p2.index('orient'));state=load(t);self.assertEqual(state['neural']['state']['functionalReplay'],[]);self.assertEqual(len(state['graph']['eventos']),1);self.assertEqual(alpha.read_text(),'original')
   self.assertAlmostEqual(next['receipt']['proof']['analytic_volume'],4/3)
 def test_bad_scope_and_receipts(self):
  with tempfile.TemporaryDirectory() as d:
   t=Path(d)/'state.json'
   with self.assertRaises(ValueError):run(t,'hardware',[1,1,1,1],42)
   r=run(t,'cube',[1,0,0,0],42)['receipt'];bad=dict(r);bad['export']=True
   with self.assertRaises(ValueError):verify(bad)
   before=t.read_bytes()
   with self.assertRaises(ValueError):feedback(t,'0'*64,True)
   self.assertEqual(t.read_bytes(),before)
 def test_pinned_native_components(self):
  h=lambda name:hashlib.sha256((BRIDGE.parent/name).read_bytes()).hexdigest()
  self.assertEqual(h('planner.cjs'),'c54cf06603c864e7dbb878e14e7794f2ea9273d86d38981059ad5af43388820c');self.assertEqual(h('grafo.cjs'),'cbce197f5fe1730c75f1cacce6e8ae876d83dc596560f00e472b8a159d7c40b5');self.assertEqual(h('core.js'),'33627c13ffb32da1a88d4ab6271268910c0338894d38ebc02da5cf2a4ae71a73');self.assertEqual(h('laboratory.js'),'eb488366866eebba1969a01944adedaac1341d4977123b57d0a5e161c351888c');self.assertEqual(h('receiver-neural.cjs'),'f164cc3c313c01825edbb300bd6d32657405b5c4c8b35492b36f89fe2b8b9d00')
if __name__=='__main__':unittest.main()
