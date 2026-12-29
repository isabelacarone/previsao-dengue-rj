"""Atraso de notificação simulado: curvas do protocolo e sorteio do que já se via em cada idade.

Idade 0 é a última semana completa. As curvas são premissa, não medida (ver protocolo.toml).
Quem chama cria os geradores (random.Random) a partir de uma chave em texto, o que repete o sorteio.
"""


def curva(protocolo, cenario):
    """[p(0), ..., p(D) = 1], a fração média do total visível em cada idade, com interpolação linear."""
    pontos = protocolo["atraso"][cenario]
    pares = list(zip(pontos["idades"], pontos["vistos"]))
    saida = []
    for i in range(len(pares) - 1):
        (a, pa), (b, pb) = pares[i], pares[i + 1]
        saida +=[pa + (pb - pa) * (i - a) / (b - a) for i in range(a, b)]
    return saida + [pares[-1][1]]


def fracoes(curva, kappa, rng):
    """Peso de cada idade numa semana: uma Dirichlet sem normalizar, comum aos municípios."""
    return [rng.gammavariate(kappa * (b - a), 1) if b > a else 0.0 for a, b in zip([0] + curva, curva)]


def vistos(total, g, rng):
    """Acumulado por idade, repartindo o total com binomiais sucessivas. Nunca diminui e termina no total."""
    resto, massa, acumulado, saida = total, sum(g), 0, []
    for i, x in enumerate(g):
        if i == len(g) - 1:
            n = resto
        else:
            n = rng.binomialvariate(resto, min(1.0, x / massa) if massa > 0 else 1.0)
        acumulado, resto, massa = acumulado + n, resto - n, massa - x
        saida.append(acumulado)
    return saida
