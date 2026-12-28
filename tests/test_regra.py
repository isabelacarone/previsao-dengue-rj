import pytest

from previsao import regra
from previsao.calendario import semanas_da_temporada

TODAS = regra.TEMPORADAS_TREINO + regra.TEMPORADAS_TESTE
COMPLETO = {d for t in TODAS for d in semanas_da_temporada(t)}


def test_completo_passa():
    assert regra.avaliar_municipio(COMPLETO) == (True, "")


@pytest.mark.parametrize("nome", TODAS)
def test_limite_de_ausentes(nome):
    semanas = semanas_da_temporada(nome)
    assert regra.avaliar_municipio(COMPLETO - set(semanas[:2]))[0]
    passa, motivo = regra.avaliar_municipio(COMPLETO - set(semanas[:3]))
    assert not passa and nome in motivo


def test_sem_semana_reprova():
    assert regra.avaliar_municipio([]) == (False, "sem nenhuma semana")


def test_decidir():
    assert regra.decidir(83) == "seguir"
    assert regra.decidir(82) == "parar"
