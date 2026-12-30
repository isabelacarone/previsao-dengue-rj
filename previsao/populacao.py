"""População por município, com a data em que cada número foi publicado.

Cada semana usa o último número já publicado até o domingo em que começa, sem interpolar.
- Não há estimativa para 2010, 2022 e 2023. Nesses anos vale a publicação anterior, até sair a seguinte.
- A relação municipal publicada em 31/08/2023, baseada no Censo 2022 com ajustes, não entra.
- A API do IBGE devolve o valor atual, que pode ter sido retificado depois da data de publicação.
"""
import csv
import hashlib
import json
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTE = "ibge-populacao"


def ler_publicacoes(raiz=RAIZ):
    """{ano de referência: data de publicação}."""
    with open(raiz / "populacao_publicacoes.csv", encoding="utf-8", newline="") as f:
        return {int(l["ano_referencia"]): date.fromisoformat(l["publicado_em"]) for l in csv.DictReader(f)}


def _manifesto(raiz, dados):
    """Manifesto da coleta completa mais recente."""
    dados = Path(dados) if dados else raiz / "dados"
    completas = sorted((dados / "brutos" / FONTE).glob("*/manifesto.json"))
    if not completas:
        raise FileNotFoundError("nenhuma população completa; rode python baixar.py populacao")
    return completas[-1]


def fonte(raiz=RAIZ, dados=None) -> dict:
    """{fonte/pasta: sha256 do manifesto} da coleta que carregar usa, no formato de Arquivo.fontes."""
    manifesto = _manifesto(raiz, dados)
    return {f"{FONTE}/{manifesto.parent.name}": hashlib.sha256(manifesto.read_bytes()).hexdigest()}


def carregar(raiz=RAIZ, dados=None):
    """Linhas com geocodigo, pop, pop_ano_ref e pop_publicada_em, da coleta completa mais recente.

    dados é a pasta dados/ de onde ler a coleta; sem ela, a da raiz. As publicações e os municípios são
    sempre os da raiz.
    """
    manifesto = _manifesto(raiz, dados)
    publicacoes, linhas = ler_publicacoes(raiz), []
    with open(raiz / "municipios_rj.csv", encoding="utf-8", newline="") as f:
        municipios = {int(l["geocodigo"]) for l in csv.DictReader(f)}
    for item in json.loads(manifesto.read_text(encoding="utf-8")):
        corpo = (manifesto.parent / item["arquivo"]).read_bytes()
        if hashlib.sha256(corpo).hexdigest() != item["sha256"]:
            raise ValueError(f"{item['arquivo']}: conteúdo diferente do manifesto")
        for serie in json.loads(corpo)[0]["resultados"][0]["series"]:
            for ano, valor in serie["serie"].items():
                linhas.append({"geocodigo": int(serie["localidade"]["id"]), "pop": int(valor),
                               "pop_ano_ref": int(ano), "pop_publicada_em": publicacoes[int(ano)]})
    pares = [(l["pop_ano_ref"], l["geocodigo"]) for l in linhas]
    if len(pares) != len(set(pares)) or set(pares) != {(a, g) for a in publicacoes for g in municipios}:
        raise ValueError("falta ou sobra município em algum ano de referência")
    return linhas


def vigente(linhas, geocodigo, dia):
    """Linha com o número mais recente já publicado em dia."""
    return max((l for l in linhas if l["geocodigo"] == geocodigo and l["pop_publicada_em"] <= dia),
               key=lambda l: l["pop_publicada_em"])
