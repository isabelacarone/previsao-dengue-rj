"""O que se sabia numa origem, em atributos, com e sem tratamento do atraso e com e sem clima.

Tudo é lido por Arquivo.valor e Arquivo.clima: o total final do histórico não entra aqui. As regras são as de
modelos.toml, [atributos].

A origem r é uma data de previsão, e s = sabado_ref(r). A semana 0 é a que termina em s. Uma linha é um dict
com geocodigo, h, sabado_ref, sabado_alvo, x (os valores, na ordem de nomes), b e nivel_recente.
- b é o nível recente, log1p da média das semanas 0 a 3 já corrigidas; o modelo prevê o quanto o alvo sobe ou
  desce em relação a ele.
- nivel_recente é a mesma média SEM correção, em casos: agrupa a calibração, nos dois modelos.
Sem nenhuma das 4 semanas, os dois usam a última semana presente; sem nenhuma semana presente, valem 0.
"""
from datetime import timedelta
from math import cos, isnan, log, log1p, nan, pi, sin
from statistics import fmean

from previsao import atraso
from previsao import populacao as pop_ibge
from previsao.arquivo import sabado_ref
from previsao.calendario import SEMANA

TRATAMENTOS = ("nao", "central", "otimista")
SEIS = timedelta(days=6)  # do domingo ao sábado da semana
TERCA = timedelta(days=3)  # do sábado de referência à data da previsão
IDADE = 10 * SEMANA  # idade mínima do alvo no treino


def nomes(regras: dict, clima: bool) -> list[str]:
    """Lista fechada dos atributos, na ordem de x. Geocódigo e ano ficam de fora."""
    r = regras["atributos"]
    saida = [f"semana_{k}" for k in range(r["defasagens"])]
    saida += ["nivel", "incidencia", "log_pop", "ano_anterior", "ano_anterior_media", "seno", "cosseno", "h", "estado"]
    if clima:
        saida += [f"{campo}_{bloco}" for campo in r["clima_campos"] for bloco in ("recente", "anterior")]
    return saida


def corrigir(visto: int | None, idade: int, curva: list[float] | None) -> float:
    """Casos esperados, dado o que se vê numa semana com essa idade. Sem curva, o próprio visto."""
    if visto is None:
        return nan
    return visto if curva is None else visto / curva[min(idade, len(curva) - 1)]


def curva_suposta(protocolo: dict, cenario: str, tratamento: str) -> list[float] | None:
    """Curva que o tratamento supõe, ou None. "central" é sempre a central (D-04); "otimista", a certa (D-05)."""
    if tratamento not in TRATAMENTOS:
        raise ValueError(f"tratamento desconhecido: {tratamento}")
    if tratamento == "nao" or cenario == "revisado":
        return None
    return atraso.curva(protocolo, "central" if tratamento == "central" else cenario)


def alvo(a, geo, domingo_alvo, t_ajuste):
    """Alvo do treino: os casos da semana como se viam no dia do ajuste."""
    return a.valor(geo, domingo_alvo, t_ajuste)


def _media(valores):
    """Média dos presentes, ou NaN."""
    presentes = [v for v in valores if not isnan(v)]
    return fmean(presentes) if presentes else nan


def _ultima_presente(a, geo, domingo, r):
    """(domingo, casos) da semana presente em r mais recente até esse domingo, ou (None, None)."""
    inicio = a.inicio(geo)
    while domingo >= inicio:
        casos = a.valor(geo, domingo, r)
        if casos is not None:
            return domingo, casos
        domingo -= SEMANA
    return None, None


def linhas(a, r, municipios, populacao, regras, tratamento, clima) -> list[dict]:
    """Uma linha por município e horizonte, com o que se sabia em r.

    A variação do estado soma sempre a.municipios, mesmo que se peçam menos.
    """
    atr = regras["atributos"]
    s = sabado_ref(r)
    curva = curva_suposta(a.protocolo, a.cenario, tratamento)

    def semana(geo, domingo):
        return corrigir(a.valor(geo, domingo, r), (s - domingo - SEIS) // SEMANA, curva)

    def nivel(geo, k0):
        return _media(semana(geo, s - SEIS - k * SEMANA) for k in range(k0, k0 + atr["nivel_semanas"]))

    # variação do estado: soma das médias dos municípios nas 4 semanas recentes contra as 4 anteriores
    somas = [sum(v for geo in a.municipios if not isnan(v := nivel(geo, k0))) for k0 in (0, atr["nivel_semanas"])]
    estado = log1p(somas[0]) - log1p(somas[1])
    dados_de_clima = a.clima(r) if clima else {}

    saida = []
    for geo in municipios:
        recentes = [s - SEIS - k * SEMANA for k in range(atr["nivel_semanas"])]
        semanas = [semana(geo, s - SEIS - k * SEMANA) for k in range(atr["defasagens"])]
        vistos = [v for d in recentes if (v := a.valor(geo, d, r)) is not None]
        media = nivel(geo, 0)
        if vistos:
            nivel_recente = fmean(vistos)
        else:
            domingo, casos = _ultima_presente(a, geo, s - SEIS, r)
            nivel_recente = casos if domingo else 0
            media = corrigir(casos, (s - domingo - SEIS) // SEMANA, curva) if domingo else 0
        b = log1p(media)
        pessoas = pop_ibge.vigente(populacao, geo, r)["pop"]

        do_clima = []
        if clima:
            for campo in atr["clima_campos"]:
                for bloco in range(2):
                    k0 = atr["clima_folga_semanas"] + bloco * atr["clima_janela"]
                    valores = [dados_de_clima.get((geo, s - SEIS - k * SEMANA), {}).get(campo)
                               for k in range(k0, k0 + atr["clima_janela"])]
                    # semana de clima faltando deixa o atributo ausente
                    do_clima.append(nan if None in valores else fmean(valores))

        for h in a.protocolo["horizonte"]["horizontes"]:
            sabado_alvo = s + h * SEMANA
            domingo_alvo = sabado_alvo - SEIS
            ano_antes = semana(geo, domingo_alvo - 52 * SEMANA)
            vizinhas = _media(semana(geo, domingo_alvo - n * SEMANA) for n in range(50, 55))
            angulo = 2 * pi * sabado_alvo.timetuple().tm_yday / 365.25
            x = [log1p(v) - b for v in semanas]
            x += [b, log1p(media * 100_000 / pessoas), log(pessoas), log1p(ano_antes) - b, log1p(vizinhas) - b,
                  sin(angulo), cos(angulo), h, estado, *do_clima]
            saida.append({"geocodigo": geo, "h": h, "sabado_ref": s, "sabado_alvo": sabado_alvo, "x": x, "b": b,
                          "nivel_recente": nivel_recente})
    return saida


def treino(a, t_ajuste, municipios, populacao, regras, tratamento, clima, cache=None) -> list[dict]:
    """Linhas de treino do ajuste feito em t_ajuste, cada uma com z = log1p(alvo) - b.

    Só entra alvo com sábado até sabado_ref(t_ajuste) - 10 semanas. As origens começam na sexta semana do
    histórico e usam o que se sabia em cada uma. cache é um dict {origem: linhas} que o chamador guarda entre
    ajustes; ele só vale para o mesmo cenário, semente, tratamento, clima e municípios.
    """
    cache = {} if cache is None else cache
    corte = sabado_ref(t_ajuste) - IDADE
    primeira = regras["atributos"]["primeira_origem"]
    origem = min(a.inicio(geo) for geo in municipios) + (primeira - 1) * SEMANA + SEIS
    saida = []
    while origem + SEMANA <= corte:
        r = origem + TERCA
        if r not in cache:
            cache[r] = linhas(a, r, municipios, populacao, regras, tratamento, clima)
        for linha in cache[r]:
            if linha["sabado_alvo"] <= corte:
                casos = alvo(a, linha["geocodigo"], linha["sabado_alvo"] - SEIS, t_ajuste)
                if casos is not None:
                    saida.append(linha | {"z": log1p(casos) - linha["b"]})
        origem += SEMANA
    return saida
