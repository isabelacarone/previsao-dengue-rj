"""Semanas epidemiológicas (domingo a sábado) e temporadas da SE 41 à SE 40."""
from datetime import date, timedelta

SEMANA = timedelta(days=7)
INICIO_HISTORICO = date(2010, 1, 3)


def inicio_se1(ano):
    """Domingo da semana que contém 4 de janeiro."""
    j = date(ano, 1, 4)
    return j - timedelta(days=(j.weekday() + 1) % 7)


def semana_de(data):
    """(ano epidemiológico, SE) de qualquer data."""
    ano = data.year + 1
    while inicio_se1(ano) > data:
        ano -= 1
    return ano, (data - inicio_se1(ano)).days // 7 + 1


def grade(inicio, fim):
    """Domingos de início de semana, de inicio a fim, inclusive."""
    dia = inicio + timedelta(days=(6 - inicio.weekday()) % 7)
    domingos = []
    while dia <= fim:
        domingos.append(dia)
        dia += SEMANA
    return domingos


def temporada(data_ini_se):
    """Nome da temporada, como "2025-26"."""
    ano, se = semana_de(data_ini_se)
    if se < 41:
        ano -= 1
    return f"{ano}-{(ano + 1) % 100:02d}"


def semanas_da_temporada(nome):
    ano = int(nome[:4])
    return grade(inicio_se1(ano) + 40 * SEMANA, inicio_se1(ano + 1) + 39 * SEMANA)
