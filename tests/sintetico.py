"""Pasta dados/ e raiz sintéticas para os testes dos modelos. Nada aqui é dado real.

Três municípios (Rio, Angra e Araruama, este quase sempre zero), histórico semanal desde 2017 com
sazonalidade, clima, população e uma raiz com as regras reduzidas. No envenenado, tudo o que é posterior a t
vira um número absurdo.
"""
import hashlib
import json
import math
import re
import shutil
from datetime import date

from test_referencias import MUNICIPIOS, SEIS, gravar

from previsao import clima, populacao, protocolo
from previsao.arquivo import sabado_ref
from previsao.calendario import SEMANA, grade, semana_de

RIO, ANGRA, ARARUAMA = 3304557, 3300100, 3300209
GEOS = (RIO, ANGRA, ARARUAMA)
SEMANAS = grade(date(2017, 1, 1), date(2026, 12, 20))
VENENO = 10**6
COLETA = "2026-12-28_150923"  # como a real: depois de quase todas as datas, e o corte é o de Arquivo.clima
ESCALA = {RIO: 400, ANGRA: 40, ARARUAMA: 0}


def casos(geo, i, domingo):
    onda = 1 + math.sin(2 * math.pi * domingo.timetuple().tm_yday / 365.25)
    if geo == ARARUAMA:
        return 1 if i % 40 == 0 else 0
    return int(ESCALA[geo] * onda**2) + 3 * (i % 7)


def serie(geo):
    return {d: casos(geo, i, d) for i, d in enumerate(SEMANAS)}


def _manifesto(pasta, nome, conteudo):
    pasta.mkdir(parents=True)
    (pasta / nome).write_bytes(conteudo)
    item = {"arquivo": nome, "sha256": hashlib.sha256(conteudo).hexdigest()}
    (pasta / "manifesto.json").write_text(json.dumps([item]), encoding="utf-8")


def _clima(dados, corte):
    """Clima dos três. corte é o último sábado que se podia conhecer; depois dele, veneno."""
    itens = []
    for i, d in enumerate(SEMANAS):
        ano, se = semana_de(d)
        for geo in GEOS:
            # cada campo com um período: três séries iguais fazem o ARIMA recusar a matriz
            valores = {campo: VENENO if corte and d + SEIS > corte else 20.0 + (i % (11 + 2 * j)) + GEOS.index(geo)
                       for j, campo in enumerate(clima.CAMPOS.values())}
            itens.append({"geocodigo": geo, "epiweek": ano * 100 + se, **valores})
    _manifesto(dados / "brutos/mosqlimate-clima-semanal-92" / COLETA, "a.json",
               json.dumps({"items": itens}).encode())


def _populacao(dados, raiz, depois_de):
    publicacoes = populacao.ler_publicacoes(raiz)
    series = [{"localidade": {"id": str(geo)},
               "serie": {str(a): str(VENENO * 1000 if depois_de and dia > depois_de else (geo % 997) * 100 + a)
                         for a, dia in publicacoes.items()}}
              for geo in GEOS]
    _manifesto(dados / "brutos/ibge-populacao/2026-12-28_000000", "populacao.json",
               json.dumps([{"resultados": [{"series": series}]}]).encode())


def _regras():
    texto = (protocolo.RAIZ / "modelos.toml").read_text(encoding="utf-8")
    texto = re.sub(r"(?m)^arvores = \d+", "arvores = 5", texto)
    return re.sub(r"(?m)^min_data_in_leaf = \d+", "min_data_in_leaf = 5", texto)


def montar(tmp_path, envenenado=False, t=None, com_copia=False, faltando=()):
    """(pasta dados, raiz). envenenado exige t. faltando são domingos sem linha no histórico do Rio."""
    dados, raiz = tmp_path / "dados", tmp_path / "raiz"
    raiz.mkdir(parents=True)
    for nome in ("protocolo.toml", "populacao_publicacoes.csv"):
        shutil.copy(protocolo.RAIZ / nome, raiz)
    (raiz / "modelos.toml").write_text(_regras(), encoding="utf-8")
    linhas = ["slug,geocodigo,nome", *(f"{MUNICIPIOS[g]},{g},{MUNICIPIOS[g]}" for g in GEOS)]
    (raiz / "municipios_rj.csv").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    corte = sabado_ref(t) if envenenado else None
    series = {geo: {d: VENENO if corte and d + SEIS > corte else v for d, v in serie(geo).items()} for geo in GEOS}
    for d in faltando:
        del series[RIO][d]
    gravar(dados / "brutos/infodengue-historico" / protocolo.carregar(raiz)["historico"], series)
    # Arquivo.clima(t) só entrega semana com sábado até t - MARGEM
    _clima(dados, t - clima.MARGEM if envenenado else None)
    _populacao(dados, raiz, t if envenenado else None)
    if com_copia:
        # a cópia do dia não tem o futuro; a de uma semana depois, só no envenenado, tem veneno
        copias = dados / "brutos/infodengue-semanal"
        gravar(copias / f"{t}_120000",
               {geo: {d: v for d, v in serie(geo).items() if d + SEIS <= sabado_ref(t)} for geo in GEOS})
        if envenenado:
            gravar(copias / f"{t + SEMANA}_120000", {geo: dict.fromkeys(SEMANAS, VENENO) for geo in GEOS})
    return dados, raiz


def projeto_reduzido(projeto, montagem):
    """Põe em projeto, um clone, os dados inventados e as regras reduzidas. É o modo rápido de refazer.py.

    As reduções são as de reduzir e da fixture ensaio, de test_experimento: um tamanho, sem Fourier, uma semente
    na disputa, duas no escolhido e no protocolo, uma temporada anterior e mínimo de calibração baixo. As três
    temporadas de teste ficam, porque a resposta por horizonte precisa delas.
    """
    dados, raiz = montar(montagem)
    caminho = raiz / "modelos.toml"
    texto = re.sub(r"(?ms)^\[lightgbm\.tamanhos\.grande\].*?(?=^\[arima\])", "", caminho.read_text(encoding="utf-8"))
    for chave, valor in (("fourier", "[0]"), ("disputa", "[0]"), ("comparacoes", "[0]"), ("escolhido", "[0, 1]"),
                         ("temporadas_anteriores", "1"), ("minimo", "5")):
        texto = re.sub(rf"(?m)^{chave} = .*$", f"{chave} = {valor}", texto)
    caminho.write_text(texto, encoding="utf-8")
    caminho = raiz / "protocolo.toml"
    caminho.write_text(re.sub(r"(?m)^sementes = .*$", "sementes = [0, 1]", caminho.read_text(encoding="utf-8")),
                       encoding="utf-8")
    for arquivo in raiz.iterdir():
        shutil.copy(arquivo, projeto)
    shutil.move(dados, projeto / "dados")
