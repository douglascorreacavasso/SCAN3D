"""Refinamento finito de cobertura de raios; nunca preenche voxels desconhecidos."""
from itertools import combinations
from .limites_volume import limites

MAX_INDETERMINADOS = 18

def _raios(p, axes):
    x,y,z = p
    pares={"front":(x,-y),"side":(-z,-y),"top":(x,z)}
    return tuple((a,*pares[a]) for a in axes)

def limites_refinados(payload, *, motriz=False):
    """Retorna mínimo exato para problemas pequenos, mantendo o limite conservador fora deles.

    Certificação condicional às hipóteses virtuais e projeções exatas do módulo limites.
    Não retorna a ocupação escolhida na busca combinatória como geometria reconstruída.
    """
    base=limites(payload,motriz=motriz)
    if base.get("estado")!="limites_discretos":
        return base
    forced=base["ocupacao_forcada"]
    unknown=base["ocupacao_indeterminada"]
    old=base["volume_virtual"]
    if old["inferior"]==old["superior"]:
        return {**base,"refinamento":{"estado":"minimo_exato","metodo":"limites_coincidentes",
                                   "combinacoes":0,"inferior_original":old["inferior"]}}
    if len(unknown)>MAX_INDETERMINADOS:
        return {**base,"refinamento":{"estado":"limite_conservador","motivo":"dominio_combinatorio_grande",
                                   "combinacoes":0,"inferior_original":old["inferior"]}}
    axes=[v["axis"] for v in payload["vistas"]]
    covered={r for p in forced for r in _raios(p,axes)}
    remaining=sorted({r for p in unknown for r in _raios(p,axes)}-covered)
    index={r:i for i,r in enumerate(remaining)}
    masks=[sum(1<<index[r] for r in _raios(p,axes) if r in index) for p in unknown]
    target=(1<<len(remaining))-1
    examined=0
    for size in range(old["inferior"]-len(forced),len(unknown)+1):
        for group in combinations(masks,size):
            examined+=1
            got=0
            for m in group: got|=m
            if got==target:
                lower=size+len(forced)
                return {**base,"volume_virtual":{"inferior":lower,"superior":old["superior"],
                   "ponto":lower if lower==old["superior"] else None},
                   "refinamento":{"estado":"minimo_exato","metodo":"enumeracao_cardinal_ascendente",
                                  "combinacoes":examined,"inferior_original":old["inferior"]}}
    # The upper hull covers all marked rays by construction; this is a defensive consistency check.
    return {"estado":"abster","motivo":"cobertura_inconsistente","volume_virtual":None,"homologado":False}
