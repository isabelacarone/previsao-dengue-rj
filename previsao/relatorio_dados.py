"""Relatório do histórico de dengue por município. Uso: python -m previsao.relatorio_dados

Lê a coleta mais recente de dados/brutos/infodengue-historico e grava em dados/derivados, fora do Git.
"""
import csv
import hashlib
import json
import subprocess
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from previsao.calendario import INICIO_HISTORICO, SEMANA, grade, semana_de, semanas_da_temporada
from previsao.regra import MINIMO_APROVADOS, TEMPORADAS_TESTE, TEMPORADAS_TREINO, avaliar_municipio, decidir

RAIZ = Path(__file__).resolve().parent.parent
TEMPORADAS = TEMPORADAS_TREINO + TEMPORADAS_TESTE


def pasta_mais_recente(raiz=RAIZ):
    """Última coleta completa. Pasta sem manifesto é download interrompido."""
    completas = sorted((raiz / "dados/brutos/infodengue-historico").glob("*/manifesto.json"))
    if not completas:
        raise FileNotFoundError("nenhum histórico completo; rode python baixar.py historico")
    return completas[-1].parent


def ler_serie(arquivo):
    """{domingo: (casos, casprov ou None)}. Falha se a semana não bater com o calendário."""
    serie = {}
    with open(arquivo, encoding="utf-8", newline="") as f:
        for linha in csv.DictReader(f):
            dia = date.fromisoformat(linha["data_iniSE"])
            ano, se = semana_de(dia)
            if dia.weekday() != 6 or int(linha["SE"]) != ano * 100 + se:
                raise ValueError(f"{arquivo.name}: SE {linha['SE']} não corresponde a {dia}")
            if dia in serie:
                raise ValueError(f"{arquivo.name}: {dia} repetida")
            prov = linha["casprov"]
            serie[dia] = (int(float(linha["casos"])), int(float(prov)) if prov else None)
    return serie


def ler_historico(pasta):
    """{geocodigo: série}, conferindo o sha256 de cada arquivo contra o manifesto."""
    series = {}
    for item in json.loads((pasta / "manifesto.json").read_text(encoding="utf-8")):
        arquivo = pasta / item["arquivo"]
        if hashlib.sha256(arquivo.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"{arquivo.name}: conteúdo diferente do manifesto")
        series[int(arquivo.stem.rsplit("_", 1)[1])] = ler_serie(arquivo)
    return series


def ultima_semana_completa(dia_download):
    """Domingo da última semana cujo sábado já tinha passado no dia do download."""
    domingo = dia_download - timedelta(days=(dia_download.weekday() + 1) % 7)
    return domingo - SEMANA


def resumir(municipios, series, fim):
    """Uma linha por município, inclusive os que não têm série."""
    linhas = []
    for m in municipios:
        geo = int(m["geocodigo"])
        serie = {d: v for d, v in series.get(geo, {}).items() if INICIO_HISTORICO <= d <= fim}
        passa, motivo = avaliar_municipio(serie)
        anos = sorted({semana_de(d)[0] for d in serie})
        linha = {"geocodigo": geo, "municipio": m["nome"], "primeiro_ano": anos[0] if anos else "",
                 "anos": " ".join(map(str, anos)), "passa": "sim" if passa else "não", "motivo": motivo}
        for t in TEMPORADAS:
            semanas = semanas_da_temporada(t)
            presentes = [d for d in semanas if d in serie]
            linha |= {f"{t}_esperadas": len(semanas), f"{t}_presentes": len(presentes),
                      f"{t}_ausentes": len(semanas) - len(presentes),
                      f"{t}_zeradas": sum(serie[d][0] == 0 for d in presentes)}
        linhas.append(linha)
    return linhas


def por_ano(series, fim, n_municipios):
    """Semanas ausentes, casos e casprov somados por ano da SE."""
    semanas = grade(INICIO_HISTORICO, fim)
    esperadas = Counter(semana_de(d)[0] for d in semanas)
    presentes, zeradas, casos, casprov, sem_casprov = (Counter() for _ in range(5))
    for serie in series.values():
        for d in semanas:
            if d in serie:
                ano, (c, p) = semana_de(d)[0], serie[d]
                presentes[ano] += 1
                zeradas[ano] += c == 0
                casos[ano] += c
                casprov[ano] += p or 0
                sem_casprov[ano] += p is None
    return [{"ano": a, "ausentes": n * n_municipios - presentes[a], "zeradas": zeradas[a], "casos": casos[a],
             "casprov": casprov[a], "sem_casprov": sem_casprov[a]} for a, n in sorted(esperadas.items())]


def tabela(cabecalho, linhas):
    return "\n".join(["| " + " | ".join(map(str, l)) + " |" for l in [cabecalho, ["---"] * len(cabecalho), *linhas]])


def escrever(saida, nome, linhas, anos, fim, commit_regra):
    aprovados = sum(l["passa"] == "sim" for l in linhas)
    texto = f"""# Histórico de dengue nos 92 municípios

**Resultado da regra: {decidir(aprovados)}.** {aprovados} de {len(linhas)} municípios passaram; o mínimo é {MINIMO_APROVADOS}.

- Coleta: `{nome}`
- Última semana considerada: a que começa em {fim}
- Regra: commit `{commit_regra}`

Um zero pode ser semana sem casos ou falta de notificação. A fonte não diferencia.

## Por ano

`casprov` são os casos sem os descartados. Onde a fonte não informa `casprov`, a semana conta em "sem casprov" e entra como zero na soma.

{tabela(list(anos[0]), [list(a.values()) for a in anos])}

## Por município

Cada temporada mostra semanas ausentes / zeradas.

{tabela(["Município", "Primeiro ano", *TEMPORADAS, "Passa", "Motivo"],
        [[l["municipio"], l["primeiro_ano"], *(f"{l[f'{t}_ausentes']} / {l[f'{t}_zeradas']}" for t in TEMPORADAS), l["passa"], l["motivo"]] for l in linhas])}
"""
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "relatorio.md").write_text(texto, encoding="utf-8")
    with open(saida / "municipios.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(linhas)


def gerar(raiz=RAIZ, commit_regra="desconhecido"):
    pasta = pasta_mais_recente(raiz)
    with open(raiz / "municipios_rj.csv", encoding="utf-8", newline="") as f:
        municipios = list(csv.DictReader(f))
    series = ler_historico(pasta)
    fim = ultima_semana_completa(date.fromisoformat(pasta.name[:10]))
    linhas = resumir(municipios, series, fim)
    saida = raiz / "dados/derivados/relatorio_historico" / pasta.name
    escrever(saida, pasta.name, linhas, por_ano(series, fim, len(municipios)), fim, commit_regra)
    return saida / "relatorio.md"


if __name__ == "__main__":
    commit = subprocess.run(["git", "log", "-1", "--format=%h", "--", "previsao/regra.py"], cwd=RAIZ,
                            capture_output=True, text=True, check=True).stdout.strip()
    print(gerar(commit_regra=commit).relative_to(RAIZ))
