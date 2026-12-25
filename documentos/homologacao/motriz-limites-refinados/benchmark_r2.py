"""Nova família preregistrada após a reprovação do R1; sem retuning."""
from benchmark import cases,payload,limites,limites_refinados
from pathlib import Path
import random,json,time

def main():
    start=time.perf_counter()
    dims=(3,3,2);axes=("side","top","front");shift=(-2,2,-1)
    all_groups=cases(dims,axes,shift)
    keys=list(all_groups.keys())
    selected=random.Random(20261225).sample(range(len(keys)),600)
    row={"classes_oracle":len(keys),"occupations_oracle":sum(v[3] for v in all_groups.values()),"holdout":len(selected),"exact":0,"tightened":0,"baseline_width":0,"refined_width":0,"max_improvement":0,"searched_subsets":0}
    wins=[]
    for i in selected:
        minimum,maximum,obj,count=all_groups[keys[i]]
        p=payload(obj,axes,[5,5,4],[-3,1,-2])
        a=limites(p,motriz=True);b=limites_refinados(p,motriz=True)
        assert a["estado"]==b["estado"]=="limites_discretos"
        av=a["volume_virtual"];bv=b["volume_virtual"]
        assert bv["inferior"]==minimum and bv["superior"]==maximum
        assert av["inferior"]<=bv["inferior"] and av["superior"]==bv["superior"]
        assert bv["ponto"]==(minimum if minimum==maximum else None)
        for k in ("ocupacao_forcada","ocupacao_excluida","ocupacao_indeterminada"):
            assert a[k]==b[k]
        gain=bv["inferior"]-av["inferior"]
        row["exact"]+=1;row["tightened"]+=gain>0
        row["baseline_width"]+=av["superior"]-av["inferior"];row["refined_width"]+=bv["superior"]-bv["inferior"]
        row["max_improvement"]=max(row["max_improvement"],gain)
        row["searched_subsets"]+=b["refinamento"]["combinacoes"]
        if gain: wins.append({"group_index":i,"truth_min":minimum,"truth_max":maximum,"old":av,"new":bv,"compatible_occupations":count})
    row["approved"]=row["exact"]==600 and row["tightened"]>0
    row["elapsed_s"]=round(time.perf_counter()-start,3)
    out={"metrics":row,"wins":wins,"scope":"virtual exact, no physical scale"}
    print(json.dumps(row,indent=2))
    (Path(__file__).parent/"receipt-r2.json").write_text(json.dumps(out,indent=2)+"\n")
if __name__=="__main__":main()
