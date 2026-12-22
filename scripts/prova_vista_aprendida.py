"""Peças sintéticas próprias; nenhum sensor, pessoa ou objeto armado."""
import argparse
import json
from pathlib import Path
from statistics import mean
import numpy as np
from scan3d import reconstrucao as R
from scan3d import vista_aprendida as V

GRUPOS={"treino":("bloco","vaso","coluna","prateleira"),"teste":("banqueta","caixa_l","anel")}
AX=np.arange(-22,23,2,dtype=np.float32); P=np.stack(np.meshgrid(AX,AX,AX,indexing="ij"),-1).reshape(-1,3)
ANG=[0,15,30,45,60,75,90,105,120,135,150,165]

def truth(nome,var):
    theta=np.deg2rad(var*19); X,Y,Z=P.T
    x=np.cos(theta)*X+np.sin(theta)*Z;y=Y; z=-np.sin(theta)*X+np.cos(theta)*Z
    box=lambda cx,cy,cz,a,b,c:(abs(x-cx)<=a)&(abs(y-cy)<=b)&(abs(z-cz)<=c)
    cyl=lambda cx,cz,rx,rz,hy:((x-cx)/rx)**2+((z-cz)/rz)**2<=1
    if nome=="bloco":return box(0,0,0,14,15,9)|box(7,7,-3,6,4,5)
    if nome=="vaso":return ((x/(9+.17*(y+12)))**2+(z/(7+.13*(y+12)))**2<=1)&(abs(y)<=14)
    if nome=="coluna":return (cyl(1,0,12,8,0)&(abs(y)<=16))|box(0,-12,0,17,4,10)
    if nome=="prateleira":return box(-10,0,0,3,15,13)|box(2,-10,0,13,3,12)|box(2,8,0,13,3,10)
    if nome=="banqueta":
        o=box(0,9,0,14,5,10)
        for s in (-1,1):
            for t in (-1,1):o|=box(s*9,-6,t*6,3,12,3)
        return o
    if nome=="caixa_l":return box(-7,0,0,7,15,9)|box(3,-7,5,12,7,7)
    radial=np.sqrt((x*.9)**2+(z*1.2)**2)
    return ((radial-10)**2+y**2)<22

def vista(ocup,yaw):
    r=R.Vista(np.ones((100,100),np.uint8),yaw=yaw);r.s=1.85;r.cu=r.cv=50
    r.mascara=R._projetar_volume(r,P[ocup],2.)
    ys,xs=np.nonzero(r.mascara);r.caixa=[int(xs.min()),int(ys.min()),int(np.ptp(xs)+1),int(np.ptp(ys)+1)]
    r.camera_conhecida=True;r.nome=f"y{yaw}";return r

def iou(a,b):
    return float((a&b).sum()/max(1,(a|b).sum()))
def curvas(nomes):
    for n in nomes:
        for k in range(3):
            t=truth(n,k); vs={a:vista(t,a) for a in ANG}
            dots={a:R._dentro(v,P,0.) for a,v in vs.items()}
            for ini in ([0,75],[15,90],[30,105]):
                base=dots[ini[0]]&dots[ini[1]]
                c=[a for a in ANG if a not in ini]
                x=V.matriz(P[base],ini,c)
                ganhos=[iou(base&dots[a],t)-iou(base,t) for a in c]
                yield {"grupo":n,"var":k,"views":vs,"observadas":ini,"candidatos":c,"X":x,"ganhos":ganhos,"iou_base":iou(base,t)}

def main(out,gep=False):
    treino=[{"grupo":v["grupo"],"sinais":x.tolist(),"ganho_iou":g}
            for v in curvas(GRUPOS["treino"]) for x,g in zip(v["X"],v["ganhos"])]
    m=V.ajustar(treino);r=[]
    out.mkdir(parents=True,exist_ok=True)
    mp=out/"modelo.json";mp.write_text(json.dumps(m,ensure_ascii=False,indent=2)+"\n")
    for v in curvas(GRUPOS["teste"]):
        X=v["X"]; a=v["candidatos"]; g=v["ganhos"]
        j=int(np.argmax(V.predizer(X,m)));b=int(np.argmax(X[:,0]));c=int(np.argmax(X[:,2]));o=int(np.argmax(g))
        r.append({"grupo":v["grupo"],"var":v["var"],"vistas":v["observadas"],"iou_antes":v["iou_base"],
             "recomendado":a[j],"uniforme":a[b],"area":a[c],"oraculo":a[o],
             "ganhos":{"modelo":g[j],"lacuna_angular":g[b],"area_projetada":g[c],"oraculo":g[o]}})
    casos=len(r)
    # Integração de engenharia executada na reconstrução nativa, com o MESMO
    # volume e os MESMOS parâmetros, só adicionando metadados.
    t=truth("caixa_l",0)
    kwargs=dict(altura_mm=42,res=32,simetria=False,ajustar=False,cores=False,suavizar=1)
    vis=[vista(t,a) for a in [0,75]]
    original, n0=R.reconstruir(vis,**kwargs)
    cand,n1=R.reconstruir(vis,modelo_proxima_vista=mp,**kwargs)
    assert np.array_equal(cand.v,original.v) and np.array_equal(cand.f,original.f)
    assert "proxima_vista" not in n0 and "proxima_vista" in n1
    medias={k:mean(z["ganhos"][k] for z in r) for k in r[0]["ganhos"]}
    rel={"escopo":"Escultura ortográfica de sólidos sintéticos com projeção/corte nativos, não sensor físico.",
         "grupos":GRUPOS,"pares_de_treino":len(treino),"estados_de_reserva":casos,"ganhos_medios_iou":medias,
         "casos_superou_lacuna":sum(z["ganhos"]["modelo"]>z["ganhos"]["lacuna_angular"]+1e-9 for z in r),
         "casos_pior_que_lacuna":sum(z["ganhos"]["modelo"]<z["ganhos"]["lacuna_angular"]-1e-9 for z in r),
         "malha_nativa_identica":True,"proxima_vista_smoke":n1["proxima_vista"],"casos":r}
    if gep:
        from scan3d.aprendizado import registrar_prova_proxima_vista
        rel["episodio_gep"]=registrar_prova_proxima_vista(medias["modelo"],medias["lacuna_angular"])
    (out/"resultado.json").write_text(json.dumps(rel,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({k:v for k,v in rel.items() if k!="casos"},ensure_ascii=False,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("saida",type=Path);p.add_argument("--registrar-gep",action="store_true")
    a=p.parse_args();main(a.saida,a.registrar_gep)
