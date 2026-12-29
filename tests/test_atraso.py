import random

import pytest

from previsao import atraso, protocolo

PROTOCOLO = protocolo.carregar()
CENARIOS = PROTOCOLO["atraso"]["cenarios"]
KAPPA = PROTOCOLO["atraso"]["kappa"]


@pytest.mark.parametrize("cenario", CENARIOS)
def test_curva_vai_da_idade_0_ate_a_ultima(cenario):
    pontos = PROTOCOLO["atraso"][cenario]
    curva = atraso.curva(PROTOCOLO, cenario)
    assert len(curva) == pontos["idades"][-1] + 1 and curva[-1] == 1.0
    assert curva == sorted(curva)
    assert [curva[i] for i in pontos["idades"]] == pytest.approx(pontos["vistos"])


def test_curva_interpola_entre_os_pontos():
    assert atraso.curva(PROTOCOLO, "central")[2] == pytest.approx(0.62)
    assert atraso.curva(PROTOCOLO, "rapida")[4] == pytest.approx(0.925)


@pytest.mark.parametrize("cenario", CENARIOS)
@pytest.mark.parametrize("total", [0, 1, 7, 5000])
def test_vistos_nao_diminui_e_termina_no_total(cenario, total):
    curva = atraso.curva(PROTOCOLO, cenario)
    for semente in range(20):
        rng = random.Random(f"{semente}|{cenario}|{total}")
        v = atraso.vistos(total, atraso.fracoes(curva, KAPPA, rng), rng)
        assert len(v) == len(curva) and v == sorted(v) and v[0] >= 0 and v[-1] == total
        if not total:
            assert set(v) == {0}


def test_passo_nulo_nao_recebe_parcela():
    g = atraso.fracoes([0.5, 0.5, 1.0], KAPPA, random.Random("x"))
    assert g[1] == 0 and g[0] > 0 and g[2] > 0


def test_massa_esgotada_nao_quebra():
    assert atraso.vistos(10, [1.0, 0.0, 0.0], random.Random("x")) == [10, 10, 10]


@pytest.mark.parametrize("cenario", CENARIOS)
def test_media_da_idade_0_acompanha_a_curva(cenario):
    curva = atraso.curva(PROTOCOLO, cenario)
    rng = random.Random(cenario)
    n, total = 4000, 1000
    media = sum(atraso.vistos(total, atraso.fracoes(curva, KAPPA, rng), rng)[0] for _ in range(n)) / (n * total)
    assert abs(media - curva[0]) < 0.02


def test_mesma_chave_da_o_mesmo_resultado():
    curva = atraso.curva(PROTOCOLO, "central")

    def sortear():
        g = atraso.fracoes(curva, KAPPA, random.Random("0|central|2024-01-07"))
        return atraso.vistos(300, g, random.Random("0|central|3304557|2024-01-07"))

    assert sortear() == sortear()
