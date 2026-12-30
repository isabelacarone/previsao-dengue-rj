"""Calibração dos intervalos (D-13): o que alarga, o que estreita e quais erros entram. Dado sintético."""
import copy
from datetime import date, timedelta

import pytest
from sintetico import ANGRA, RIO, montar

from previsao import calibrar, protocolo
from previsao.arquivo import Arquivo, sabado_ref
from previsao.calendario import SEMANA

T = date(2025, 3, 4)  # terça
DOMINGO = date(2025, 3, 2)  # o alvo mais novo de terça ainda não completou a idade 10
SEIS = timedelta(days=6)
ESTREITO = [90, 92, 94, 96, 100, 104, 106, 108, 110]  # todo acima do que se observa em Angra
LARGO = [0, 0, 0, 1, 40, 5000, 20000, 50000, 90000]
ATUAL = [30, 35, 40, 45, 50, 55, 60, 65, 70]


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    dados, raiz = montar(tmp_path_factory.mktemp("cal"))
    return Arquivo(dados, cenario="revisado", raiz=raiz), protocolo.carregar_modelos(raiz)


def com_minimo(regras, minimo):
    regras = copy.deepcopy(regras)
    regras["calibracao"]["minimo"] = minimo
    return regras


def linha(geo, h, sabado_alvo, quantis, nivel=50.0):
    return {"referencia": "lightgbm", "geocodigo": geo, "h": h, "sabado_ref": sabado_alvo - h * SEMANA,
            "sabado_alvo": sabado_alvo, "ponto": quantis[4], "quantis": list(quantis), "nivel_recente": nivel}


def passadas(quantis, t=T, semanas=70, copias=1, geo=ANGRA, h=1, nivel=50.0):
    """Linhas com alvo em cada um dos últimos sábados até o sábado de referência de t."""
    return [linha(geo, h, sabado_ref(t) - k * SEMANA, quantis, nivel) for k in range(semanas)] * copias


def atual(t=T, h=1, nivel=50.0, quantis=ATUAL):
    return [linha(ANGRA, h, sabado_ref(t) + h * SEMANA, quantis, nivel)]


def calibradas(base, antigas, novas=None, t=T, minimo=20):
    a, regras = base
    return calibrar.calibrar(antigas, atual(t) if novas is None else novas, a, t, com_minimo(regras, minimo))


def verificar_forma(q):
    assert len(q) == 9 and q == sorted(q) and q[0] >= 0 and q == [round(v, 6) for v in q]
    assert q[4] == ATUAL[4]


def test_intervalos_passados_estreitos_alargam_os_novos(base):
    (nova,), _ = calibradas(base, passadas(ESTREITO))
    q = nova["quantis"]
    verificar_forma(q)
    assert all(q[i] < ATUAL[i] for i in range(4))
    assert all(q[i] >= ATUAL[i] for i in range(5, 9))


def test_intervalos_passados_largos_estreitam_sem_passar_da_mediana(base):
    (nova,), _ = calibradas(base, passadas(LARGO))
    q = nova["quantis"]
    verificar_forma(q)
    assert q != ATUAL
    assert all(ATUAL[i] <= q[i] <= ATUAL[4] for i in range(4))
    assert all(ATUAL[4] <= q[i] <= ATUAL[i] for i in range(5, 9))
    # no de 50% a sobra é maior que o intervalo: os dois limites encostam na mediana, sem cruzar
    assert q[3] == q[5] == ATUAL[4]


def test_menos_de_200_erros_no_grupo_nao_muda_nada(base):
    a, regras = base
    assert regras["calibracao"]["minimo"] == 200
    antigas = passadas(ESTREITO, semanas=62, copias=4)  # 62 sábados, 52 deles na janela: 208
    novas = atual()
    saida, registro = calibrar.calibrar(antigas[:199], novas, a, T, regras)
    assert saida == novas and sum(registro["erros"].values()) < 200
    saida, registro = calibrar.calibrar(antigas, novas, a, T, regras)
    assert saida != novas and registro["erros"][1, 2] == 208


@pytest.mark.parametrize(("t", "ultima"), [(T, date(2024, 12, 21)), (DOMINGO, date(2024, 12, 14))],
                         ids=["terca", "domingo"])
def test_so_entra_erro_que_ja_se_podia_ver(base, t, ultima):
    _, registro = calibradas(base, passadas(ESTREITO, t), t=t)
    assert registro["data"] == t
    assert registro["ultima"] == ultima
    assert registro["primeira"] == ultima - 51 * SEMANA
    assert registro["erros"] == {(1, 2): 52}


def verificar_limite(base, t):
    _, registro = calibradas(base, passadas(ESTREITO, t), t=t)
    assert registro["ultima"] <= min(sabado_ref(t) - 10 * SEMANA, t - 10 * SEMANA - timedelta(days=3))


@pytest.mark.parametrize("t", [T, DOMINGO], ids=["terca", "domingo"])
def test_controle_positivo_alvo_com_idade_0_e_acusado(base, monkeypatch, t):
    verificar_limite(base, t)
    monkeypatch.setattr(calibrar, "limite_de_erro", sabado_ref)
    with pytest.raises(AssertionError):
        verificar_limite(base, t)


def test_grupos_por_horizonte_e_nivel_recente(base):
    niveis = {0: 0, 0.25: 1, 10: 1, 10.25: 2}
    antigas = [l for h in (1, 2) for n in niveis for l in passadas(ESTREITO, h=h, nivel=n)]
    _, registro = calibradas(base, antigas)
    assert registro["erros"] == {(h, faixa): 52 * list(niveis.values()).count(faixa)
                                 for h in (1, 2) for faixa in (0, 1, 2)}
    # erro de um grupo não mexe em linha de outro
    novas = atual(h=1, nivel=0) + atual(h=2, nivel=0) + atual(h=1, nivel=500)
    saida, registro = calibradas(base, passadas(ESTREITO, h=1, nivel=0), novas)
    assert saida[0] != novas[0] and saida[1:] == novas[1:]
    assert registro["erros"] == {(1, 0): 52, (2, 0): 0, (1, 2): 0}


def test_alvo_sem_valor_na_idade_10_fica_de_fora(tmp_path):
    ultimo = date(2024, 12, 21)
    dados, raiz = montar(tmp_path, faltando=[ultimo - SEIS])
    a = Arquivo(dados, cenario="revisado", raiz=raiz)
    antigas = passadas(ESTREITO, geo=RIO)
    _, registro = calibrar.calibrar(antigas, atual(), a, T, com_minimo(protocolo.carregar_modelos(raiz), 20))
    assert registro["ultima"] == ultimo - SEMANA and registro["erros"] == {(1, 2): 52}


def test_sem_erro_nenhum_e_sem_mudar_a_entrada(base):
    novas = atual()
    saida, registro = calibradas(base, [], novas)
    assert saida == novas and saida[0] is not novas[0]
    assert registro == {"data": T, "primeira": None, "ultima": None, "erros": {(1, 2): 0}}
    antigas = passadas(ESTREITO)
    copias = copy.deepcopy((antigas, novas))
    saida, _ = calibradas(base, antigas, novas)
    assert (antigas, novas) == copias and saida != novas
    assert set(saida[0]) == set(novas[0])
