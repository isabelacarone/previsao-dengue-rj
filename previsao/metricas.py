"""WIS, cobertura e razão das somas. As regras são as de protocolo.toml, [metricas].

q são os quantis na ordem de protocolo.NIVEIS e y é o valor observado.
"""
from math import log1p

from previsao.protocolo import NIVEIS

LIMITES = {nivel: (NIVEIS.index(round((1 - nivel) / 2, 3)), NIVEIS.index(round((1 + nivel) / 2, 3)))
           for nivel in (0.50, 0.90)}


def wis(q, y):
    """Weighted interval score da mediana e dos 4 intervalos: 2/9 da soma das perdas pinball."""
    return 2 / 9 * sum(max(n * (y - v), (n - 1) * (y - v)) for n, v in zip(NIVEIS, q, strict=True))


def wis_log(q, y):
    return wis([log1p(v) for v in q], log1p(y))


def cobre(q, y, nivel):
    """Se y cai no intervalo central desse nível (0.50 ou 0.90), limites inclusivos."""
    baixo, alto = LIMITES[nivel]
    return q[baixo] <= y <= q[alto]


def relativo(soma, soma_ultima):
    """WIS relativo: soma da referência sobre a soma de "última semana". Sem denominador, sem valor."""
    return soma / soma_ultima if soma_ultima else None
