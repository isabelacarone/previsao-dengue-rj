"""Intervalos ajustados pelos erros passados que já se podiam conferir na data (D-13, calibração conforme, CQR).

Para cada intervalo, na escala log1p: quanto o observado escapou dos intervalos passados alarga, ou
estreita, os novos pelo mesmo tanto. A mediana não muda. As regras são as de modelos.toml, [calibracao].

Isto não garante cobertura: a conta supõe erros permutáveis, e epidemia não é. Por isso os quantis brutos
continuam com o chamador, para comparar a cobertura antes e depois.

As linhas passadas têm de ser previsões fora da amostra da mesma configuração, cenário e semente das novas.
As passadas e as novas têm a chave nivel_recente. O observado é o das referências, o da idade 10.
"""
from bisect import bisect_left
from math import ceil, expm1, log1p

from previsao.arquivo import sabado_ref
from previsao.protocolo import NIVEIS
from previsao.referencias import IDADE, SEIS, TERCA, Referencias

MEDIANA = NIVEIS.index(0.5)


def limite_de_erro(t):
    """Sábado do alvo mais novo que já dá erro em t: a mesma expressão de referencias.py."""
    return min(sabado_ref(t) - IDADE, t - IDADE - TERCA)


def _indices(cobertura):
    """(limite de baixo, limite de cima) do intervalo central nos quantis."""
    return NIVEIS.index(round((1 - cobertura) / 2, 3)), NIVEIS.index(round((1 + cobertura) / 2, 3))


def _elegiveis(linhas, a, t, janela):
    """[(linha, observado)] das últimas semanas-alvo que já se podiam conferir em t."""
    referencias, limite, vistos, saida = Referencias(a), limite_de_erro(t), {}, []
    for linha in linhas:
        if linha["sabado_alvo"] <= limite:
            chave = (linha["geocodigo"], linha["sabado_alvo"])
            if chave not in vistos:
                vistos[chave] = referencias.observado(chave[0], chave[1] - SEIS)
            if vistos[chave] is not None:
                saida.append((linha, vistos[chave]))
    semanas = set(sorted({linha["sabado_alvo"] for linha, _ in saida})[-janela:])
    return [(linha, y) for linha, y in saida if linha["sabado_alvo"] in semanas]


def calibrar(linhas_passadas, linhas_de_t, a, t, regras) -> tuple[list[dict], dict]:
    """(linhas_de_t com os quantis ajustados, registro dos erros usados). Não altera as entradas.

    O grupo é o horizonte com a faixa do nível recente (0, 1, 2 conforme grupos_nivel). Com menos erros que
    o mínimo no grupo, o intervalo fica como saiu do modelo. registro tem data, primeira e última
    semana-alvo usadas (sábados) e erros, um dict {(h, faixa): quantos}.
    """
    r = regras["calibracao"]

    def grupo(linha):
        return linha["h"], bisect_left(r["grupos_nivel"], linha["nivel_recente"])

    elegiveis = _elegiveis(linhas_passadas, a, t, r["janela_semanas"])
    amostras = {grupo(linha): [] for linha in linhas_de_t}
    for linha, y in elegiveis:
        amostras.setdefault(grupo(linha), []).append((linha["quantis"], log1p(y)))

    # Q por grupo e intervalo: o erro que deixa dentro a fração pedida dos observados passados
    ajustes = {}
    for chave, amostra in amostras.items():
        n = len(amostra)
        if n < r["minimo"] or not n:
            continue
        for cobertura in r["coberturas"]:
            baixo, alto = _indices(cobertura)
            erros = sorted(max(log1p(q[baixo]) - y, y - log1p(q[alto])) for q, y in amostra)
            # o round evita que 270.00000000000003 vire 271
            k = ceil(round((n + 1) * cobertura, 6))
            ajustes[chave, cobertura] = erros[min(k, n) - 1]

    saida = []
    for linha in linhas_de_t:
        q = list(linha["quantis"])
        mediana = log1p(q[MEDIANA])
        for cobertura in r["coberturas"]:
            ajuste = ajustes.get((grupo(linha), cobertura), 0)
            if ajuste:
                baixo, alto = _indices(cobertura)
                q[baixo] = min(log1p(linha["quantis"][baixo]) - ajuste, mediana)
                q[alto] = max(log1p(linha["quantis"][alto]) + ajuste, mediana)
                q[baixo], q[alto] = (round(max(expm1(v), 0.0), 6) for v in (q[baixo], q[alto]))
        saida.append(linha | {"quantis": sorted(q)})

    semanas = [linha["sabado_alvo"] for linha, _ in elegiveis]
    registro = {"data": t, "primeira": min(semanas, default=None), "ultima": max(semanas, default=None),
                "erros": {chave: len(amostra) for chave, amostra in sorted(amostras.items())}}
    return saida, registro
