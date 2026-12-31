"""Respostas finais: por horizonte, por município, por faixa e no teste real.

As regras foram fixadas no plano 04-01, antes de qualquer resultado dos modelos ser visto. Aqui não se calcula
previsão nenhuma: só se leem as notas das fases 2 e 3.
"""
import csv
import gzip
import json
import unicodedata
from bisect import bisect_right
from pathlib import Path
from statistics import fmean

from previsao import experimento, populacao, protocolo, unidades
from previsao.arquivo import Arquivo
from previsao.calendario import semanas_da_temporada
from previsao.referencias import NOMES
from previsao.relatorio_dados import tabela
from previsao.relatorio_modelos import ROTULOS_MODELO, config, numero, veredito

RAIZ = Path(__file__).resolve().parent.parent

# a régua das temporadas é a do veredito dos modelos: vale só o que é estritamente menor
VEREDITOS = {"ajuda": "ganhou", "inconclusivo": "inconclusivo", "não ajudou": "não ganhou"}
COBERTURA_90 = (0.85, 0.95)  # com os limites dentro
METRICAS = ("wis_log", "wis", "rel_log", "rel")  # a primeira decide; as outras saem ao lado
CAPITAIS = ("com", "sem")
COLUNAS_PRINCIPAL = ["temporada", "h", "modelo",
                     *(f"{m}_{c}{s}" for c in CAPITAIS for m in METRICAS for s in ("", "_ref", "_ref_nome")),
                     "cobre90_com", "cobre90_sem"]
QUEM = ("modelo", *NOMES)
COLUNAS_MUNICIPIOS = ["geocodigo", "municipio", "temporada", "h", "populacao", "zeradas", "faixa_populacao",
                      "faixa_zeros", "n", *(f"{m}_{q}" for q in QUEM for m in ("wis_log", "wis")), "cobre50", "cobre90"]
COLUNAS_FAIXAS = ["tipo", "faixa", "temporada", "municipios", "wis_log", "wis", "referencia", "wis_log_referencia",
                  "wis_referencia", "cobre90", "veredito"]
TOLERANCIA = 1e-5  # as notas e modelos.csv são gravados com 6 casas
SEM_MUNICIPIO = "nenhum município"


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


# --- municípios e faixas


def _ler_notas(dados, escolhidos, cenario, sementes):
    """(somas por (município, temporada, h, quem), somas por (temporada, h, quem, semente)).

    Cada soma é [notas, WIS em log, WIS em casos, coberturas de 50%, coberturas de 90%]. escolhidos é
    {temporada: (modelo, configuração)}. As tabelas têm milhões de linhas e são lidas uma a uma.
    """
    municipio, semente_ = {}, {}
    for nome, coluna in (("previsoes/retrospectiva/notas.csv.gz", "referencia"),
                         ("derivados/modelos/notas-modelos.csv.gz", "modelo")):
        with gzip.open(Path(dados) / nome, "rt", encoding="utf-8", newline="") as f:
            for l in csv.DictReader(f):
                temporada = l["temporada"]
                if temporada not in escolhidos or l["cenario"] != cenario or int(l["semente"]) not in sementes:
                    continue
                if coluna == "modelo" and (l["modelo"], l["config"]) != escolhidos[temporada]:
                    continue
                quem = "modelo" if coluna == "modelo" else l["referencia"]
                h = int(l["h"])
                valores = (1, float(l["wis_log"]), float(l["wis"]), int(l["cobre50"]), int(l["cobre90"]))
                for somas, chave in ((municipio, (int(l["geocodigo"]), temporada, h, quem)),
                                     (semente_, (temporada, h, quem, int(l["semente"])))):
                    soma = somas.setdefault(chave, [0] * 5)
                    for i, v in enumerate(valores):
                        soma[i] += v
    return municipio, semente_


def _conferir_somas(municipio, semente_, secao, escolhidos, horizontes, sementes, geos):
    """As notas somadas têm de dar o wis_log da seção 2, com os mesmos casos para o modelo e as referências."""
    for temporada, (modelo, _) in escolhidos.items():
        for h in horizontes:
            for geo in geos:
                if len({municipio.get((geo, temporada, h, q), [0])[0] for q in QUEM}) != 1:
                    raise ValueError(f"notas: {geo}, {temporada}, h {h} não tem os mesmos casos para o modelo e as "
                                     "referências")
            for quem in QUEM:
                nome = modelo if quem == "modelo" else quem
                linha = _exigir(secao, temporada, h, "com", nome)
                somas = [semente_[c] for s in sementes if (c := (temporada, h, quem, s)) in semente_]
                if (len(somas) != int(float(linha["sementes"]))
                        or abs(fmean(s[1] / s[0] for s in somas) - float(linha["wis_log"])) > TOLERANCIA):
                    raise ValueError(f"a soma dos municípios não reproduz modelos.csv: {nome}, {temporada}, h {h}")


def _media(somas, geos, temporadas, horizontes, quem):
    """Médias por nota do conjunto, ou None se ele não tem nota."""
    partes = [somas[c] for g in geos for t in temporadas for h in horizontes if (c := (g, t, h, quem)) in somas]
    if not partes:
        return None
    n, wis_log, wis, cobre50, cobre90 = map(sum, zip(*partes))
    return {"n": n, "wis_log": wis_log / n, "wis": wis / n, "cobre50": cobre50 / n, "cobre90": cobre90 / n}


def _melhor_referencia(somas, geos, temporadas, horizontes):
    """(nome, médias) da referência de menor WIS em log; no empate, a primeira na ordem de NOMES."""
    medias = [(r, m) for r in NOMES if (m := _media(somas, geos, temporadas, horizontes, r))]
    return min(medias, key=lambda par: par[1]["wis_log"]) if medias else (None, None)


def _rotulos(limites, escrever):
    """Um rótulo por faixa. Cada uma inclui o limite de baixo e exclui o de cima."""
    meio = (f"de {escrever(a)} a menos de {escrever(b)}" for a, b in zip(limites, limites[1:]))
    return [f"menos de {escrever(limites[0])}", *meio, f"{escrever(limites[-1])} ou mais"]


def _milhar(v):
    return f"{v:,}".replace(",", ".")


def _porcento(v):
    return f"{round(100 * v)}%"


def _perfil(dados, raiz, faixas):
    """{geocodigo: nome, população, fração de semanas zeradas e as duas faixas}."""
    a = Arquivo(dados, raiz=raiz)
    habitantes = populacao.carregar(raiz, dados)
    semanas = [d for t in faixas["zeros_temporadas"] for d in semanas_da_temporada(t)]
    populacoes, zeros = _rotulos(faixas["populacao"], _milhar), _rotulos(faixas["zeros"], _porcento)
    saida = {}
    with open(raiz / "municipios_rj.csv", encoding="utf-8", newline="") as f:
        for m in csv.DictReader(f):
            geo = int(m["geocodigo"])
            # semana ausente não é zero: fica fora da conta
            presentes = [v for d in semanas if (v := a.total(geo, d)) is not None]
            if not presentes:
                raise ValueError(f"{m['nome']}: nenhuma semana em {', '.join(faixas['zeros_temporadas'])}")
            zeradas = sum(v == 0 for v in presentes) / len(presentes)
            pop = populacao.vigente(habitantes, geo, faixas["data_populacao"])["pop"]
            saida[geo] = {"geocodigo": geo, "municipio": m["nome"], "populacao": pop, "zeradas": zeradas,
                          "faixa_populacao": populacoes[bisect_right(faixas["populacao"], pop)],
                          "faixa_zeros": zeros[bisect_right(faixas["zeros"], zeradas)]}
    return saida


def _linha_municipio(perfil, somas, temporada, h, temporadas, horizontes):
    geo = perfil["geocodigo"]
    linha = perfil | {"temporada": temporada, "h": h, "zeradas": round(perfil["zeradas"], 6)}
    for quem in QUEM:
        media = _media(somas, [geo], temporadas, horizontes, quem)
        for metrica in ("wis_log", "wis"):
            linha[f"{metrica}_{quem}"] = round(media[metrica], 6) if media else ""
        if quem == "modelo":
            linha |= {c: round(media[c], 6) if media else "" for c in ("cobre50", "cobre90")}
            linha["n"] = media["n"] if media else 0
    return linha


def _texto_municipios(perfis, somas, temporadas, horizontes):
    def sem_acento(p):
        return unicodedata.normalize("NFKD", p["municipio"]).encode("ascii", "ignore").decode().lower()

    corpo = []
    for p in sorted(perfis.values(), key=sem_acento):
        geo = [p["geocodigo"]]
        modelo = _media(somas, geo, temporadas, horizontes, "modelo")
        nome, melhor = _melhor_referencia(somas, geo, temporadas, horizontes)
        menores = com_nota = 0
        for t in temporadas:
            if nesta := _media(somas, geo, [t], horizontes, "modelo"):
                com_nota += 1
                menores += nesta["wis_log"] < _melhor_referencia(somas, geo, [t], horizontes)[1]["wis_log"]
        corpo.append([p["municipio"], _milhar(p["populacao"]), numero(100 * p["zeradas"], 1),
                      numero(modelo and modelo["wis_log"], 3), nome or "sem valor",
                      numero(melhor and melhor["wis_log"], 3), f"{menores} de {com_nota}",
                      numero(modelo and 100 * modelo["cobre90"], 1)])
    cabecalho = ["município", "população", "semanas zeradas (%)", "WIS em log do modelo", "melhor referência",
                 "WIS em log dela", "temporadas em que o modelo errou menos", "cobertura 90% (%)"]
    return ("# Erro por município\n\nOrdem alfabética. As três temporadas e os horizontes de 1 a 4 juntos. A melhor "
            "referência é a de menor erro no município, escolhida depois de ver o erro. Quanto menor o WIS, melhor. "
            f"Um município sozinho varia muito.\n\n{tabela(cabecalho, corpo)}\n")


def _grupos(perfis, faixas, capital):
    """(tipo, faixa, geocódigos). Toda faixa aparece, e a maior de população sai também sem a capital."""
    saida = []
    for tipo, escrever in (("populacao", _milhar), ("zeros", _porcento)):
        rotulos = _rotulos(faixas[tipo], escrever)
        for rotulo in rotulos:
            geos = [g for g, p in perfis.items() if p[f"faixa_{tipo}"] == rotulo]
            saida.append((tipo, rotulo, geos))
            if tipo == "populacao" and rotulo == rotulos[-1]:
                saida.append((tipo, f"{rotulo}, sem a capital", [g for g in geos if g != capital]))
    return saida


def _linhas_faixas(grupos, somas, temporadas, horizontes):
    linhas = []
    for tipo, faixa, geos in grupos:
        comum = {"tipo": tipo, "faixa": faixa, "municipios": len(geos)}
        por_temporada = []
        for t in temporadas:
            modelo = _media(somas, geos, [t], horizontes, "modelo")
            nome, melhor = _melhor_referencia(somas, geos, [t], horizontes)
            if geos and not (modelo and melhor):
                raise ValueError(f"notas: faixa {faixa} sem nota em {t}")
            por_temporada.append((t, modelo, nome, melhor))
        if not geos:
            linhas += [comum | {"temporada": t, "veredito": SEM_MUNICIPIO} for t in temporadas]
            continue
        resultado = VEREDITOS[veredito([(m["wis_log"], r["wis_log"]) for _, m, _, r in por_temporada])]
        linhas += [comum | {"temporada": t, "wis_log": round(m["wis_log"], 6), "wis": round(m["wis"], 6),
                            "referencia": nome, "wis_log_referencia": round(r["wis_log"], 6),
                            "wis_referencia": round(r["wis"], 6), "cobre90": round(m["cobre90"], 6),
                            "veredito": resultado} for t, m, nome, r in por_temporada]
    return linhas


def _onde_vai_mal(linhas):
    """Toda faixa sem "ganhou" ou com cobertura fora do intervalo em alguma temporada, por regra."""
    baixo, alto = COBERTURA_90
    faixas = {}
    for l in linhas:
        if l["veredito"] != SEM_MUNICIPIO:
            faixas.setdefault((l["tipo"], l["faixa"]), []).append(l)
    saida = []
    for (tipo, faixa), do_grupo in faixas.items():
        motivos = [] if do_grupo[0]["veredito"] == "ganhou" else [do_grupo[0]["veredito"]]
        if fora := [f"{l['temporada']} ({numero(100 * l['cobre90'], 1)}%)" for l in do_grupo
                    if not baixo <= l["cobre90"] <= alto]:
            motivos.append(f"cobertura de 90% fora de 85% a 95% em {', '.join(fora)}")
        if motivos:
            nome = "População" if tipo == "populacao" else "Semanas zeradas"
            saida.append(f"- {nome}, {faixa}: {'; '.join(motivos)}.")
    return "\n".join(saida) or "Nenhuma faixa entrou na lista."


def prova_das_faixas(dados, raiz=RAIZ) -> str:
    """De quando são as faixas e as regras dos modelos, ao lado da data do primeiro resultado."""
    commits = {n: protocolo._git(raiz, "log", "--format=%h %ad", "--", n).splitlines()
               for n in ("protocolo.toml", "modelos.toml")}
    primeiro = json.loads((Path(dados) / "derivados/modelos/primeiro-resultado.json").read_text(encoding="utf-8"))
    linhas = [f"- `{nome}`: {'; '.join(lista)}" for nome, lista in commits.items()]
    aviso = ""
    if len(commits["protocolo.toml"]) > 1:
        aviso = ("\n\n**Atenção:** `protocolo.toml` tem mais de um commit. As faixas podem ter mudado depois de uma "
                 "nota já vista.")
    return ("As faixas estão em `protocolo.toml`. Commit e data de cada arquivo de regras:\n\n" + "\n".join(linhas)
            + f"\n- primeiro resultado dos modelos: {primeiro['data']}\n\nPara conferir: "
            "`git log --format='%h %ad' -- protocolo.toml`. As datas são as do relógio desta máquina." + aviso)


def _texto_faixas(linhas, prova):
    partes = ["Horizontes de 1 a 4 juntos, cenário central. Cada faixa recebe a mesma régua da resposta principal, "
              "nas três temporadas. Faixa com poucos municípios varia muito."]
    for tipo, titulo in (("populacao", "Por população"), ("zeros", "Por semanas zeradas")):
        corpo = []
        for l in (l for l in linhas if l["tipo"] == tipo):
            if l["veredito"] == SEM_MUNICIPIO:
                corpo.append([l["faixa"], l["temporada"], 0, *["sem valor"] * 5, SEM_MUNICIPIO])
                continue
            corpo.append([l["faixa"], l["temporada"], l["municipios"], numero(l["wis_log"], 3), numero(l["wis"], 1),
                          l["referencia"], numero(l["wis_log_referencia"], 3), numero(100 * l["cobre90"], 1),
                          l["veredito"]])
        cabecalho = ["faixa", "temporada", "municípios", "WIS em log", "WIS em casos", "melhor referência",
                     "WIS em log dela", "cobertura 90% (%)", "resultado"]
        partes.append(f"### {titulo}\n\n{tabela(cabecalho, corpo)}")
    partes += [f"### Onde o modelo vai mal\n\n{_onde_vai_mal(linhas)}", f"### Quando as faixas foram fixadas\n\n{prova}"]
    return "\n\n".join(partes) + "\n"


def por_municipio(dados=RAIZ / "dados", raiz=RAIZ, conferir=None) -> dict:
    """{"municipios": linhas, "faixas": linhas, "texto_municipios", "texto_faixas"}. conferir é trocável no teste."""
    _conferir(dados, raiz, conferir)
    regras, modelos = protocolo.carregar(raiz), protocolo.carregar_modelos(raiz)
    temporadas, horizontes = regras["temporadas"]["teste"], regras["horizonte"]["horizontes"]
    cenario, sementes = regras["atraso"]["principal"], modelos["sementes"]["escolhido"]
    selecao = json.loads((Path(dados) / "derivados/modelos/selecao.json").read_text(encoding="utf-8"))
    escolhidos = {}
    for t in temporadas:
        e = selecao["temporadas"][t]["escolhido"]
        escolhidos[t] = e["modelo"], config(unidades.Unidade(**e, cenario=cenario, semente=0, temporada=t))

    perfis = _perfil(dados, raiz, regras["faixas"])
    somas, por_semente = _ler_notas(dados, escolhidos, cenario, sementes)
    _conferir_somas(somas, por_semente, _secao2(dados, cenario), escolhidos, horizontes, sementes, perfis)

    linhas = []
    for p in perfis.values():
        linhas += [_linha_municipio(p, somas, t, h, [t], [h]) for t in temporadas for h in horizontes]
        linhas.append(_linha_municipio(p, somas, "todos", "todos", temporadas, horizontes))
    faixas = _linhas_faixas(_grupos(perfis, regras["faixas"], regras["metricas"]["capital"]), somas, temporadas,
                            horizontes)
    return {"municipios": linhas, "faixas": faixas,
            "texto_municipios": _texto_municipios(perfis, somas, temporadas, horizontes),
            "texto_faixas": _texto_faixas(faixas, prova_das_faixas(dados, raiz))}
