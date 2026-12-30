"""Notas dos modelos nos mesmos casos das referências, quantis calibrados e tabelas. Último passo do lote.

As referências não são recalculadas nem reescritas: as notas delas são lidas de
dados/previsoes/retrospectiva/notas.csv.gz, e cada modelo é pontuado exatamente nos casos (município,
sábado-alvo, h) do mesmo cenário, semente e temporada. Caso sem previsão do modelo para a rodada.

É o único módulo dos modelos que lê o total do histórico, e só para pontuar.

Tudo vai para dados/derivados/modelos, fora do Git.
"""
import csv
import gzip
import json
from bisect import bisect_left
from dataclasses import replace
from datetime import date
from pathlib import Path

from previsao import metricas, protocolo, unidades
from previsao.arquivo import Arquivo
from previsao.referencias import NOMES, SEIS

RAIZ = Path(__file__).resolve().parent.parent
QUANTIS = [f"q{n}" for n in protocolo.NIVEIS]
COLUNAS_NOTAS = ["modelo", "config", "cenario", "semente", "geocodigo", "temporada", "sabado_alvo", "h",
                 "wis", "wis_log", "cobre50", "cobre90"]
COLUNAS_QUANTIS = ["modelo", "config", "cenario", "semente", "geocodigo", "temporada", "h", "sabado_ref",
                   "sabado_alvo", *QUANTIS, *(f"cal_{q}" for q in QUANTIS)]
COLUNAS_ERROS = ["unidade", "data", "primeira", "ultima", "h", "faixa", "erros"]
# posições das somas: casos, WIS em log, WIS em casos, coberturas depois e antes, largura de 90% depois e antes
N, WIS_LOG, WIS, COBRE50, COBRE90, ANTES50, ANTES90, LARGURA, ANTES_LARGURA = range(9)


def config(u) -> str:
    """A configuração da unidade, sem cenário, semente nem temporada."""
    return f"{u.tamanho_ou_k}-{'com' if u.clima else 'sem'}_clima-trat_{u.tratamento}"


def _ler_json(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def _somar(somas, chave, valores):
    soma = somas.setdefault(chave, [0] * len(valores))
    for i, v in enumerate(valores):
        soma[i] += v


def _largura(q):
    baixo, alto = metricas.LIMITES[0.90]
    return q[alto] - q[baixo]


def _conferir_passado(dados, proveniencia):
    """As notas das referências têm de ser do protocolo de agora."""
    feito = _ler_json(dados / "derivados/avaliacao/passado.json")["proveniencia"]
    if feito["sha256_protocolo"] != proveniencia["sha256_protocolo"]:
        raise RuntimeError("as notas das referências são de outro protocolo.toml; rodar previsao.avaliar passado")


def _ler_referencias(dados, temporadas, capital):
    """(casos, somas) das notas das referências, sem escrever nelas.

    casos: {(cenario, semente, temporada): {(geocodigo, sabado_alvo, h): None}}, na ordem do arquivo.
    somas: {((referencia, cenario, semente, temporada), h, é a capital, None): somas}.
    """
    casos, somas, sabados = {}, {}, {}
    with gzip.open(dados / "previsoes/retrospectiva/notas.csv.gz", "rt", encoding="utf-8", newline="") as f:
        for l in csv.DictReader(f):
            temporada = l["temporada"]
            if temporada not in temporadas:
                continue
            geo, h, semente = int(l["geocodigo"]), int(l["h"]), int(l["semente"])
            sabado = sabados.setdefault(l["sabado_alvo"], date.fromisoformat(l["sabado_alvo"]))
            casos.setdefault((l["cenario"], semente, temporada), {})[geo, sabado, h] = None
            chave = ((l["referencia"], l["cenario"], semente, temporada), h, geo == capital, None)
            _somar(somas, chave, (1, float(l["wis_log"]), float(l["wis"]), int(l["cobre50"]), int(l["cobre90"])))
    return casos, somas


def pontuar(dados, raiz, proveniencia) -> dict:
    """Calibra e pontua as unidades das temporadas de teste; grava notas, quantis e erros usados.

    Devolve as somas por (quem, h, é a capital, faixa do nível recente), em que quem é a Unidade ou
    (referencia, cenario, semente, temporada), mais o que as tabelas precisam saber da rodada.
    """
    dados = Path(dados)
    pasta = dados / "derivados/modelos"
    regras = protocolo.carregar_modelos(raiz)
    selecao = _ler_json(pasta / "selecao.json")
    sha = proveniencia["sha256_vigiados"]
    if selecao["sha256_vigiados"] != sha:
        raise RuntimeError("selecao.json é de outro código")
    real = regras["previsao_real"]["temporada"]
    escolhas = {s: e for s, e in selecao["temporadas"].items() if s != real}
    a = Arquivo(dados, raiz=raiz)
    capital, grupos = a.protocolo["metricas"]["capital"], regras["calibracao"]["grupos_nivel"]
    _conferir_passado(dados, proveniencia)
    casos, somas = _ler_referencias(dados, set(escolhas), capital)
    fontes, reservas = {}, {}

    saidas = [pasta / n for n in ("notas-modelos.csv.gz", "quantis-modelos.csv.gz", "erros-usados.csv")]
    # nada é trocado se alguma unidade ou algum caso faltar
    with unidades.substituir(saidas[0]) as tmp_notas, unidades.substituir(saidas[1]) as tmp_quantis, \
            unidades.substituir(saidas[2]) as tmp_erros, unidades._gz(tmp_notas) as fn, \
            unidades._gz(tmp_quantis) as fq, open(tmp_erros, "w", encoding="utf-8", newline="") as fe:
        notas, quantis, erros = (csv.writer(f, lineterminator="\n") for f in (fn, fq, fe))
        notas.writerow(COLUNAS_NOTAS)
        quantis.writerow(COLUNAS_QUANTIS)
        erros.writerow(COLUNAS_ERROS)
        for temporada, escolha in escolhas.items():
            lista = [u for u in unidades.unidades_de_teste(a.protocolo, regras, {temporada: escolha})
                     if u.temporada == temporada]
            for i, u in enumerate(lista, 1):
                anterior = replace(u, temporada=unidades.temporada_antes(temporada))
                for unidade in (anterior, u):
                    if not unidades.vale(unidade, dados, sha):
                        raise RuntimeError(f"falta a unidade {unidade.chave}, ou ela é de outro código")
                    feito = _ler_json(unidades.arquivos(unidade, dados)[1])
                    fontes |= feito["fontes"]
                    if unidade == u and u.modelo == "autoarima":
                        reservas[unidade] = feito["reservas"]
                brutas = unidades.ler_unidade(u, dados)
                calibradas, registros = unidades.calibrar_unidade(u, anterior, a, dados, regras)
                for r in registros:
                    erros.writerows([u.chave, r["data"], r["primeira"], r["ultima"], h, faixa, n]
                                    for (h, faixa), n in r["erros"].items())
                previsoes = {(b["geocodigo"], b["sabado_alvo"], b["h"]): (b, c)
                             for b, c in zip(brutas, calibradas, strict=True)}
                pedidos = casos.get((u.cenario, u.semente, temporada))
                if not pedidos:
                    raise RuntimeError(f"as notas das referências não têm casos para {u.cenario}, semente "
                                       f"{u.semente}, {temporada}")
                for geo, sabado, h in pedidos:
                    if (geo, sabado, h) not in previsoes:
                        raise RuntimeError(f"{u.chave}: sem previsão para o município {geo}, alvo {sabado}, h {h}")
                    bruta, calibrada = previsoes[geo, sabado, h]
                    q0, q = bruta["quantis"], calibrada["quantis"]
                    y = a.total(geo, sabado - SEIS)
                    nota = (metricas.wis_log(q, y), metricas.wis(q, y),
                            int(metricas.cobre(q, y, 0.50)), int(metricas.cobre(q, y, 0.90)))
                    comum = [u.modelo, config(u), u.cenario, u.semente, geo, temporada]
                    notas.writerow([*comum, sabado, h, round(nota[1], 6), round(nota[0], 6), nota[2], nota[3]])
                    quantis.writerow([*comum, h, bruta["sabado_ref"], sabado, *q0, *q])
                    _somar(somas, (u, h, geo == capital, bisect_left(grupos, bruta["nivel_recente"])),
                           (1, *nota, int(metricas.cobre(q0, y, 0.50)), int(metricas.cobre(q0, y, 0.90)),
                            _largura(q), _largura(q0)))
                print(f"pontuada {i} de {len(lista)} de {temporada}: {u.chave}", flush=True)
    return {"somas": somas, "selecao": selecao, "escolhas": escolhas, "regras": regras, "protocolo": a.protocolo,
            "nomes": NOMES, "reservas": reservas, "fontes": dict(sorted(fontes.items()))}
