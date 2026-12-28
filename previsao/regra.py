"""Regra de seguir ou parar.

O corte é escolha do projeto, sem referência externa. Foi fixado antes de baixar o histórico
e não muda depois do relatório.
"""
from previsao.calendario import semanas_da_temporada

TEMPORADAS_TESTE = ("2023-24", "2024-25", "2025-26")
TEMPORADAS_TREINO = ("2020-21", "2021-22", "2022-23")  # confirmado pela usuária em 2026-12-28
MAX_AUSENTES = 2
MINIMO_APROVADOS = 83  # de 92 municípios


def ausentes(datas_presentes, temporada):
    """Domingos da temporada sem linha na fonte. Zero informado conta como presente."""
    presentes = set(datas_presentes)
    return [d for d in semanas_da_temporada(temporada) if d not in presentes]


def avaliar_municipio(datas_presentes):
    """Devolve (passa, motivo). O motivo cita cada temporada reprovada."""
    datas_presentes = set(datas_presentes)
    if not datas_presentes:
        return False, "sem nenhuma semana"
    faltas = {t: len(ausentes(datas_presentes, t)) for t in TEMPORADAS_TREINO + TEMPORADAS_TESTE}
    ruins = [f"{t}: {n} semanas ausentes" for t, n in faltas.items() if n > MAX_AUSENTES]
    return not ruins, "; ".join(ruins)


def decidir(aprovados):
    return "seguir" if aprovados >= MINIMO_APROVADOS else "parar"
