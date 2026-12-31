"""Respostas finais: por horizonte, por município, por faixa e no teste real.

As regras foram fixadas no plano 04-01, antes de qualquer resultado dos modelos ser visto. Aqui não se calcula
previsão nenhuma: só se leem as notas das fases 2 e 3.
"""
import csv
from pathlib import Path

from previsao import experimento, protocolo, unidades
from previsao.referencias import NOMES
from previsao.relatorio_dados import tabela
from previsao.relatorio_modelos import ROTULOS_MODELO, numero, veredito

RAIZ = Path(__file__).resolve().parent.parent

# a régua das temporadas é a do veredito dos modelos: vale só o que é estritamente menor
VEREDITOS = {"ajuda": "ganhou", "inconclusivo": "inconclusivo", "não ajudou": "não ganhou"}
COBERTURA_90 = (0.85, 0.95)  # com os limites dentro
METRICAS = ("wis_log", "wis", "rel_log", "rel")  # a primeira decide; as outras saem ao lado
CAPITAIS = ("com", "sem")
COLUNAS_PRINCIPAL = ["temporada", "h", "modelo",
                     *(f"{m}_{c}{s}" for c in CAPITAIS for m in METRICAS for s in ("", "_ref", "_ref_nome")),
                     "cobre90_com", "cobre90_sem"]


def _conferir(dados, raiz, conferir):
    """As saídas do lote têm de estar inteiras e ser do código de agora."""
    if (conferir or (lambda: experimento.conferir(dados, raiz=raiz)))() != 0:
        raise RuntimeError("as saídas do lote não conferem; ver python -m previsao.experimento conferir")


def _valor(texto):
    return None if texto == "" else float(texto)


def _secao2(dados, principal_):
    """{(temporada, h, capital, quem): linha} da seção 2 de modelos.csv, no cenário principal."""
    linhas = {}
    with open(Path(dados) / "derivados/modelos/modelos.csv", encoding="utf-8", newline="") as f:
        for l in csv.DictReader(f):
            if l["secao"] != "2" or l["cenario"] != principal_:
                continue
            chave = (l["temporada"], int(l["h"]), l["capital"], l["quem"])
            if chave in linhas:
                raise ValueError(f"modelos.csv: linha repetida na seção 2: {chave}")
            linhas[chave] = l
    return linhas


def _exigir(linhas, temporada, h, capital, quem):
    if (temporada, h, capital, quem) not in linhas:
        raise ValueError(f"modelos.csv: falta {quem} em {temporada}, h {h}, {capital} a capital (seção 2)")
    return linhas[temporada, h, capital, quem]


def principal(dados=RAIZ / "dados", raiz=RAIZ, conferir=None) -> dict:
    """{"linhas": uma por temporada e horizonte, "respostas": uma por horizonte}. conferir é trocável no teste."""
    _conferir(dados, raiz, conferir)
    regras = protocolo.carregar(raiz)
    temporadas, horizontes = regras["temporadas"]["teste"], regras["horizonte"]["horizontes"]
    secao = _secao2(dados, regras["atraso"]["principal"])

    saida = []
    for temporada in temporadas:
        for h in horizontes:
            linha = {"temporada": temporada, "h": h}
            for capital in CAPITAIS:
                modelos = [m for m in unidades.MODELOS if (temporada, h, capital, m) in secao]
                if len(modelos) != 1:
                    raise ValueError(f"modelos.csv: {temporada}, h {h}, {capital} a capital tem {len(modelos)} "
                                     "modelos escolhidos na seção 2, e não 1")
                modelo = secao[temporada, h, capital, modelos[0]]
                referencias = {r: _exigir(secao, temporada, h, capital, r) for r in NOMES}
                linha["modelo"] = modelos[0]
                linha[f"cobre90_{capital}"] = float(modelo["cobre90"])
                for metrica in METRICAS:
                    # a melhor de cada recorte e métrica; no empate fica a primeira, na ordem de NOMES
                    validas = [(v, r) for r in NOMES if (v := _valor(referencias[r][metrica])) is not None]
                    valor, nome = min(validas, key=lambda par: par[0]) if validas else (None, None)
                    linha |= {f"{metrica}_{capital}": _valor(modelo[metrica]), f"{metrica}_{capital}_ref": valor,
                              f"{metrica}_{capital}_ref_nome": nome}
            saida.append(linha)

    respostas, (baixo, alto) = [], COBERTURA_90
    for h in horizontes:
        do_h = [l for l in saida if l["h"] == h]
        pares = [(l["wis_log_com"], l["wis_log_com_ref"]) for l in do_h]
        dentro, total = sum(baixo <= l["cobre90_com"] <= alto for l in do_h), len(do_h)
        respostas.append({
            "h": h, "veredito": VEREDITOS[veredito(pares)], "vitorias": sum(m < r for m, r in pares),
            "temporadas": total,
            "intervalo": "sim" if dentro == total else f"só em {dentro} de {total} temporadas" if dentro else "não"})
    return {"linhas": saida, "respostas": respostas}


def _frase(r):
    n, total = r["vitorias"], r["temporadas"]
    corpo = {"ganhou": f"o modelo ganhou. O erro foi menor que o da melhor referência nas {total} temporadas.",
             "inconclusivo": f"resultado inconclusivo. O erro do modelo foi menor que o da melhor referência em "
                             f"{n} de {total} temporadas.",
             "não ganhou": f"o modelo não ganhou da melhor referência em nenhuma das {total} temporadas."}
    return (f"- h = {r['h']}: {corpo[r['veredito']]} Intervalo de 90% com cobertura de 85% a 95%: "
            f"{r['intervalo']}.")


def texto_principal(resposta) -> str:
    """Uma frase por horizonte, a explicação de D-02 e a tabela com o modelo ao lado da melhor referência."""
    casas = {"wis_log": 3, "wis": 1, "rel_log": 2, "rel": 2}
    rotulos = {"wis_log": "WIS em log", "wis": "WIS em casos", "rel_log": "relativo em log",
               "rel": "relativo em casos"}
    partes = ["\n".join(_frase(r) for r in resposta["respostas"]),
              "A melhor referência é a de menor erro em cada temporada e horizonte. Ela só foi escolhida depois de "
              "ver o erro, então o modelo enfrenta o adversário mais difícil. A resposta usa o WIS em log, no "
              "cenário central, com a capital. Os cenários rápido e lento e os dados revisados não entram nela: "
              "estão em `modelos.md`.",
              "Em cada célula: o modelo / a melhor referência daquela coluna."]
    for capital in CAPITAIS:
        corpo = []
        for l in resposta["linhas"]:
            celulas = [f"{numero(l[f'{m}_{capital}'], casas[m])} / {numero(l[f'{m}_{capital}_ref'], casas[m])} "
                       f"({l[f'{m}_{capital}_ref_nome']})" for m in METRICAS]
            corpo.append([l["temporada"], l["h"], ROTULOS_MODELO[l["modelo"]], *celulas,
                          numero(100 * l[f"cobre90_{capital}"], 1)])
        cabecalho = ["temporada", "h", "modelo", *(rotulos[m] for m in METRICAS), "cobertura 90% (%)"]
        partes.append(f"### Municípios {capital} a capital\n\n{tabela(cabecalho, corpo)}")
    return "\n\n".join(partes) + "\n"
