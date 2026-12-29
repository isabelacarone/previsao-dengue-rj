"""Ponto e quantis das três referências. As regras são as de protocolo.toml, [referencias].

O ponto na data t é o que a referência diria com o que se sabia em t. Os quantis vêm dos erros que o
mesmo ponto teria cometido em datas anteriores (origens) cujo alvo, em t, já tinha idade para ser
conferido: log1p(observado) - log1p(ponto), com os dois sinais, de cada município, referência,
horizonte e lacuna.

Tudo é lido por Arquivo.valor, semana a semana. O total final do histórico não é lido aqui.
"""
from bisect import insort
from datetime import timedelta
from math import expm1, log1p
from statistics import fmean, quantiles

from previsao.arquivo import sabado_ref
from previsao.calendario import SEMANA, inicio_se1, semana_de

NOMES = ("ultima_semana", "ano_anterior", "media_historica")
CORTES = (1, 2, 4, 10, 20, 30, 36, 38, 39)  # de n=40, um para cada nível de protocolo.NIVEIS
SEIS = timedelta(days=6)  # do domingo ao sábado da semana
TERCA = timedelta(days=3)  # do sábado de referência à data da previsão
IDADE = 10 * SEMANA  # idade mínima do alvo para o erro contar


class Referencias:
    """Guarda os erros já calculados. Chamar datas em ordem crescente reaproveita todos."""

    def __init__(self, arquivo):
        self.arquivo = arquivo
        self._amostras = {}  # (geo, nome, h, lacuna) -> [próxima origem, erros em ordem]

    def observado(self, geo, domingo_alvo):
        """O valor do alvo como se via na idade 10."""
        return self.arquivo.valor(geo, domingo_alvo, domingo_alvo + SEIS + IDADE + TERCA)

    def prever(self, t, municipios, horizontes=(1, 2, 3, 4)):
        """Uma linha por referência, município e horizonte. Sem ponto ou sem erro, a linha não existe."""
        referencia = sabado_ref(t)
        # o sábado do alvo mais novo que já dá erro; no domingo e na segunda, a idade 10 dele é depois de t
        limite = min(referencia - IDADE, t - IDADE - TERCA)
        saida = []
        for geo in municipios:
            ultima = self._presente(geo, referencia - SEIS, t)[0]
            for nome in NOMES:
                lacuna = 0
                if nome == "ultima_semana":
                    if ultima is None:
                        continue
                    lacuna = (referencia - ultima - SEIS) // SEMANA
                for h in horizontes:
                    sabado_alvo = referencia + h * SEMANA
                    ponto = self._ponto(nome, geo, sabado_alvo - SEIS, t, lacuna)
                    if ponto is None:
                        continue
                    erros = self._amostra(nome, geo, h, lacuna, limite)
                    if erros:
                        saida.append({"referencia": nome, "geocodigo": geo, "h": h, "sabado_ref": referencia,
                                      "sabado_alvo": sabado_alvo, "ponto": round(ponto, 6),
                                      "quantis": _quantis(ponto, erros)})
        return saida

    def _presente(self, geo, domingo, t):
        """(domingo, casos) da semana presente em t mais recente até esse domingo, ou (None, None)."""
        inicio = self.arquivo.inicio(geo)
        while domingo >= inicio:
            casos = self.arquivo.valor(geo, domingo, t)
            if casos is not None:
                return domingo, casos
            domingo -= SEMANA
        return None, None

    def _ponto(self, nome, geo, alvo, t, lacuna):
        """Ponto da referência para a semana que começa no domingo alvo, com o que se sabia em t."""
        if nome == "ultima_semana":
            return self._presente(geo, sabado_ref(t) - lacuna * SEMANA - SEIS, t)[1]
        ano, se = semana_de(alvo)
        semanas = (min(se, 52) - 1) * SEMANA
        if nome == "ano_anterior":
            return self._presente(geo, inicio_se1(ano - 1) + semanas, t)[1]
        anteriores = [v for a in range(self.arquivo.inicio(geo).year - 1, ano)
                      if (v := self.arquivo.valor(geo, inicio_se1(a) + semanas, t)) is not None]
        return fmean(anteriores) if anteriores else None

    def _amostra(self, nome, geo, h, lacuna, limite):
        """Erros, com os dois sinais e em ordem, das origens cujo alvo termina até o limite."""
        chave = (geo, nome, h, lacuna)
        estado = self._amostras.get(chave)
        # se t voltou, a amostra tem origem que ainda não se podia ver: refaz
        if estado is None or estado[0] - SEMANA + h * SEMANA > limite:
            estado = self._amostras[chave] = [self.arquivo.inicio(geo) + SEIS, []]
        origem, erros = estado
        while origem + h * SEMANA <= limite:
            alvo = origem + h * SEMANA - SEIS
            ponto = self._ponto(nome, geo, alvo, origem + TERCA, lacuna)
            if ponto is not None and (visto := self.observado(geo, alvo)) is not None:
                erro = log1p(visto) - log1p(ponto)
                insort(erros, erro)
                insort(erros, -erro)
            origem += SEMANA
        estado[0] = origem
        return erros


def _quantis(ponto, erros):
    """Os 9 quantis do ponto. A amostra é simétrica, e a mediana é o próprio ponto."""
    cortes = quantiles(erros, n=40, method="inclusive")
    return [round(max(0.0, expm1(log1p(ponto) + cortes[c - 1])), 6) for c in CORTES]
