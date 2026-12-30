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
import tomllib
from bisect import bisect_left
from dataclasses import replace
from datetime import date
from pathlib import Path
from statistics import fmean

from previsao import metricas, populacao, protocolo, unidades
from previsao.arquivo import FONTE_HISTORICO, Arquivo
from previsao.referencias import NOMES, SEIS
from previsao.relatorio_dados import tabela
from previsao.unidades import Unidade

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


def _juntar_fontes(fontes, novas):
    """Soma as fontes de uma unidade às do relatório. A mesma coleta não pode ter dois conteúdos, e o histórico
    e a população têm de ser um só em todas as unidades."""
    for chave, sha in novas.items():
        nome = chave.split("/")[0]
        outras = [c for c in fontes if c.split("/")[0] == nome and c != chave]
        if nome in (FONTE_HISTORICO, populacao.FONTE) and outras:
            raise RuntimeError(f"as unidades usam duas coletas de {unidades.ENTRADAS[nome]}: {outras[0]} e {chave}")
        if fontes.setdefault(chave, sha) != sha:
            raise RuntimeError(f"a fonte {chave} aparece com dois sha256 nas unidades: {fontes[chave][:8]} e {sha[:8]}")


def _conferir_passado(dados, proveniencia):
    """As notas das referências têm de ser do protocolo de agora."""
    feito = _ler_json(dados / "derivados/avaliacao/passado.json")["proveniencia"]
    if feito["sha256_protocolo"] != proveniencia["sha256_protocolo"]:
        raise RuntimeError("as notas das referências são de outro protocolo.toml; rodar previsao.avaliar passado")


def falta_para_relatar(dados, raiz, proveniencia) -> list[str]:
    """O que faria o relatório falhar no fim do lote. Das notas das referências só confere se existem."""
    dados, frases = Path(dados), []
    try:
        _conferir_passado(dados, proveniencia)
    except (OSError, ValueError, KeyError, TypeError):
        frases.append("falta derivados/avaliacao/passado.json legível; rodar previsao.avaliar passado")
    except RuntimeError as e:
        frases.append(str(e))
    if not (dados / "previsoes/retrospectiva/notas.csv.gz").is_file():
        frases.append("falta previsoes/retrospectiva/notas.csv.gz; rodar previsao.avaliar passado")
    try:
        for i, correcao in enumerate(_correcoes(raiz), 1):
            if faltam := [c for c in ("commit", "data", "defeito", "arquivos") if not correcao.get(c)]:
                frases.append(f"correcoes.toml, correção {i}: falta {', '.join(faltam)}")
    except (OSError, ValueError, TypeError, AttributeError):
        frases.append("correcoes.toml ilegível")
    return frases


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

    Devolve as somas por (quem, h, é a capital, faixa do nível recente, ou None no total), em que quem é a
    Unidade ou (referencia, cenario, semente, temporada), mais o que as tabelas precisam saber da rodada.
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
    fontes, reservas, vistos = {}, {}, {}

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
                    _juntar_fontes(fontes, feito["fontes"])
                    if unidade == u and u.modelo == "autoarima":
                        reservas[unidade] = feito["reservas"]
                brutas = unidades.ler_unidade(u, dados)
                calibradas, registros = unidades.calibrar_unidade(u, anterior, a, dados, regras, vistos)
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
                    valores = (1, *nota, int(metricas.cobre(q0, y, 0.50)), int(metricas.cobre(q0, y, 0.90)),
                               _largura(q), _largura(q0))
                    # uma soma no total e outra na faixa do nível recente
                    for faixa in (None, bisect_left(grupos, bruta["nivel_recente"])):
                        _somar(somas, (u, h, geo == capital, faixa), valores)
                print(f"pontuada {i} de {len(lista)} de {temporada}: {u.chave}", flush=True)
    return {"somas": somas, "selecao": selecao, "escolhas": escolhas, "regras": regras, "protocolo": a.protocolo,
            "reservas": reservas, "fontes": dict(sorted(fontes.items()))}


# --- tabelas

ROTULOS_MODELO = {"lightgbm": "LightGBM", "autoarima": "AutoARIMA"}
ROTULOS_CENARIO = {"rapida": "rápida", "revisado": "revisado (otimista)"}
# (coluna, métrica, fator, casas)
BLOCO_M = (("WIS em log", "wis_log", 1, 3), ("WIS em casos", "wis", 1, 1),
           ("WIS relativo em log", "rel_log", 1, 2), ("WIS relativo em casos", "rel", 1, 2),
           ("cobertura 50% (%)", "cobre50", 100, 1), ("cobertura 90% (%)", "cobre90", 100, 1))
COBERTURA = (("cobertura 50% antes", "cobre50_antes", 100, 1), ("cobertura 50% depois", "cobre50", 100, 1),
             ("cobertura 90% antes", "cobre90_antes", 100, 1), ("cobertura 90% depois", "cobre90", 100, 1),
             ("largura 90% antes", "largura90_antes", 1, 1), ("largura 90% depois", "largura90", 1, 1))
# métrica -> posição da soma, para as que são média por caso
MEDIAS = {"wis_log": WIS_LOG, "wis": WIS, "cobre50": COBRE50, "cobre90": COBRE90, "cobre50_antes": ANTES50,
          "cobre90_antes": ANTES90, "largura90": LARGURA, "largura90_antes": ANTES_LARGURA}
METRICAS = ("wis_log", "wis", "rel_log", "rel", "cobre50", "cobre90", "cobre50_antes", "cobre90_antes",
            "largura90_antes", "largura90")
COLUNAS_TABELA = ["secao", "quem", "config", "tratamento", "clima", "cenario", "temporada", "h", "capital",
                  "nivel_recente", "sementes", "n", *(f"{m}{s}" for m in METRICAS for s in ("", "_min", "_max"))]


def numero(v, casas):
    """Número com vírgula decimal, ou "sem valor"."""
    return "sem valor" if v is None else f"{v:.{casas}f}".replace(".", ",")


def _soma(somas, quem, hs, capital, faixa=None):
    """Somas de quem nos horizontes hs, com ou sem a capital, numa faixa de nível recente ou no total."""
    partes = [somas[chave] for h in hs for e_capital in ((False, True) if capital == "com" else (False,))
              if (chave := (quem, h, e_capital, faixa)) in somas]
    return [sum(v) for v in zip(*partes)] if partes else None


def _chave_ultima(quem):
    """A "última semana" do mesmo cenário, semente e temporada."""
    if isinstance(quem, tuple):
        return ("ultima_semana", *quem[1:])
    return ("ultima_semana", quem.cenario, quem.semente, quem.temporada)


def _resumo(somas, quens, h, capital, faixa=None):
    """Média das sementes, com o menor e o maior valor. O WIS relativo soma as sementes antes de dividir.

    quens tem um quem por semente. Devolve None se não há caso no recorte.
    """
    sementes = [(s, q) for q in quens if (s := _soma(somas, q, (h,), capital, faixa))]
    if not sementes:
        return None
    saida = {"sementes": len(sementes), "n": fmean(s[N] for s, _ in sementes)}

    def guardar(metrica, centro, valores):
        saida[metrica] = centro
        saida[f"{metrica}_min"] = min(valores, default=None)
        saida[f"{metrica}_max"] = max(valores, default=None)

    for metrica, k in MEDIAS.items():
        if k < len(sementes[0][0]):  # as referências não têm o antes nem a largura
            valores = [s[k] / s[N] for s, _ in sementes]
            guardar(metrica, fmean(valores), valores)
    if faixa is None:  # a "última semana" não tem faixa de nível recente
        ultimas = [_soma(somas, _chave_ultima(q), (h,), capital) for _, q in sementes]
        for metrica, k in (("rel_log", WIS_LOG), ("rel", WIS)):
            junto = metricas.relativo(sum(s[k] for s, _ in sementes), sum(u[k] for u in ultimas))
            cada = [v for (s, _), u in zip(sementes, ultimas) if (v := metricas.relativo(s[k], u[k])) is not None]
            guardar(metrica, junto, cada)
    return saida


def _celula(resumo, metrica, fator, casas, destaque):
    if resumo is None or metrica not in resumo:
        return "sem previsão"
    v, baixo, alto = (resumo[f"{metrica}{s}"] for s in ("", "_min", "_max"))
    texto = numero(None if v is None else v * fator, casas)
    if destaque:
        texto = f"**{texto}**"
    if resumo["sementes"] > 1 and baixo is not None:
        texto += f" ({numero(baixo * fator, casas)} a {numero(alto * fator, casas)})"
    return texto


class Tabelas:
    """Monta as tabelas do texto e, ao mesmo tempo, as linhas de modelos.csv."""

    def __init__(self, somas, horizontes, principal):
        self.somas, self.horizontes, self.principal, self.linhas = somas, horizontes, principal, []

    def secao(self, numero_, colunas, entradas, blocos, faixas=None):
        """Uma tabela com e uma sem a capital.

        entradas é {temporada: [(identificação, campos do CSV, [quem por semente])]}; identificação são as
        células das colunas, e a última coluna pode ser a faixa de nível recente, com faixas = seus rótulos.
        """
        partes = []
        for capital in ("com", "sem"):
            corpo = []
            for temporada, itens in entradas.items():
                for h in self.horizontes:
                    for celulas, campos, quens in itens:
                        for faixa, rotulo in enumerate(faixas) if faixas else [(None, None)]:
                            resumo = _resumo(self.somas, quens, h, capital, faixa)
                            destaque = campos["cenario"] == self.principal
                            corpo.append([temporada, h, *celulas, *([rotulo] if faixas else []),
                                          *(_celula(resumo, m, fator, casas, destaque)
                                            for _, m, fator, casas in blocos)])
                            if resumo:
                                extras = {c: "" if v is None else round(v, 6) for c, v in resumo.items()}
                                self.linhas.append(campos | extras | {
                                    "secao": numero_, "temporada": temporada, "h": h, "capital": capital,
                                    "nivel_recente": rotulo or ""})
            cabecalho = ["temporada", "h", *colunas, *(c for c, *_ in blocos)]
            partes.append(f"### Municípios {capital} a capital\n\n{tabela(cabecalho, corpo)}\n")
        return "\n".join(partes)


def _entrada(celulas, quem, quens, cenario, **campos):
    """Uma linha de tabela: o que aparece nela, o que vai para o CSV e quem entra na conta."""
    return (celulas, {"quem": quem, "cenario": cenario} | campos, quens)


def _unidades(c, cenario, sementes, temporada):
    return [Unidade(**c, cenario=cenario, semente=s, temporada=temporada) for s in sementes]


def _campos(u):
    return {"config": config(u), "tratamento": u.tratamento, "clima": "com" if u.clima else "sem"}


def _comparacao(r, temporada, quem_modelo, sementes_modelos):
    """Os modelos de quem_modelo e as referências, nos três cenários e no revisado."""
    cenarios, sementes = r["cenarios"], r["regras"]["sementes"]
    saida = []
    for rotulo, c, chave in quem_modelo:
        for cenario in [*cenarios, "revisado"]:
            quens = _unidades(c, cenario, sementes["revisado" if cenario == "revisado" else chave], temporada)
            saida.append(_entrada([rotulo, ROTULOS_CENARIO.get(cenario, cenario)], c["modelo"], quens, cenario,
                                  **_campos(quens[0])))
    for referencia in NOMES:
        for cenario in [*cenarios, "revisado"]:
            quais = sementes["revisado" if cenario == "revisado" else sementes_modelos]
            saida.append(_entrada([referencia, ROTULOS_CENARIO.get(cenario, cenario)], referencia,
                                  [(referencia, cenario, s, temporada) for s in quais], cenario))
    return saida


def veredito(pares) -> str:
    """pares é [(erro com o fator, erro sem ele)], um por temporada de teste. "Cair" é ser estritamente menor."""
    quedas = sum(com < sem for com, sem in pares)
    return "ajuda" if quedas == len(pares) else "inconclusivo" if quedas else "não ajudou"


FATORES = {"atraso": ("tratamento", "central", "nao", "Tratar o atraso"), "clima": ("clima", True, False, "O clima")}


def vereditos(somas, escolhas, regras, principal, horizontes) -> list[dict]:
    """D-07: um veredito por fator e por modelo, ou o que [veredito] disser.

    O erro de uma temporada é o WIS em log médio no cenário central, com os horizontes juntos, todos os
    municípios e a média das sementes. O outro fator fica no valor da melhor configuração da temporada. O
    limite otimista não entra.
    """
    por = regras["veredito"]["por"]
    if por == "modelo":
        quais = {ROTULOS_MODELO[m]: {s: e["melhor"][m] for s, e in escolhas.items()} for m in unidades.MODELOS}
    elif por == "escolhido":
        quais = {"modelo escolhido": {s: e["escolhido"] for s, e in escolhas.items()}}
    else:
        raise ValueError(f"[veredito] por = {por!r} não é conhecido")

    def erro(c, temporada):
        medias = []
        for u in _unidades(c, principal, regras["sementes"]["comparacoes"], temporada):
            soma = _soma(somas, u, horizontes, "com")
            medias.append(soma[WIS_LOG] / soma[N])
        return fmean(medias)

    saida = []
    for fator, (campo, com, sem, _) in FATORES.items():
        for rotulo, configs in quais.items():
            erros = {s: (erro(c | {campo: com}, s), erro(c | {campo: sem}, s)) for s, c in configs.items()}
            saida.append({"fator": fator, "modelo": rotulo, "veredito": veredito(list(erros.values())),
                          "temporadas": {s: {"com": a, "sem": b} for s, (a, b) in erros.items()}})
    return saida


def _texto_vereditos(todos, fator):
    nome = FATORES[fator][3]
    com, sem = (("com tratamento", "sem tratamento") if fator == "atraso" else ("com clima", "sem clima"))
    corpo, frases = [], []
    for v in (v for v in todos if v["fator"] == fator):
        quedas = sum(e["com"] < e["sem"] for e in v["temporadas"].values())
        corpo += [[v["modelo"], s, numero(e["com"], 4), numero(e["sem"], 4), "sim" if e["com"] < e["sem"] else "não"]
                  for s, e in v["temporadas"].items()]
        frases.append(f"- {nome}, no {v['modelo']}: **{v['veredito']}** (o erro caiu em {quedas} de "
                      f"{len(v['temporadas'])} temporadas).")
    cabecalho = ["modelo", "temporada", f"WIS em log {com}", f"WIS em log {sem}", "caiu"]
    return ("### Veredito\n\n" + "\n".join(frases) + "\n\nCenário central, h de 1 a 4 juntos, municípios com a "
            f"capital.\n\n{tabela(cabecalho, corpo)}\n")


def _descrever(c):
    base = (f"tamanho {c['tamanho_ou_k']}" if c["modelo"] == "lightgbm" else f"Fourier {c['tamanho_ou_k']}")
    return (f"{base}, {'com' if c['clima'] else 'sem'} clima, "
            f"{'sem' if c['tratamento'] == 'nao' else 'com'} tratamento")


def _escolha(r, raiz):
    corpo = []
    for temporada, e in r["selecao"]["temporadas"].items():
        melhor = e["melhor"]
        corpo.append([temporada, e["t_S"], ", ".join(e["temporadas_usadas"]), e["corte_da_verdade"],
                      *(_descrever(melhor[m]) for m in unidades.MODELOS),
                      ROTULOS_MODELO[e["escolhido"]["modelo"]]])
    cabecalho = ["temporada", "primeira previsão", "temporadas usadas", "verdade usada até",
                 "melhor LightGBM", "melhor AutoARIMA", "escolhido"]
    with open(raiz / "municipios_rj.csv", encoding="utf-8", newline="") as f:
        nomes = {int(m["geocodigo"]): m["nome"] for m in csv.DictReader(f)}

    juntas = {}
    for u, lista in r["reservas"].items():
        for item in lista:
            juntas.setdefault((u.temporada, nomes[item["geocodigo"]], item["motivo"]), []).append(item["datas"])
    reservas = [[*chave, len(datas), max(datas)] for chave, datas in sorted(juntas.items())]
    cabecalho_reserva = ["temporada", "município", "motivo", "rodadas", "datas na reserva (máximo)"]
    texto = (tabela(cabecalho_reserva, reservas) if reservas else "Nenhum município caiu na reserva.")
    return (f"{tabela(cabecalho, corpo)}\n\nA temporada da previsão real não tem nota aqui: ela ainda não "
            "aconteceu.\n\n### Municípios na reserva do AutoARIMA\n\nQuando o ajuste do AutoARIMA falha num "
            "município, ou o modelo que sai não serve, a previsão dele repete o valor da última semana "
            "presente (já corrigido do atraso, nas versões com tratamento), com o intervalo tirado das variações "
            f"recentes.\n\n{texto}\n")


def _correcoes(raiz):
    with open(raiz / "correcoes.toml", "rb") as f:
        return tomllib.load(f).get("correcao", [])


def _texto_correcoes(correcoes):
    if not correcoes:
        return "Correções de defeito depois do primeiro resultado: nenhuma.\n"
    corpo = [[c["data"], c["commit"][:12], c["defeito"], ", ".join(c["arquivos"])] for c in correcoes]
    return tabela(["data", "commit", "defeito", "arquivos"], corpo) + "\n"


def _avisos(temporadas, commits_modelos):
    mudou = ""
    if len(commits_modelos) > 1:
        mudou = (f"\n**Atenção:** `modelos.toml` tem mais de um commit ({len(commits_modelos)}). Alguma regra "
                 "pode ter mudado depois de uma nota já vista.\n")
    return f"""# Modelos comparados com as referências

Temporadas de teste: {", ".join(temporadas)}. O que cada data podia ver é simulado: uma parte dos casos das semanas recentes ainda não tinha chegado. Nenhuma destas previsões foi gravada na época.
{mudou}
## Antes de ler os números

- O primeiro resultado vale, mesmo que seja ruim para os modelos.
- No cenário central, que dá o número principal, o tratamento do atraso acerta a curva usada na simulação. O ganho medido ali é otimista.
- O "limite otimista" conhece a curva certa de cada cenário, coisa que na prática ninguém sabe. Ele não disputa a escolha nem entra no veredito.
- O clima antigo só existe na versão de hoje. Não há previsão do tempo.
- As temporadas usadas para escolher os modelos incluem 2020-21 e 2021-22, anos de pandemia.
- A lista de configurações que disputam foi montada sem olhar erro nenhum, mas quem a montou já sabia que 2024 teve um número recorde de casos.
- Os três testes não são independentes: uma temporada testada ajuda a escolher o modelo da seguinte.
- Os intervalos são ajustados pelos erros passados (calibração). Isso não garante a cobertura.
- A escolha e a calibração usam o valor de cada semana como se via 10 semanas depois, um pouco abaixo do total final. A nota usa o total.
- Tratar o atraso é corrigir a contagem incompleta das semanas recentes. A correção não cria caso onde nenhum foi visto.
- O LightGBM já aprende sozinho parte dessa correção.
- Uma subida mais rápida que todas as já vistas pode ficar fora do alcance do LightGBM, que é feito de árvores de decisão.

## Como ler

- h é o horizonte em semanas, e h = 1 é a semana em andamento.
- As notas dos modelos usam os intervalos já calibrados. A seção 5 mostra o antes e o depois.
- WIS: o erro da previsão com os intervalos. Quanto menor, melhor. A escala principal é log(casos + 1); a escala em casos pesa mais os municípios com muitos casos.
- WIS relativo: a soma do WIS dividida pela soma do WIS de `ultima_semana` (repetir a última semana vista), nos mesmos casos. Abaixo de 1 é melhor que repetir a última semana.
- Cobertura: em quantas previsões o valor observado caiu dentro do intervalo. O esperado fica perto de 50% e de 90%.
- Cada semente é um sorteio do atraso. O número é a média delas; entre parênteses, o menor e o maior.
- Em negrito, o cenário central. "revisado (otimista)" usa os dados como estão hoje, sem atraso nenhum, e não conta como cenário.
"""


def relatar(dados=RAIZ / "dados", raiz=RAIZ, proveniencia=None):
    """Pontua os modelos e grava as tabelas. proveniencia é a da rodada."""
    proveniencia = proveniencia or protocolo.proveniencia_modelos(raiz)
    dados = Path(dados)
    r = pontuar(dados, raiz, proveniencia)
    regras, escolhas = r["regras"], r["escolhas"]
    atraso = r["protocolo"]["atraso"]
    principal, horizontes = atraso["principal"], r["protocolo"]["horizonte"]["horizontes"]
    r["cenarios"] = sorted(atraso["cenarios"], key=lambda c: c != principal)
    sementes = regras["sementes"]
    t = Tabelas(r["somas"], horizontes, principal)
    comparacoes, seeds_escolhido = sementes["comparacoes"], sementes["escolhido"]

    principais, escolhidos, atrasos, climas, coberturas, por_nivel = ({} for _ in range(6))
    for s, e in escolhas.items():
        melhor = e["melhor"]
        principais[s] = _comparacao(r, s, [(ROTULOS_MODELO[m], melhor[m], "comparacoes") for m in unidades.MODELOS],
                                    "comparacoes")
        nome = f"{ROTULOS_MODELO[e['escolhido']['modelo']]} (escolhido)"
        escolhidos[s] = _comparacao(r, s, [(nome, e["escolhido"], "escolhido")], "escolhido")
        atrasos[s], climas[s], coberturas[s], por_nivel[s] = [], [], [], []
        for m in unidades.MODELOS:
            c, rotulo = melhor[m], ROTULOS_MODELO[m]
            for nome_t, valor in (("tratamento central", "central"), ("sem tratamento", "nao"),
                                  ("limite otimista", "otimista")):
                for cenario in r["cenarios"]:
                    quens = _unidades(c | {"tratamento": valor}, cenario, comparacoes, s)
                    atrasos[s].append(_entrada([rotulo, nome_t, ROTULOS_CENARIO.get(cenario, cenario)], m, quens,
                                               cenario, **_campos(quens[0]) | {"tratamento": valor}))
            for clima in (True, False):
                quens = _unidades(c | {"clima": clima}, principal, comparacoes, s)
                climas[s].append(_entrada([rotulo, "com" if clima else "sem", principal], m, quens, principal,
                                          **_campos(quens[0])))
            for cenario in [*r["cenarios"], "revisado"]:
                quens = _unidades(c, cenario, sementes["revisado"] if cenario == "revisado" else comparacoes, s)
                coberturas[s].append(_entrada([rotulo, ROTULOS_CENARIO.get(cenario, cenario)], m, quens, cenario,
                                              **_campos(quens[0])))
            quens = _unidades(c, principal, comparacoes, s)
            por_nivel[s].append(_entrada([rotulo], m, quens, principal, **_campos(quens[0])))

    limites = regras["calibracao"]["grupos_nivel"]
    faixas = ["sem casos", *(f"acima de {a} até {b}" for a, b in zip(limites, limites[1:])),
              f"acima de {limites[-1]}"]
    todos = vereditos(r["somas"], escolhas, regras, principal, horizontes)
    correcoes = _correcoes(raiz)

    def quantas(chave):
        return ", ".join(map(str, sementes[chave]))

    partes = [
        _avisos(list(escolhas), proveniencia["commits_modelos"]),
        f"## 1. Os dois modelos e as três referências\n\nCada modelo na melhor configuração dele para a "
        f"temporada. Sementes {quantas('comparacoes')}.\n",
        t.secao(1, ["modelo ou referência", "cenário"], principais, BLOCO_M),
        f"## 2. O modelo escolhido e as referências\n\nO escolhido de cada temporada, com as sementes "
        f"{quantas('escolhido')}.\n",
        t.secao(2, ["modelo ou referência", "cenário"], escolhidos, BLOCO_M),
        f"## 3. Tratar o atraso ou não\n\nSementes {quantas('comparacoes')}. No cenário central o \"limite "
        "otimista\" é igual ao tratamento central.\n",
        t.secao(3, ["modelo", "tratamento", "cenário"], atrasos, BLOCO_M),
        _texto_vereditos(todos, "atraso"),
        f"## 4. Com e sem clima\n\nCenário central, sementes {quantas('comparacoes')}.\n",
        t.secao(4, ["modelo", "clima", "cenário"], climas, BLOCO_M),
        _texto_vereditos(todos, "clima"),
        "## 5. Cobertura antes e depois da calibração\n\nA largura é a média, em casos, da distância entre os "
        "limites do intervalo de 90%. Um intervalo pode cobrir muito só por ser largo, e nos municípios quase "
        "sem casos a cobertura fica alta por causa dos zeros.\n",
        t.secao(5, ["modelo", "cenário"], coberturas, COBERTURA),
        "## 5.1. Cobertura por nível recente de casos\n\nCenário central. O nível recente é a quantidade de "
        "casos que se via no município nas semanas anteriores à previsão.\n",
        t.secao(5, ["modelo", "nível recente"], por_nivel, COBERTURA, faixas),
        "## 6. A escolha de cada temporada\n",
        _escolha(r, raiz),
        "## 7. Correções\n",
        _texto_correcoes(correcoes),
    ]

    pasta = dados / "derivados/modelos"
    with unidades.substituir(pasta / "modelos.csv") as tmp, open(tmp, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUNAS_TABELA, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(t.linhas)
    with unidades.substituir(pasta / "modelos.md") as tmp:
        tmp.write_text("\n".join(partes), encoding="utf-8", newline="\n")
    unidades.gravar_json(pasta / "modelos.json", {
        "proveniencia": proveniencia, "fontes": r["fontes"], "temporadas_de_teste": list(escolhas),
        "vereditos": todos, "correcoes": [c["commit"] for c in correcoes]})
    print(f"tabelas em {pasta}")
