"""Recomendação experimental de azimute para fotografar objetos imóveis de bancada."""
import json
from pathlib import Path
import numpy as np

VERSAO="scan3d-vista/1"
NOMES=("novidade_angular","largura_projetada","area_projetada","solidez_projetada","ganho_direcional")


def distancia(a,b):
    # Com projeções ortográficas do mesmo pitch fixo, comparaixos opostos
    # quando a elevação é zero. O laboratório não mistura pitch.
    return abs(((a-b+90)%180)-90)


def matriz(pontos,yaws,candidatos):
    from .render import matriz_vista
    p=np.asarray(pontos,float)
    if p.ndim!=2 or p.shape[1]!=3 or len(p)<20 or not np.isfinite(p).all():
        raise ValueError("O volume atual não é suficiente para a próxima vista.")
    if len(yaws)<2 or not all(np.isfinite(yaws)) or len(candidatos)>72:
        raise ValueError("Duas vistas e ângulos finitos são necessários.")
    p=p[::max(1,len(p)//10000)]
    amp=max(float(np.ptp(p,axis=0).max()),1e-9)
    z=[]
    for a in candidatos:
        q=p@matriz_vista(a,0).T
        u,v=q[:,0],q[:,1]
        w=max(float(np.ptp(u)),1e-9);h=max(float(np.ptp(v)),1e-9)
        px=np.rint((u-u.min())/w*31).astype(int);py=np.rint((v-v.min())/h*31).astype(int)
        ocup=np.unique(px+32*py).size/1024
        rec=float(np.std(q[:,2]))/amp
        z.append([min(distancia(a,b) for b in yaws)/90,w/amp,w*h/(amp*amp),ocup,rec])
    return np.asarray(z,float)


def ajustar(exemplos):
    x=np.asarray([e["sinais"] for e in exemplos],float); y=np.asarray([e["ganho_iou"] for e in exemplos],float)
    if len(x)<20 or len({e["grupo"] for e in exemplos})<3:raise ValueError("Treino insuficiente.")
    c=x.mean(0);d=np.maximum(x.std(0),.05); n=(x-c)/d
    w=np.linalg.solve(n.T@n + .5*np.eye(n.shape[1]),n.T@(y-y.mean()))
    return dict(versao=VERSAO,campos=list(NOMES),centro=c.tolist(),desvio=d.tolist(),pesos=w.tolist(),bias=float(y.mean()),treino=len(y))


def predizer(x,m):
    if not m or m.get("versao")!=VERSAO or m.get("campos")!=list(NOMES):raise ValueError("Modelo de próxima vista incompatível.")
    return ((x-np.asarray(m["centro"]))/np.asarray(m["desvio"]))@np.asarray(m["pesos"])+m["bias"]


def recomendar(pontos,vistas,modelo_path):
    """Só consulta; não move câmera, não reconstrói outra forma ou presume certeza."""
    if any(v.yaw_aproximado or v.espelho or v.foco_px or abs(v.pitch)>.5 for v in vistas):
        return {"estado":"abstencao","motivo":"O piloto exige azimutes informados, pitch≈0 e câmera ortográfica."}
    yaws=[v.yaw for v in vistas]
    if len(yaws)<2:return {"estado":"abstencao","motivo":"Faltam duas vistas já medidas."}
    c=[a for a in range(0,180,15) if all(distancia(a,b)>=7.5 for b in yaws)]
    if not c:return {"estado":"abstencao","motivo":"Nenhum novo candidato no conjunto de azimutes."}
    m=json.loads(Path(modelo_path).read_text(encoding="utf-8"));x=matriz(pontos,yaws,c)
    if np.any(~np.isfinite(x)):raise ValueError("Sinais inválidos.")
    s=predizer(x,m);j=int(np.argmax(s)); b=int(np.argmax(x[:,0]))
    if not np.isfinite(s).all() or s[j]<.003:
        return {"estado":"abstencao","motivo":"Sem ganho previsto; preserve a verificação angular."}
    return {"estado":"experimental","angulo_graus":c[j],"angulo_baseline_graus":c[b],
            "ganho_iou_previsto":round(float(s[j]),5),"escopo":"Casca visual de objeto imóvel; não mede ganho real, nem comanda câmera."}
