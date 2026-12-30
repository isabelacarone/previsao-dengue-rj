"""Intervalos ajustados pelos erros passados que já se podiam conferir na data (D-13, calibração conforme, CQR).

Para cada intervalo, na escala log1p: quanto o observado escapou dos intervalos passados alarga, ou
estreita, os novos pelo mesmo tanto. A mediana não muda. As regras são as de modelos.toml, [calibracao].

Isto não garante cobertura: a conta supõe erros permutáveis, e epidemia não é. Por isso os quantis brutos
continuam com o chamador, para comparar a cobertura antes e depois.

As linhas passadas têm de ser previsões fora da amostra da mesma configuração, cenário e semente das novas.
As passadas e as novas têm a chave nivel_recente. O observado é o das referências, o da idade 10.
"""
from bisect import bisect_left, bisect_right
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


class Calibrador:
    """Prepara as linhas passadas uma vez para calibrar várias datas, como o lote faz numa unidade.

    Cada linha é preparada (observado, log1p e o erro de cada cobertura) só quando o seu alvo cabe no limite
    de alguma data pedida: o que é posterior a ela nem é lido. As datas podem vir em qualquer ordem.

    vistos guarda o observado por (geocodigo, sabado_alvo). Ele pode passar de uma unidade a outra, desde que
    os dados, o cenário e a semente sejam os mesmos.
    """

    def __init__(self, linhas_passadas, a, regras, vistos=None):
        self.regras = regras["calibracao"]
        self._limites = [_indices(cobertura) for cobertura in self.regras["coberturas"]]
        self._referencias, self._vistos = Referencias(a), {} if vistos is None else vistos
        # o próximo a preparar fica no fim da lista
        self._pendentes = sorted(linhas_passadas, key=lambda linha: linha["sabado_alvo"], reverse=True)
        self._semanas = []  # sábados-alvo que têm observado, em ordem
        self._erros = []  # um por semana: {grupo: um erro por cobertura para cada linha, em listas paralelas}

    def _grupo(self, linha):
        return linha["h"], bisect_left(self.regras["grupos_nivel"], linha["nivel_recente"])

    def _preparar(self, limite):
        while self._pendentes and self._pendentes[-1]["sabado_alvo"] <= limite:
            linha = self._pendentes.pop()
            geo, sabado = chave = (linha["geocodigo"], linha["sabado_alvo"])
            if chave not in self._vistos:
                self._vistos[chave] = self._referencias.observado(geo, sabado - SEIS)
            if self._vistos[chave] is None:
                continue
            y, q = log1p(self._vistos[chave]), linha["quantis"]
            if not self._semanas or self._semanas[-1] != sabado:
                self._semanas.append(sabado)
                self._erros.append({})
            listas = self._erros[-1].setdefault(self._grupo(linha), [[] for _ in self.regras["coberturas"]])
            for lista, (baixo, alto) in zip(listas, self._limites):
                lista.append(max(log1p(q[baixo]) - y, y - log1p(q[alto])))

    def calibrar(self, linhas_de_t, t) -> tuple[list[dict], dict]:
        """(linhas_de_t com os quantis ajustados, registro dos erros usados). Não altera as entradas.

        O grupo é o horizonte com a faixa do nível recente (0, 1, 2 conforme grupos_nivel). Com menos erros
        que o mínimo no grupo, o intervalo fica como saiu do modelo. registro tem data, primeira e última
        semana-alvo usadas (sábados) e erros, um dict {(h, faixa): quantos}.
        """
        r, limite = self.regras, limite_de_erro(t)
        self._preparar(limite)
        # as últimas semanas-alvo que já se podiam conferir em t
        fim = bisect_right(self._semanas, limite)
        semanas = self._semanas[:fim][-r["janela_semanas"]:]
        amostras = {self._grupo(linha): [[] for _ in r["coberturas"]] for linha in linhas_de_t}
        for erros_da_semana in self._erros[fim - len(semanas):fim]:
            for chave, listas in erros_da_semana.items():
                juntas = amostras.setdefault(chave, [[] for _ in r["coberturas"]])
                for junta, lista in zip(juntas, listas):
                    junta += lista

        # Q por grupo e intervalo: o erro que deixa dentro a fração pedida dos observados passados
        ajustes = {}
        for chave, listas in amostras.items():
            for cobertura, erros in zip(r["coberturas"], listas):
                n = len(erros)
                if n < r["minimo"] or not n:
                    continue
                # o round evita que 270.00000000000003 vire 271
                k = ceil(round((n + 1) * cobertura, 6))
                ajustes[chave, cobertura] = sorted(erros)[min(k, n) - 1]

        saida = []
        for linha in linhas_de_t:
            q = list(linha["quantis"])
            mediana, grupo = log1p(q[MEDIANA]), self._grupo(linha)
            for cobertura, (baixo, alto) in zip(r["coberturas"], self._limites):
                ajuste = ajustes.get((grupo, cobertura), 0)
                if ajuste:
                    q[baixo] = min(log1p(linha["quantis"][baixo]) - ajuste, mediana)
                    q[alto] = max(log1p(linha["quantis"][alto]) + ajuste, mediana)
                    q[baixo], q[alto] = (round(max(expm1(v), 0.0), 6) for v in (q[baixo], q[alto]))
            saida.append(linha | {"quantis": sorted(q)})

        registro = {"data": t, "primeira": min(semanas, default=None), "ultima": max(semanas, default=None),
                    "erros": {chave: len(listas[0]) for chave, listas in sorted(amostras.items())}}
        return saida, registro


def calibrar(linhas_passadas, linhas_de_t, a, t, regras) -> tuple[list[dict], dict]:
    """Calibrador para uma data só; é o que a previsão real usa."""
    return Calibrador(linhas_passadas, a, regras).calibrar(linhas_de_t, t)
