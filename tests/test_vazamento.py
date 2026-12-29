"""Verificador de vazamento, com os dois controles positivos: o código errado precisa fazê-lo falhar."""
from datetime import date, timedelta

import pytest
from test_arquivo import coleta_de_clima
from test_referencias import (
    RIO,
    SEIS,
    SEMANAS,
    TOTAIS,
    a_mao,
    copia,
    historico,
    por_chave,
    ultima_presente,
)

from previsao import clima
from previsao.arquivo import Arquivo, sabado_ref
from previsao.calendario import SEMANA
from previsao.referencias import Referencias

VENENO = 10**6
CENARIOS = ["central", "rapida", "lenta"]


def montar(dados, t, envenenado, com_copia):
    """Os mesmos dados; no envenenado, tudo o que é posterior a t vira 10**6."""
    corte = sabado_ref(t)

    def serie(ate_hoje):
        return {d: VENENO if envenenado and d + SEIS > corte else v for d, v in TOTAIS.items()
                if ate_hoje or d + SEIS <= corte}

    historico(dados, {RIO: serie(ate_hoje=True)})
    if com_copia:
        anterior = t - SEMANA
        copia(dados, f"{anterior}_120000", {d: v for d, v in TOTAIS.items() if d + SEIS < anterior})
        copia(dados, f"{t}_120000", serie(ate_hoje=envenenado))  # a cópia do dia não tem o futuro
    if envenenado:
        for depois in (1, 7):
            dia = t + timedelta(days=depois)
            copia(dados, f"{dia}_120000", dict.fromkeys(SEMANAS, VENENO))
    coleta_de_clima(dados, f"{t - SEMANA}_000000", 1.0)
    if envenenado:
        coleta_de_clima(dados, f"{t + SEMANA}_120000", float(VENENO))
    return Arquivo(dados)


def verificar_sem_vazamento(prever, montar, t):
    limpo, envenenado = montar(envenenado=False), montar(envenenado=True)
    saida = prever(limpo, t)
    assert all(saida), "sem saída não há o que verificar"
    assert prever(envenenado, t) == saida


def montagem(tmp_path, t, com_copia, cenario):
    def fazer(envenenado):
        pasta = tmp_path / ("envenenado" if envenenado else "limpo")
        return montar(pasta, t, envenenado, com_copia).com(cenario=cenario)
    return fazer


def referencias(classe):
    def prever(a, t):
        return classe(a).prever(t, [RIO]), a.clima(t)
    return prever


class LeSemanaSeguinte(Referencias):
    """Errada de propósito: usa a semana que termina depois do sábado de referência."""

    def _ponto(self, nome, geo, alvo, t, g):
        if nome == "ultima_semana":
            return self.arquivo.total(geo, sabado_ref(t) - SEIS + SEMANA)
        return super()._ponto(nome, geo, alvo, t, g)


class ObservaTotal(Referencias):
    """Errada de propósito: o erro usa o total final, que na data ainda não se via."""

    def observado(self, geo, domingo_alvo):
        return self.arquivo.total(geo, domingo_alvo)


# terça, e também domingo: nele o alvo mais novo ainda não completou a idade 10
@pytest.mark.parametrize("t", [date(2025, 3, 4), date(2025, 3, 2)])
@pytest.mark.parametrize("com_copia", [False, True])
@pytest.mark.parametrize("cenario", CENARIOS)
def test_o_que_e_posterior_nao_muda_a_saida(tmp_path, cenario, com_copia, t):
    fazer = montagem(tmp_path, t, com_copia, cenario)
    arquivos = {v: fazer(v) for v in (False, True)}
    verificar_sem_vazamento(referencias(Referencias), lambda envenenado: arquivos[envenenado], t)


@pytest.mark.parametrize("com_copia", [False, True])
def test_controle_positivo_ler_a_semana_seguinte_e_acusado(tmp_path, com_copia):
    t = date(2025, 3, 4)
    arquivos = {v: montagem(tmp_path, t, com_copia, "central")(v) for v in (False, True)}
    with pytest.raises(AssertionError):
        verificar_sem_vazamento(referencias(LeSemanaSeguinte), lambda envenenado: arquivos[envenenado], t)


def verificar_erro_idade_10(refs, t):
    """Confere os quantis da última semana contra a conta à mão, com o observado na idade 10."""
    a = refs.arquivo
    saida = por_chave(refs.prever(t, [RIO]))
    g = 1 if a.cenario == "lenta" else 0
    for h in (1, 2, 3, 4):
        assert saida["ultima_semana", RIO, h]["quantis"] == pytest.approx(a_mao(a, t, h, g, ultima_presente(a)))


@pytest.mark.parametrize("cenario", CENARIOS)
def test_erro_usa_o_valor_na_idade_10(tmp_path, cenario):
    verificar_erro_idade_10(Referencias(Arquivo(historico(tmp_path), cenario=cenario)), date(2025, 3, 4))


def test_controle_positivo_observar_o_total_e_acusado(tmp_path):
    a = Arquivo(historico(tmp_path), cenario="lenta")
    semana = date(2024, 3, 3)
    assert a.valor(RIO, semana, semana + SEIS + timedelta(days=73)) != a.total(RIO, semana)
    with pytest.raises(AssertionError):
        verificar_erro_idade_10(ObservaTotal(a), date(2025, 3, 4))


def test_clima_usado_na_verificacao_tem_dados(tmp_path):
    a = montar(tmp_path, date(2025, 3, 4), envenenado=True, com_copia=False)
    assert {v["temp_med"] for v in a.clima(date(2025, 3, 4)).values()} == {1.0}
    assert set(a.clima(date(2025, 3, 4))[RIO, date(2025, 1, 5)]) == set(clima.CAMPOS)
