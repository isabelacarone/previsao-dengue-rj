from math import inf

import pytest

from previsao import metricas

Q = list(range(1, 10))


@pytest.mark.parametrize("y, casos, log", [(5, 0.311111, 0.055244), (12, 5.088889, 0.526629), (0, 3.088889, 1.318216)])
def test_valores_de_referencia(y, casos, log):
    assert metricas.wis(Q, y) == pytest.approx(casos, abs=1e-6)
    assert metricas.wis_log(Q, y) == pytest.approx(log, abs=1e-6)


def test_quantis_todos_zero():
    assert metricas.wis([0] * 9, 10) == pytest.approx(10.0)
    assert metricas.wis([0] * 9, 0) == 0


@pytest.mark.parametrize("nivel, baixo, alto", [(0.50, 4, 6), (0.90, 2, 8)])
def test_cobertura_inclui_os_limites(nivel, baixo, alto):
    assert metricas.cobre(Q, baixo, nivel) and metricas.cobre(Q, alto, nivel)
    assert not metricas.cobre(Q, baixo - 0.001, nivel) and not metricas.cobre(Q, alto + 0.001, nivel)


def test_relativo_e_a_razao_das_somas():
    ref, ultima = [1.0, 9.0], [2.0, 3.0]
    assert metricas.relativo(sum(ref), sum(ultima)) == 2.0
    assert metricas.relativo(sum(ref), sum(ultima)) != sum(a / b for a, b in zip(ref, ultima)) / 2
    assert metricas.relativo(3.0, 0) is None and metricas.relativo(0, 0) not in (inf, 0)
