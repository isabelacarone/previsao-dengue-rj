"""AutoARIMA por município (D-10): a forma é escolhida numa data e atualizada com os dados de cada semana.

A série é log1p dos casos como se viam na data, desde o início do histórico, sem deslocar índice: semana
ausente fica NaN no lugar dela, inclusive no fim, e h continua contando do sábado de referência. A
sazonalidade anual entra por pares de seno e cosseno e o ARIMA é sem sazonalidade. As regras são as de
modelos.toml, [arima].

config é um dict com fourier (número de pares), clima (bool), tratamento ("nao", "central" ou "otimista") e
regras (o modelos.toml carregado).

Reserva: com a série parada, o ajuste sai sem dinâmica (p = d = q = 0) e prevê zero mesmo com casos novos.
Nesse caso, e quando o ajuste ou a atualização falham, a previsão é um passeio aleatório. prever devolve o
município e o motivo; nenhum valor é impresso.

Uma thread por processo: as variáveis abaixo só valem se este módulo for importado antes do NumPy.
"""
import os

for _variavel in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_variavel, "1")

from datetime import timedelta
from math import cos, log1p, nan, pi, sin
from statistics import NormalDist

import numpy as np
from statsforecast.models import AutoARIMA

from previsao import protocolo
from previsao.arquivo import sabado_ref
from previsao.atributos import corrigir, curva_suposta
from previsao.calendario import INICIO_HISTORICO, SEMANA

SEIS = timedelta(days=6)  # do domingo ao sábado da semana
INTERVALOS = [50, 80, 90, 95]
# chaves do statsforecast, na ordem de protocolo.NIVEIS
CHAVES = ("lo-95", "lo-90", "lo-80", "lo-50", "mean", "hi-50", "hi-80", "hi-90", "hi-95")


def _domingos(a, geo, t):
    """Domingos de todas as semanas acabadas, desde o início do histórico do município."""
    domingo, referencia, saida = a.inicio(geo), sabado_ref(t), []
    while domingo + SEIS <= referencia:
        saida.append(domingo)
        domingo += SEMANA
    return saida


def serie(a, geo, t, curva) -> np.ndarray:
    """log1p de cada semana como se via em t, corrigida se houver curva; NaN na semana ausente."""
    referencia = sabado_ref(t)
    return np.array([log1p(corrigir(a.valor(geo, d, t), (referencia - d - SEIS) // SEMANA, curva))
                     for d in _domingos(a, geo, t)], dtype=float)


def _exogenas(domingos, geo, config, dados_de_clima):
    """Uma linha por semana: clima de w - atraso (faltante repete o último) e os pares de Fourier."""
    r = config["regras"]
    campos = r["atributos"]["clima_campos"] if config["clima"] else []
    atraso = r["arima"]["clima_atraso_semanas"] * SEMANA
    ultimo = [nan] * len(campos)
    linhas = []
    for d in domingos:
        semana_de_clima = dados_de_clima.get((geo, d - atraso), {}) if campos else {}
        ultimo = [u if (v := semana_de_clima.get(c)) is None else v for c, u in zip(campos, ultimo)]
        # a fase conta do calendário, e não do começo da série: é a mesma no ajuste e na atualização
        fase = 2 * pi * ((d - INICIO_HISTORICO) // SEMANA) / r["arima"]["periodo"]
        linhas.append(ultimo + [f(k * fase) for k in range(1, config["fourier"] + 1) for f in (sin, cos)])
    return np.array(linhas, dtype=float).reshape(len(domingos), len(campos) + 2 * config["fourier"])


def _entradas(a, geo, t, config, dados_de_clima):
    """(y, X, X_futuro) do modelo. Sem clima e sem Fourier, X e X_futuro são None.

    Com X, a série começa na primeira semana em que ele está completo.
    """
    y = serie(a, geo, t, curva_suposta(a.protocolo, a.cenario, config["tratamento"]))
    if not config["clima"] and not config["fourier"]:
        return y, None, None
    domingos = _domingos(a, geo, t)
    horizonte = max(a.protocolo["horizonte"]["horizontes"])
    proximo = sabado_ref(t) - SEIS
    futuros = [proximo + h * SEMANA for h in range(1, horizonte + 1)]
    if config["clima"] and dados_de_clima is None:
        dados_de_clima = a.clima(t)
    x = _exogenas(domingos + futuros, geo, config, dados_de_clima)
    completas = np.flatnonzero(~np.isnan(x[:len(y)]).any(axis=1))
    inicio = completas[0] if completas.size else len(y)
    return y[inicio:], x[inicio:len(y)], x[len(y):]


def parada(arma) -> bool:
    """Forma sem dinâmica: p = d = q = 0. arma é (p, q, P, Q, m, d, D)."""
    return arma[0] == 0 and arma[1] == 0 and arma[5] == 0


def escolher_forma(a, geo, t_S, config, dados_de_clima=None) -> dict:
    """Escolhe a ordem e os coeficientes com o que se sabia em t_S.

    Devolve {"modelo", "motivo"}; com motivo, o município usa a reserva até a próxima escolha.
    dados_de_clima é a.clima(t_S), se o chamador já o tiver.
    """
    y, x, _ = _entradas(a, geo, t_S, config, dados_de_clima)
    # semana vazia no fim estraga o ajuste do statsforecast 2.1.1: com X dá erro e sem X muda a forma em
    # silêncio; em prever ela fica, para o horizonte continuar contando do sábado de referência
    presentes = np.flatnonzero(~np.isnan(y))
    if presentes.size:
        fim = presentes[-1] + 1
        y, x = y[:fim], None if x is None else x[:fim]
    if not len(y):
        return {"modelo": None, "motivo": "sem semana com clima completo"}
    modelo = AutoARIMA(season_length=1, seasonal=False, max_d=config["regras"]["arima"]["max_d"])
    try:
        modelo.fit(y, X=x)
        sem_dinamica = parada(modelo.model_["arma"])
    except Exception as erro:  # noqa: BLE001 - qualquer falha vai para a reserva, que é registrada
        return {"modelo": None, "motivo": f"erro no ajuste ({type(erro).__name__})"}
    return {"modelo": modelo, "motivo": "forma sem dinâmica (p=d=q=0)" if sem_dinamica else None}


def _em_casos(q):
    with np.errstate(over="ignore"):
        casos = np.maximum(np.expm1(q), 0).round(6)
    casos.sort(axis=1)
    return casos


def _passeio(y, horizontes, semanas):
    """Quantis em log1p do passeio aleatório: centro no último y presente, desvio das últimas diferenças."""
    presentes = y[~np.isnan(y)]
    ponto = presentes[-1] if presentes.size else 0.0
    diferencas = np.diff(y[-(semanas + 1):])
    diferencas = diferencas[~np.isnan(diferencas)]
    variancia = np.mean(diferencas**2) if diferencas.size else 0.0
    z = np.array([NormalDist().inv_cdf(n) for n in protocolo.NIVEIS])
    return ponto + z * np.sqrt(variancia * np.arange(1, horizontes + 1))[:, None]


def prever(forma, a, geo, t, config, dados_de_clima=None) -> tuple[list[dict], list[dict]]:
    """(linhas de previsão em t, reservas usadas). A ordem e os coeficientes de forma não mudam.

    reservas é vazia ou tem um dict com geocodigo e motivo.
    """
    horizontes = a.protocolo["horizonte"]["horizontes"]
    motivo, casos = forma["motivo"], None
    y, x, x_futuro = _entradas(a, geo, t, config, dados_de_clima)
    if motivo is None:
        try:
            r = forma["modelo"].forward(y, h=max(horizontes), X=x, X_future=x_futuro, level=INTERVALOS)
            casos = _em_casos(np.column_stack([np.asarray(r[c], dtype=float) for c in CHAVES]))
        except Exception as erro:  # noqa: BLE001 - mesma reserva de escolher_forma
            motivo = f"erro na atualização ({type(erro).__name__})"
        else:
            if not np.isfinite(casos).all():
                motivo = "previsão não finita"
    if motivo is not None:
        # a série inteira: a reserva não depende do clima
        y = serie(a, geo, t, curva_suposta(a.protocolo, a.cenario, config["tratamento"]))
        casos = _em_casos(_passeio(y, max(horizontes), config["regras"]["arima"]["reserva_semanas"]))

    referencia = sabado_ref(t)
    linhas = [{"referencia": "autoarima", "geocodigo": geo, "h": h, "sabado_ref": referencia,
               "sabado_alvo": referencia + h * SEMANA, "ponto": q[4], "quantis": q}
              for h in horizontes for q in [casos[h - 1].tolist()]]
    return linhas, [] if motivo is None else [{"geocodigo": geo, "motivo": motivo}]
