"""Todas as saídas finais. Uso: python -m resultados [--dados DIR] [--copias DIR] [--previsoes-modelo DIR]
[--previsoes-referencias DIR]

Grava em dados/derivados/resultados as tabelas, os dois gráficos, o registro de origem (resultados.json) e
README-com-resultados.md, que é o README.md com o trecho entre as marcas trocado pelos resultados. Nada disso
vai para o Git. No terminal saem só os caminhos.

Códigos de saída: 0 gravado; 1 falta alguma coisa (saídas do lote, marcas do README, entradas); 5 há código, regra
ou README sem commit, ou a pasta de dados não se chama dados.
"""
import argparse
import contextlib
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

from previsao import experimento, protocolo, unidades
from previsao.relatorio_modelos import FATORES, _correcoes
from resultados import graficos, tabelas

GRAVADO, FALTA, SEM_COMMIT = 0, 1, 5
INICIO, FIM = "<!-- resultados:inicio -->", "<!-- resultados:fim -->"
# o que é lido em dados e entra no registro; as previsões do teste real entram à parte
LIDOS = (*(f"derivados/modelos/{n}" for n in ("modelos.csv", "modelos.json", "selecao.json",
                                              "primeiro-resultado.json", "notas-modelos.csv.gz",
                                              "quantis-modelos.csv.gz")),
         "previsoes/retrospectiva/notas.csv.gz", "derivados/avaliacao/tempo-real.csv")


def _cortar(readme):
    """(antes, depois) do trecho marcado, com as marcas, e o link da licença valendo a partir do destino."""
    if readme.count(INICIO) != 1 or readme.count(FIM) != 1 or readme.index(INICIO) > readme.index(FIM):
        raise ValueError(f"README.md precisa de uma marca {INICIO} e, depois dela, uma {FIM}")
    partes = readme.split(INICIO)[0] + INICIO, FIM + readme.split(FIM)[1]
    # o destino fica três pastas abaixo da raiz
    return tuple(p.replace("](LICENSE)", "](../../../LICENSE)") for p in partes)


def texto_vereditos(vereditos) -> str:
    """Clima e atraso, com o veredito copiado de modelos.json."""
    frases = []
    for fator, (*_, nome) in FATORES.items():
        for v in (v for v in vereditos if v["fator"] == fator):
            quedas = sum(e["com"] < e["sem"] for e in v["temporadas"].values())
            frases.append(f"- {nome}, no {v['modelo']}: **{v['veredito']}** (o erro caiu em {quedas} de "
                          f"{len(v['temporadas'])} temporadas).")
    return ("### O clima e o tratamento do atraso ajudam?\n\n" + "\n".join(frases) + "\n\nCenário central, com os "
            "horizontes de 1 a 4 juntos e a capital. Nesse cenário o tratamento acerta a curva usada na simulação, "
            "então o ganho medido para ele é otimista.")


def texto_correcoes(correcoes) -> str:
    """O que foi corrigido depois do primeiro resultado. Sem correção, diz que o resultado é o primeiro."""
    if not correcoes:
        return "Este é o primeiro resultado dos modelos, sem correção depois dele."
    return ("**Este não é o primeiro resultado.** Depois dele houve correção de defeito, e os modelos rodaram de "
            "novo:\n\n" + "\n".join(f"- {c['data']}, `{c['commit'][:12]}`: {c['defeito']}." for c in correcoes))


def _trecho(principal, municipios, real, vereditos, correcoes):
    def abaixo(texto):
        """Os títulos do texto descem um nível, para ficar dentro da seção daqui."""
        return texto.strip().replace("### ", "#### ")

    temporadas = list(dict.fromkeys(l["temporada"] for l in principal["linhas"]))
    return "\n\n".join([
        "**Não publicar.** Esta versão tem resultados, e a licença dos dados ainda não foi confirmada.",
        texto_correcoes(correcoes),
        "### O modelo ganha da melhor referência em cada horizonte?",
        f"Respostas sobre o passado (temporadas {', '.join(temporadas[:-1])} e {temporadas[-1]}), com o atraso das notificações simulado.",
        abaixo(tabelas.texto_principal(principal)),
        "![Erro do modelo e das referências por horizonte](erro-por-horizonte.svg)",
        "### O erro por população e por semanas zeradas",
        abaixo(municipios["texto_faixas"]),
        "Detalhe: [os municípios, um a um](municipios.md) e [todas as tabelas dos modelos](../modelos/modelos.md).",
        "### Um exemplo na capital",
        "![Previsão com intervalo na capital](exemplo-capital.svg)",
        texto_vereditos(vereditos),
        real["texto"].strip(),
    ])


def _escrever_texto(destino, texto):
    with unidades.substituir(destino) as tmp:
        tmp.write_text(texto, encoding="utf-8", newline="\n")


def _escrever_csv(destino, colunas, linhas):
    with unidades.substituir(destino) as tmp, open(tmp, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=colunas, lineterminator="\n", restval="")
        escritor.writeheader()
        escritor.writerows(linhas)


def _sha256(caminho):
    with open(caminho, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def gravar(dados=tabelas.RAIZ / "dados", raiz=tabelas.RAIZ, copias=None, previsoes_modelo=None,
           previsoes_referencias=None, conferir=None, hoje=None) -> int:
    """Grava as saídas finais e devolve o código de saída. conferir e hoje são trocáveis no teste."""
    dados = Path(dados).resolve()
    # o .gitignore cobre qualquer pasta dados/: com outro nome, um número poderia entrar no Git
    if dados.name != "dados":
        print(f"a pasta de dados tem de se chamar dados, e não {dados.name}: nada gravado")
        return SEM_COMMIT
    try:
        protocolo._exigir_limpo(raiz, ("resultados", "README.md"))
        proveniencia = protocolo.proveniencia_modelos(raiz)
    except RuntimeError as e:
        print(e)
        return SEM_COMMIT
    try:
        antes, depois = _cortar((raiz / "README.md").read_text(encoding="utf-8"))
        # uma conferência só, antes de tudo; o que ela imprime só interessa quando falha
        with contextlib.redirect_stdout(io.StringIO()) as dito:
            codigo = (conferir or (lambda: experimento.conferir(dados, raiz=raiz)))()
        if codigo:
            print(f"{dito.getvalue()}as saídas do lote não conferem: nada gravado")
            return codigo

        def conferido():
            return 0

        principal = tabelas.principal(dados, raiz, conferido)
        municipios = tabelas.por_municipio(dados, raiz, conferido)
        regras = protocolo.carregar(raiz)
        erro = graficos.erro_por_horizonte(tabelas._secao2(dados, regras["atraso"]["principal"]),
                                           regras["temporadas"]["teste"], regras["horizonte"]["horizontes"])
        exemplo = graficos.exemplo_capital(dados, raiz)
        correcoes = _correcoes(raiz)
        modelos = json.loads((dados / "derivados/modelos/modelos.json").read_text(encoding="utf-8"))
        # por último: é o único que grava um arquivo por conta própria
        real = tabelas.teste_real(dados, raiz, copias, previsoes_modelo, hoje, previsoes_referencias)
    except (RuntimeError, ValueError) as e:
        print(e)
        return FALTA

    pasta = dados / "derivados/resultados"
    _escrever_csv(pasta / "principal.csv", tabelas.COLUNAS_PRINCIPAL, principal["linhas"])
    _escrever_csv(pasta / "faixas.csv", tabelas.COLUNAS_FAIXAS, municipios["faixas"])
    _escrever_csv(pasta / "municipios.csv", tabelas.COLUNAS_MUNICIPIOS, municipios["municipios"])
    _escrever_texto(pasta / "municipios.md", municipios["texto_municipios"])
    _escrever_texto(pasta / "erro-por-horizonte.svg", erro)
    _escrever_texto(pasta / "exemplo-capital.svg", exemplo)
    _escrever_texto(pasta / "README-com-resultados.md",
                    f"{antes}\n\n{_trecho(principal, municipios, real, modelos['vereditos'], correcoes)}\n\n{depois}")

    previstos = {"previsoes-modelo": Path(previsoes_modelo or dados / "previsoes/tempo-real-modelo"),
                 "previsoes-referencias": Path(previsoes_referencias or dados / "previsoes/tempo-real")}
    lidos = {n: _sha256(dados / n) for n in LIDOS if (dados / n).is_file()}
    lidos |= {f"{rotulo}/{c.name}": _sha256(c) for rotulo, onde in previstos.items()
              for c in sorted(onde.glob("*.csv"))}
    lidos["README.md"] = _sha256(raiz / "README.md")
    unidades.gravar_json(pasta / "resultados.json", {"proveniencia": proveniencia, "fontes": modelos["fontes"],
                                                     "sha256_lidos": lidos})

    for nome in ("principal.csv", "faixas.csv", "municipios.csv", "municipios.md", "tempo-real-modelo.csv",
                 "erro-por-horizonte.svg", "exemplo-capital.svg", "README-com-resultados.md", "resultados.json"):
        print(pasta / nome)
    return GRAVADO


def principal(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m resultados", description="Tabelas, gráficos e README com números.")
    p.add_argument("--dados", default=tabelas.RAIZ / "dados", help="pasta dados")
    p.add_argument("--copias", help="pasta com as cópias semanais")
    p.add_argument("--previsoes-modelo", help="pasta com as previsões do modelo gravadas")
    p.add_argument("--previsoes-referencias", help="pasta com as previsões das referências gravadas")
    a = p.parse_args(argv)
    return gravar(a.dados, copias=a.copias, previsoes_modelo=a.previsoes_modelo,
                  previsoes_referencias=a.previsoes_referencias)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(principal())
