"""Base única: uma linha por município e semana, com casos, clima e população. Uso: python -m previsao.base

Semana ausente fica nula e marcada; nunca vira zero. Um zero informado continua zero, mas pode ser falta de
notificação. A base é recriada a cada execução em dados/derivados/base, fora do Git.
"""
import csv
import json
import subprocess
import tempfile
from datetime import date
from pathlib import Path

import duckdb

from previsao import clima, populacao, relatorio_dados
from previsao.calendario import INICIO_HISTORICO, grade, semana_de, temporada

RAIZ = Path(__file__).resolve().parent.parent
TABELAS = {
    "semanas": "data_iniSE DATE, se INTEGER, temporada VARCHAR",
    "municipios": "geocodigo INTEGER, passa_d01 BOOLEAN",
    "casos": "geocodigo INTEGER, data_iniSE DATE, casos INTEGER",
    "clima": "geocodigo INTEGER, data_iniSE DATE, " + ", ".join(f"{c} DOUBLE" for c in clima.CAMPOS),
    "pop": "geocodigo INTEGER, pop INTEGER, pop_ano_ref INTEGER, pop_publicada_em DATE",
}
CONSULTA = f"""
SELECT g.geocodigo, g.data_iniSE, g.se, g.temporada,
       c.casos, c.casos IS NULL AS ausente, g.passa_d01,
       {", ".join("k." + c for c in clima.CAMPOS)}, k.geocodigo IS NULL AS clima_ausente,
       p.pop, p.pop_ano_ref, p.pop_publicada_em,
       CAST($versao AS DATE) AS versao_casos
FROM (SELECT * FROM municipios CROSS JOIN semanas) g
LEFT JOIN casos c ON c.geocodigo = g.geocodigo AND c.data_iniSE = g.data_iniSE
LEFT JOIN clima k ON k.geocodigo = g.geocodigo AND k.data_iniSE = g.data_iniSE
ASOF LEFT JOIN pop p ON p.geocodigo = g.geocodigo AND g.data_iniSE >= p.pop_publicada_em
ORDER BY g.geocodigo, g.data_iniSE
"""


def carregar_tabelas(con, linhas):
    """Passa por CSV temporário, que o DuckDB lê bem mais rápido do que linha a linha."""
    with tempfile.TemporaryDirectory() as tmp:
        for nome, colunas in TABELAS.items():
            arquivo = Path(tmp) / f"{nome}.csv"
            with open(arquivo, "w", encoding="utf-8", newline="") as f:
                csv.writer(f).writerows(linhas[nome])
            con.execute(f"CREATE TABLE {nome} ({colunas})")
            con.execute(f"COPY {nome} FROM '{arquivo.as_posix()}' (HEADER false, NULL '')")


def montar(raiz=RAIZ, commit="desconhecido"):
    historico = relatorio_dados.pasta_mais_recente(raiz)
    pasta_clima = clima.pasta_completa("mosqlimate-clima-semanal-92", raiz)
    pasta_pop = clima.pasta_completa("ibge-populacao", raiz)
    versao = date.fromisoformat(historico.name[:10])
    fim = relatorio_dados.ultima_semana_completa(versao)
    semanas = grade(INICIO_HISTORICO, fim)
    relatorio = raiz / "dados/derivados/relatorio_historico" / historico.name / "municipios.csv"
    with open(relatorio, encoding="utf-8", newline="") as f:
        municipios = [(int(l["geocodigo"]), l["passa"] == "sim") for l in csv.DictReader(f)]
    numero = {d: ano * 100 + se for d in semanas for ano, se in [semana_de(d)]}
    linhas = {
        "semanas": [(d, numero[d], temporada(d)) for d in semanas],
        "municipios": municipios,
        "casos": [(geo, d, c) for geo, serie in relatorio_dados.ler_historico(historico).items()
                  for d, (c, _) in serie.items()],
        "clima": [(geo, d, *v.values()) for (geo, d), v in clima.carregar(raiz).items()],
        "pop": [tuple(l.values()) for l in populacao.carregar(raiz)],
    }
    saida = raiz / "dados/derivados/base"
    saida.mkdir(parents=True, exist_ok=True)
    with duckdb.connect() as con:
        carregar_tabelas(con, linhas)
        con.execute(f"CREATE TABLE base AS {CONSULTA}", {"versao": str(versao)})
        n, pares, sem_pop = con.execute(
            "SELECT count(*), count(DISTINCT (geocodigo, data_iniSE)), count(*) FILTER (pop IS NULL) FROM base").fetchone()
        if not n == pares == len(municipios) * len(semanas) or sem_pop:
            raise ValueError(f"base inconsistente: {n} linhas, {pares} pares, {sem_pop} sem população")
        con.execute(f"COPY base TO '{(saida / 'base.parquet').as_posix()}' (FORMAT parquet)")
    (saida / "base.json").write_text(json.dumps({
        "casos": historico.name, "clima": pasta_clima.name, "populacao": pasta_pop.name,
        "primeira_semana": str(semanas[0]), "ultima_semana": str(fim), "linhas": n, "commit": commit}, indent=1),
        encoding="utf-8")
    return saida / "base.parquet"


if __name__ == "__main__":
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True, text=True,
                            check=True).stdout.strip()
    arquivo = montar(commit=commit)
    resumo = duckdb.execute(f"""SELECT count(*) linhas, count(DISTINCT geocodigo) municipios, min(data_iniSE) inicio,
        max(data_iniSE) fim, count(*) FILTER (ausente) sem_casos, count(*) FILTER (clima_ausente) sem_clima
        FROM '{arquivo.as_posix()}'""")
    for coluna, valor in zip((c[0] for c in resumo.description), resumo.fetchone()):
        print(f"{coluna}: {valor}")
