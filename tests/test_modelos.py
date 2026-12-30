"""Atributos, tratamento do atraso, linhas de treino e quantis do LightGBM, com dado sintético."""
from datetime import date, timedelta
from math import isnan, log, log1p
from statistics import fmean

import pytest
from sintetico import ANGRA, ARARUAMA, GEOS, RIO, montar, serie

from previsao import atraso, atributos, populacao, protocolo
from previsao.arquivo import Arquivo, sabado_ref
from previsao.calendario import SEMANA

T = date(2025, 3, 4)
SEIS = timedelta(days=6)
SABADO = date(2025, 3, 1)


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    dados, raiz = montar(tmp_path_factory.mktemp("base"))
    return (Arquivo(dados, raiz=raiz), populacao.carregar(raiz, dados), protocolo.carregar_modelos(raiz))


def linhas_de(a, pop, regras, tratamento="nao", clima=False, r=T):
    return atributos.linhas(a, r, a.municipios, pop, regras, tratamento, clima)


def por_chave(linhas):
    return {(l["geocodigo"], l["h"]): l for l in linhas}


def nomeados(linha, clima):
    nomes = atributos.nomes(protocolo.carregar_modelos(), clima)
    assert len(linha["x"]) == len(nomes)
    return dict(zip(nomes, linha["x"]))


def test_corrigir():
    curva = atraso.curva(protocolo.carregar(), "central")
    assert atributos.corrigir(7, 0, curva) == pytest.approx(20)
    assert atributos.corrigir(0, 0, curva) == 0
    assert isnan(atributos.corrigir(None, 0, curva))
    assert atributos.corrigir(7, 500, curva) == 7  # além do fim da curva, a fração é 1
    assert atributos.corrigir(7, 0, None) == 7


def test_curva_suposta():
    p = protocolo.carregar()
    central, lenta = atraso.curva(p, "central"), atraso.curva(p, "lenta")
    for cenario in p["atraso"]["cenarios"]:
        assert atributos.curva_suposta(p, cenario, "nao") is None
        assert atributos.curva_suposta(p, cenario, "central") == central  # D-04
    assert atributos.curva_suposta(p, "lenta", "otimista") == lenta  # D-05
    for tratamento in ("nao", "central", "otimista"):
        assert atributos.curva_suposta(p, "revisado", tratamento) is None
    with pytest.raises(ValueError):
        atributos.curva_suposta(p, "central", "sim")


def test_lista_fechada_de_atributos():
    regras = protocolo.carregar_modelos()
    sem, com = atributos.nomes(regras, False), atributos.nomes(regras, True)
    assert len(sem) == len(set(sem)) == 15 and com[:15] == sem and len(com) == 21
    assert not {"geocodigo", "ano"} & set(com)


def test_linhas_de_uma_origem(base):
    a, pop, regras = base
    linhas = linhas_de(a, pop, regras, clima=True)
    assert set(por_chave(linhas)) == {(g, h) for g in GEOS for h in (1, 2, 3, 4)}
    l = por_chave(linhas)[RIO, 2]
    assert l["sabado_ref"] == SABADO and l["sabado_alvo"] == SABADO + 2 * SEMANA
    vistos = [a.valor(RIO, SABADO - SEIS - k * SEMANA, T) for k in range(8)]
    assert l["nivel_recente"] == pytest.approx(fmean(vistos[:4]))
    assert l["b"] == pytest.approx(log1p(fmean(vistos[:4])))
    x = nomeados(l, clima=True)
    for k in range(6):
        assert x[f"semana_{k}"] == pytest.approx(log1p(vistos[k]) - l["b"])
    pessoas = populacao.vigente(pop, RIO, T)["pop"]
    assert x["log_pop"] == pytest.approx(log(pessoas))
    assert x["incidencia"] == pytest.approx(log1p(fmean(vistos[:4]) * 100_000 / pessoas))
    assert x["h"] == 2
    alvo = l["sabado_alvo"] - SEIS
    assert x["ano_anterior"] == pytest.approx(log1p(a.valor(RIO, alvo - 52 * SEMANA, T)) - l["b"])
    vizinhas = [a.valor(RIO, alvo - n * SEMANA, T) for n in range(50, 55)]
    assert x["ano_anterior_media"] == pytest.approx(log1p(fmean(vizinhas)) - l["b"])
    somas = [sum(fmean(a.valor(g, SABADO - SEIS - k * SEMANA, T) for k in bloco) for g in GEOS)
             for bloco in (range(4), range(4, 8))]
    assert x["estado"] == pytest.approx(log1p(somas[0]) - log1p(somas[1]))
    # clima: as 4 semanas que terminam 2 antes do sábado de referência, e as 4 anteriores
    dados_de_clima = a.clima(T)
    for nome, bloco in (("recente", range(2, 6)), ("anterior", range(6, 10))):
        esperado = fmean(dados_de_clima[RIO, SABADO - SEIS - k * SEMANA]["temp_med"] for k in bloco)
        assert x[f"temp_med_{nome}"] == pytest.approx(esperado)


def test_tratamento_divide_pela_fracao_da_idade_e_nivel_recente_fica_como_visto(base):
    a, pop, regras = base
    curva = atraso.curva(a.protocolo, "central")
    sem = por_chave(linhas_de(a, pop, regras))[RIO, 1]
    com = por_chave(linhas_de(a, pop, regras, tratamento="central"))[RIO, 1]
    corrigidos = [a.valor(RIO, SABADO - SEIS - k * SEMANA, T) / curva[k] for k in range(4)]
    assert com["b"] == pytest.approx(log1p(fmean(corrigidos))) and com["b"] > sem["b"]
    assert com["nivel_recente"] == sem["nivel_recente"]
    assert nomeados(com, False)["semana_0"] == pytest.approx(log1p(corrigidos[0]) - com["b"])


def test_semana_ausente_continua_ausente(base):
    a, pop, regras = base
    lenta = a.com(cenario="lenta")
    for tratamento in ("nao", "central", "otimista"):
        x = nomeados(por_chave(linhas_de(lenta, pop, regras, tratamento))[RIO, 1], False)
        assert isnan(x["semana_0"]) and not isnan(x["semana_1"])


def test_sem_as_quatro_recentes_vale_a_ultima_presente(tmp_path):
    faltando = [date(2025, 2, 23) - k * SEMANA for k in range(4)]
    dados, raiz = montar(tmp_path, faltando=faltando)
    a = Arquivo(dados, cenario="revisado", raiz=raiz)
    pop, regras = populacao.carregar(raiz, dados), protocolo.carregar_modelos(raiz)
    ultima = serie(RIO)[date(2025, 1, 26)]
    for l in linhas_de(a, pop, regras, "central", clima=True):
        if l["geocodigo"] == RIO:
            assert l["nivel_recente"] == ultima and l["b"] == pytest.approx(log1p(ultima))


def test_municipio_sem_nenhuma_semana_ainda_tem_linha(base):
    a, pop, regras = base
    linhas = linhas_de(a, pop, regras, r=date(2017, 1, 3))  # nenhuma semana acabou
    assert len(linhas) == len(GEOS) * 4
    assert all(l["nivel_recente"] == 0 and l["b"] == 0 for l in linhas)


def verificar_treino(a, pop, regras, t_ajuste):
    """Nenhum alvo depois do corte, e o alvo é o que se via no dia do ajuste."""
    treino = atributos.treino(a, t_ajuste, a.municipios, pop, regras, "central", False)
    corte = sabado_ref(t_ajuste) - 10 * SEMANA
    assert treino and max(l["sabado_alvo"] for l in treino) == corte
    for l in treino:
        visto = a.valor(l["geocodigo"], l["sabado_alvo"] - SEIS, t_ajuste)
        assert l["z"] == pytest.approx(log1p(visto) - l["b"])
    return treino


def test_treino_respeita_o_corte_e_o_alvo_visto(base):
    a, pop, regras = base
    treino = verificar_treino(a.com(cenario="lenta"), pop, regras, T)
    primeira = min(l["sabado_ref"] for l in treino)
    assert primeira == date(2017, 1, 1) + 5 * SEMANA + SEIS  # sexta semana do histórico
    assert {l["geocodigo"] for l in treino} == {RIO, ANGRA, ARARUAMA}


def test_controle_positivo_alvo_com_o_total_e_acusado(base, monkeypatch):
    a, pop, regras = base
    monkeypatch.setattr(atributos, "alvo", lambda a, geo, domingo, t: a.total(geo, domingo))
    with pytest.raises(AssertionError):
        verificar_treino(a.com(cenario="lenta"), pop, regras, T)


def test_cache_de_origens_nao_muda_o_treino(base):
    a, pop, regras = base
    cache = {}
    for t_ajuste in (date(2024, 1, 2), T):
        com_cache = atributos.treino(a, t_ajuste, a.municipios, pop, regras, "nao", True, cache)
        assert repr(com_cache) == repr(atributos.treino(a, t_ajuste, a.municipios, pop, regras, "nao", True))


@pytest.mark.parametrize("tamanho", ["pequeno", "grande"])
def test_quantis_do_lightgbm(base, tamanho):
    pytest.importorskip("lightgbm")
    from previsao import modelo_lgbm

    a, pop, regras = base
    treino = atributos.treino(a, T, a.municipios, pop, regras, "central", True)
    boosters = modelo_lgbm.treinar([l["x"] for l in treino], [l["z"] for l in treino], regras, tamanho)
    assert len(boosters) == len(protocolo.NIVEIS)
    linhas = linhas_de(a, pop, regras, "central", True)
    quantis = modelo_lgbm.prever(boosters, [l["x"] for l in linhas], [l["b"] for l in linhas])
    assert len(quantis) == len(linhas)
    for q in quantis:
        assert len(q) == 9 and q == sorted(q) and q[0] >= 0 and q == [round(v, 6) for v in q]


def test_quantis_cruzados_e_negativos_sao_corrigidos():
    pytest.importorskip("lightgbm")
    from previsao import modelo_lgbm


    class Fixo:
        def __init__(self, z):
            self.z = z

        def predict(self, x):
            return [self.z] * len(x)

    boosters = [Fixo(z) for z in (2, -5, 1, 0, -1, 3, -2, 4, -3)]
    (q,) = modelo_lgbm.prever(boosters, [[0.0]], [1.0])
    assert q == sorted(q) and q[0] == 0 and q.count(0) == 4
