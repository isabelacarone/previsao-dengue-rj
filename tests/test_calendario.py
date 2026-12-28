from datetime import date

import pytest

from previsao.calendario import INICIO_HISTORICO, grade, inicio_se1, semana_de, semanas_da_temporada, temporada


def test_inicio_se1():
    assert inicio_se1(2025) == date(2024, 12, 29)
    assert inicio_se1(2010) == date(2010, 1, 3) == INICIO_HISTORICO


def test_anos_com_se53():
    com_53 = [a for a in range(2010, 2027) if (inicio_se1(a + 1) - inicio_se1(a)).days == 53 * 7]
    assert com_53 == [2014, 2020, 2025]
    assert semana_de(date(2025, 12, 28)) == (2025, 53)
    assert semana_de(date(2026, 1, 3)) == (2025, 53)
    assert semana_de(date(2026, 1, 4)) == (2026, 1)


def test_semana_de_antes_da_virada():
    assert semana_de(date(2024, 12, 31)) == (2025, 1)


@pytest.mark.parametrize("dia, nome", [
    (date(2025, 10, 5), "2025-26"), (date(2025, 9, 28), "2024-25"), (date(2025, 12, 28), "2025-26"),
])
def test_temporada(dia, nome):
    assert temporada(dia) == nome


@pytest.mark.parametrize("nome, n", [("2025-26", 53), ("2020-21", 53), ("2023-24", 52)])
def test_semanas_da_temporada(nome, n):
    semanas = semanas_da_temporada(nome)
    assert len(semanas) == n
    assert {temporada(d) for d in semanas} == {nome}
    assert semana_de(semanas[0])[1] == 41 and semana_de(semanas[-1])[1] == 40


def test_grade_so_tem_domingos():
    assert grade(date(2010, 1, 1), date(2010, 1, 17)) == [date(2010, 1, 3), date(2010, 1, 10), date(2010, 1, 17)]
