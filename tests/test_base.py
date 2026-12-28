import csv
import hashlib
import json
import shutil
from datetime import date

import duckdb
import pytest

from previsao import base, clima, relatorio_dados
from previsao.calendario import INICIO_HISTORICO, grade, semana_de

SEMANAS = grade(INICIO_HISTORICO, date(2026, 12, 20))
NOME = "2026-12-28_100000"
COLUNAS = ["geocodigo", "data_iniSE", "se", "temporada", "casos", "ausente", "passa_d01", "temp_min", "temp_med",
           "temp_max", "precip_tot", "umid_min", "umid_med", "umid_max", "clima_ausente", "pop", "pop_ano_ref",
           "pop_publicada_em", "versao_casos"]
RIO, ANGRA = 3304557, 3300100
FALTA_CASO, FALTA_CLIMA = date(2020, 5, 3), date(2021, 6, 6)


def gravar(raiz, fonte, arquivos):
    pasta = raiz / "dados/brutos" / fonte / NOME
    pasta.mkdir(parents=True)
    itens = []
    for nome, corpo in arquivos.items():
        (pasta / nome).write_bytes(corpo)
        itens.append({"arquivo": nome, "sha256": hashlib.sha256(corpo).hexdigest()})
    (pasta / "manifesto.json").write_text(json.dumps(itens), encoding="utf-8")


@pytest.fixture(scope="module")
def raiz(tmp_path_factory):
    raiz = tmp_path_factory.mktemp("projeto")
    for nome in ("municipios_rj.csv", "populacao_publicacoes.csv"):
        shutil.copy(base.RAIZ / nome, raiz)
    with open(raiz / "municipios_rj.csv", encoding="utf-8") as f:
        municipios = list(csv.DictReader(f))
    numero = {d: a * 100 + s for d in SEMANAS for a, s in [semana_de(d)]}
    casos, itens = {}, []
    for m in municipios:
        geo = int(m["geocodigo"])
        linhas = [f"{d},{numero[d]},{0 if geo == ANGRA else 7},3" for d in SEMANAS if (geo, d) != (RIO, FALTA_CASO)]
        casos[f"dengue_{m['slug']}_{geo}.csv"] = ("data_iniSE,SE,casos,casprov\n" + "\n".join(linhas) + "\n").encode()
        itens += [{"geocodigo": geo, "epiweek": numero[d], **dict.fromkeys(clima.CAMPOS.values(), 1.5)}
                  for d in SEMANAS if (geo, d) != (RIO, FALTA_CLIMA)]
    gravar(raiz, "infodengue-historico", casos)
    gravar(raiz, "mosqlimate-clima-semanal-92", {"clima.json": json.dumps({"items": itens}).encode()})
    anos = [*range(2009, 2023), 2024, 2025, 2026]
    series = [{"localidade": {"id": m["geocodigo"]}, "serie": {str(a): str(a) for a in anos}} for m in municipios]
    gravar(raiz, "ibge-populacao", {"pop.json": json.dumps([{"resultados": [{"series": series}]}]).encode()})
    relatorio_dados.gerar(raiz)
    base.montar(raiz)
    return raiz


def consultar(raiz, sql):
    return duckdb.sql(sql.replace("BASE", f"'{(raiz / 'dados/derivados/base/base.parquet').as_posix()}'")).fetchall()


def test_formato(raiz):
    assert [l[0] for l in consultar(raiz, "DESCRIBE SELECT * FROM BASE")] == COLUNAS
    [(n, pares, geos)] = consultar(raiz, "SELECT count(*), count(DISTINCT (geocodigo, data_iniSE)), count(DISTINCT geocodigo) FROM BASE")
    assert n == pares == 92 * len(SEMANAS) and geos == 92
    assert consultar(raiz, "SELECT DISTINCT se, data_iniSE FROM BASE WHERE se % 100 = 53 ORDER BY 1") == [
        (201453, date(2014, 12, 28)), (202053, date(2020, 12, 27)), (202553, date(2025, 12, 28))]


def test_ausente_nao_vira_zero(raiz):
    assert consultar(raiz, "SELECT geocodigo, data_iniSE, casos FROM BASE WHERE ausente") == [(RIO, FALTA_CASO, None)]
    assert consultar(raiz, f"SELECT DISTINCT casos, ausente FROM BASE WHERE geocodigo = {ANGRA}") == [(0, False)]


def test_clima_ausente(raiz):
    linhas = consultar(raiz, f"SELECT data_iniSE, temp_med, precip_tot FROM BASE WHERE clima_ausente AND geocodigo = {RIO} ORDER BY 1")
    # as duas últimas ainda estão dentro da margem de 14 dias
    assert linhas == [(d, None, None) for d in (FALTA_CLIMA, date(2026, 12, 13), date(2026, 12, 20))]


def test_populacao_ja_publicada(raiz):
    assert consultar(raiz, "SELECT count(*) FROM BASE WHERE pop_publicada_em > data_iniSE") == [(0,)]
    assert consultar(raiz, f"""SELECT pop_ano_ref FROM BASE WHERE geocodigo = {RIO}
        AND data_iniSE IN ('2010-01-03', '2023-06-25', '2023-07-02') ORDER BY data_iniSE""") == [(2009,), (2021,), (2022,)]


def test_sem_clima_completo_da_erro(raiz, tmp_path):
    shutil.copytree(raiz, tmp_path / "p", ignore=shutil.ignore_patterns("mosqlimate*", "base"))
    with pytest.raises(FileNotFoundError, match="clima"):
        base.montar(tmp_path / "p")
