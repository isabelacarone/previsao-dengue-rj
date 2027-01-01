"""Tabelas finais, com números montados à mão. Nada aqui é dado real."""
import csv
import gzip
import hashlib
import json
import re
import shutil
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from statistics import fmean

import pytest
from test_protocolo import commitar, git
from test_avaliar import serie
from test_referencias import MUNICIPIOS, copia, gravar

from previsao import avaliar, metricas, populacao, prever, protocolo, relatorio_modelos, unidades
from previsao.arquivo import sabado_ref
from previsao.calendario import SEMANA, semanas_da_temporada
from previsao.referencias import NOMES
from resultados import __main__ as comando, graficos, tabelas

T1, T2, T3 = TEMPORADAS = ["2023-24", "2024-25", "2025-26"]
HORIZONTES = [1, 2, 3, 4]
ULTIMA, ANTERIOR, MEDIA = NOMES


def escrever_csv(caminho, colunas, linhas):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=colunas, lineterminator="\n", restval="")
        escritor.writeheader()
        escritor.writerows(linhas)


@pytest.fixture
def raiz(tmp_path):
    pasta = tmp_path / "raiz"
    pasta.mkdir()
    shutil.copy(protocolo.RAIZ / "protocolo.toml", pasta)
    return pasta


# --- resposta por horizonte


def modelos_csv(dados, erro, cobre=lambda t, h: 0.9, escolhido=lambda t: "lightgbm", sem=()):
    """erro(temporada, h, quem, capital) é o valor das quatro métricas. sem são (temporada, h) que faltam."""
    linhas = []
    for t in TEMPORADAS:
        for h in HORIZONTES:
            if (t, h) in sem:
                continue
            for quem in (escolhido(t), *NOMES):
                for capital in ("com", "sem"):
                    v = erro(t, h, quem, capital)
                    linha = {"secao": "2", "quem": quem, "cenario": "central", "temporada": t, "h": h,
                             "capital": capital, "cobre90": cobre(t, h), **dict.fromkeys(tabelas.METRICAS, v)}
                    # o que não pode entrar na conta
                    absurdo = dict.fromkeys(tabelas.METRICAS, 0.0) | {"cobre90": 0.0}
                    linhas += [linha, linha | absurdo | {"cenario": "lenta"}, linha | absurdo | {"secao": "1"}]
    escrever_csv(dados / "derivados/modelos/modelos.csv", relatorio_modelos.COLUNAS_TABELA, linhas)
    return dados


def responder(dados, raiz):
    return tabelas.principal(dados, raiz, conferir=lambda: 0)


def test_ganhou_inconclusivo_e_nao_ganhou(tmp_path, raiz):
    vitorias = {1: TEMPORADAS, 2: [T1, T3], 3: [T2], 4: []}

    def erro(t, h, quem, capital):
        if quem in NOMES:
            return 1.0
        return 0.5 if t in vitorias[h] else 2.0

    r = responder(modelos_csv(tmp_path, erro), raiz)
    assert [x["veredito"] for x in r["respostas"]] == ["ganhou", "inconclusivo", "inconclusivo", "não ganhou"]
    assert [x["vitorias"] for x in r["respostas"]] == [3, 2, 1, 0]
    assert len(r["linhas"]) == 12 and set(r["linhas"][0]) == set(tabelas.COLUNAS_PRINCIPAL)
    texto = tabelas.texto_principal(r)
    for trecho in ("h = 1: o modelo ganhou.", "h = 2: resultado inconclusivo.", "em 1 de 3 temporadas",
                   "h = 4: o modelo não ganhou da melhor referência em nenhuma das 3 temporadas.",
                   "só foi escolhida depois de ver o erro", "adversário mais difícil", "`modelos.md`"):
        assert trecho in texto


def test_empate_nao_conta(tmp_path, raiz):
    def erro(t, h, quem, capital):
        if quem in NOMES:
            return 1.0
        return 1.0 if h == 4 or t == T1 else 0.5

    r = responder(modelos_csv(tmp_path, erro), raiz)
    assert [x["veredito"] for x in r["respostas"]] == ["inconclusivo"] * 3 + ["não ganhou"]


def test_cada_temporada_tem_a_sua_melhor_referencia(tmp_path, raiz):
    melhor = {T1: ULTIMA, T2: ANTERIOR, T3: MEDIA}
    piso = {T1: 1.0, T2: 2.0, T3: 3.0}

    def erro(t, h, quem, capital):
        if capital == "sem":  # sem a capital a melhor é sempre a média, e o modelo perde
            return 0.1 if quem == MEDIA else 9.0
        if quem in NOMES:
            return piso[t] if quem == melhor[t] else piso[t] + 5
        return piso[t] - 0.1  # acima da melhor de outra temporada

    r = responder(modelos_csv(tmp_path, erro), raiz)
    assert {x["veredito"] for x in r["respostas"]} == {"ganhou"}
    linhas = [l for l in r["linhas"] if l["h"] == 1]
    assert [l["wis_log_com_ref_nome"] for l in linhas] == [ULTIMA, ANTERIOR, MEDIA]
    assert [l["wis_log_com_ref"] for l in linhas] == [1.0, 2.0, 3.0]
    assert {l["wis_sem_ref_nome"] for l in linhas} == {MEDIA}
    texto = tabelas.texto_principal(r)
    assert "(média histórica)" in texto and not any(n in texto for n in NOMES)


def test_o_escolhido_muda_de_modelo_entre_temporadas(tmp_path, raiz):
    escolhido = {T1: "lightgbm", T2: "autoarima", T3: "autoarima"}
    dados = modelos_csv(tmp_path, lambda t, h, quem, c: 1.0 if quem in NOMES else 0.5, escolhido=escolhido.get)
    r = responder(dados, raiz)
    assert [l["modelo"] for l in r["linhas"] if l["h"] == 2] == list(escolhido.values())
    assert {x["veredito"] for x in r["respostas"]} == {"ganhou"}


def test_cobertura_nos_limites(tmp_path, raiz):
    cobre = {1: [0.85] * 3, 2: [0.95] * 3, 3: [0.8499] * 3, 4: [0.9501, 0.9, 0.9]}
    dados = modelos_csv(tmp_path, lambda *a: 1.0, cobre=lambda t, h: cobre[h][TEMPORADAS.index(t)])
    assert [x["intervalo"] for x in responder(dados, raiz)["respostas"]] == [
        "sim", "sim", "não", "só em 2 de 3 temporadas"]


@pytest.mark.parametrize("sem", [[(T2, h) for h in HORIZONTES], [(T3, 4)]], ids=["temporada", "horizonte"])
def test_falta_levanta_erro(tmp_path, raiz, sem):
    with pytest.raises(ValueError, match="modelos.csv"):
        responder(modelos_csv(tmp_path, lambda *a: 1.0, sem=sem), raiz)


def test_lote_que_nao_confere_nao_e_lido(tmp_path, raiz):
    with pytest.raises(RuntimeError, match="não conferem"):
        tabelas.principal(tmp_path, raiz, conferir=lambda: 1)


# --- municípios e faixas

RIO = 3304557
# geocodigo: (população, semanas zeradas, semanas presentes)
PERFIS = {RIO: (6_000_000, 0, 100), 3300100: (19_999, 2, 10), 3300159: (20_000, 19, 100), 3300209: (99_999, 50, 100),
          3300225: (100_000, 49, 100), 3300233: (500_000, 80, 100), 3300258: (499_999, 79, 100)}
ESCOLHIDOS = {T1: {"modelo": "lightgbm", "tamanho_ou_k": "pequeno", "clima": False, "tratamento": "central"},
              T2: {"modelo": "autoarima", "tamanho_ou_k": 0, "clima": True, "tratamento": "nao"},
              T3: {"modelo": "lightgbm", "tamanho_ou_k": "grande", "clima": True, "tratamento": "central"}}


def configuracao(t):
    return relatorio_modelos.config(unidades.Unidade(**ESCOLHIDOS[t], cenario="central", semente=0, temporada=t))


def manifesto(pasta, nome, conteudo):
    pasta.mkdir(parents=True)
    (pasta / nome).write_bytes(conteudo)
    item = {"arquivo": nome, "sha256": hashlib.sha256(conteudo).hexdigest()}
    (pasta / "manifesto.json").write_text(json.dumps([item]), encoding="utf-8")


def nota(geo, temporada, h, quem, semente):
    """WIS em log de um caso. O modelo ganha em todo lugar, menos em 3300100 e em parte no Rio."""
    if quem != "modelo":
        return {ULTIMA: 2.0, ANTERIOR: 3.0, MEDIA: 4.0}[quem] + h / 10
    if geo == 3300100:
        return 9.0
    if geo == RIO and temporada == T3:
        return 5.0
    return 1.0 + h / 10 + semente / 100


def montar(tmp_path, perfis=PERFIS):
    """(dados, raiz) com as notas e a seção 2 de modelos.csv feitas das mesmas contas."""
    dados, raiz = tmp_path / "dados", tmp_path / "raiz"
    raiz.mkdir()
    for nome in ("protocolo.toml", "populacao_publicacoes.csv"):
        shutil.copy(protocolo.RAIZ / nome, raiz)
    texto = (protocolo.RAIZ / "modelos.toml").read_text(encoding="utf-8")
    texto = texto.replace("escolhido = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]", "escolhido = [0, 1]")
    (raiz / "modelos.toml").write_text(texto, encoding="utf-8")
    (raiz / "municipios_rj.csv").write_text(
        "slug,geocodigo,nome\n" + "".join(f"{MUNICIPIOS[g]},{g},{MUNICIPIOS[g]}\n" for g in perfis), encoding="utf-8")
    git(raiz, "init", "-q")
    commitar(raiz, "regras")

    regras = protocolo.carregar(raiz)
    semanas = [d for t in regras["faixas"]["zeros_temporadas"] for d in semanas_da_temporada(t)]
    gravar(dados / "brutos/infodengue-historico" / regras["historico"],
           {g: {d: 0 if i < zeros else 5 for i, d in enumerate(semanas[:presentes])}
            for g, (_, zeros, presentes) in perfis.items()})
    anos = populacao.ler_publicacoes(raiz)
    series = [{"localidade": {"id": str(g)}, "serie": {str(a): str(pop) for a in anos}}
              for g, (pop, _, _) in perfis.items()]
    manifesto(dados / "brutos/ibge-populacao/2026-12-28_000000", "populacao.json",
              json.dumps([{"resultados": [{"series": series}]}]).encode())

    modelos = dados / "derivados/modelos"
    modelos.mkdir(parents=True)
    (modelos / "selecao.json").write_text(
        json.dumps({"temporadas": {t: {"escolhido": e} for t, e in ESCOLHIDOS.items()}}), encoding="utf-8")
    (modelos / "primeiro-resultado.json").write_text(
        json.dumps({"commit": git(raiz, "rev-parse", "HEAD"), "data": "2027-01-01"}), encoding="utf-8")

    referencias, dos_modelos = [], []
    for g in perfis:
        for t in TEMPORADAS:
            for h in HORIZONTES:
                for semente in (0, 1):
                    for quem in ("modelo", *NOMES):
                        v = nota(g, t, h, quem, semente)
                        linha = {"cenario": "central", "semente": semente, "geocodigo": g, "temporada": t, "h": h,
                                 "wis": 10 * v, "wis_log": v, "cobre50": 0, "cobre90": 1}
                        if quem != "modelo":
                            referencias.append(linha | {"referencia": quem})
                            continue
                        linha |= {"modelo": ESCOLHIDOS[t]["modelo"], "config": configuracao(t)}
                        absurdo = linha | {"wis": 1e9, "wis_log": 1e9, "cobre90": 0}
                        outro = "autoarima" if linha["modelo"] == "lightgbm" else "lightgbm"
                        dos_modelos += [linha, absurdo | {"config": "outra"}, absurdo | {"cenario": "lenta"},
                                        absurdo | {"modelo": outro}, absurdo | {"semente": 2}]
    for caminho, colunas, linhas in (
            (dados / "previsoes/retrospectiva/notas.csv.gz", avaliar.COLUNAS_NOTAS, referencias),
            (modelos / "notas-modelos.csv.gz", relatorio_modelos.COLUNAS_NOTAS, dos_modelos)):
        caminho.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(caminho, "wt", encoding="utf-8", newline="") as f:
            escritor = csv.DictWriter(f, fieldnames=colunas, lineterminator="\n")
            escritor.writeheader()
            escritor.writerows(linhas)
    secao2_das_notas(dados, perfis)
    return dados, raiz


def secao2_das_notas(dados, perfis, desvio=0.0):
    linhas = []
    for t in TEMPORADAS:
        for h in HORIZONTES:
            for quem in ("modelo", *NOMES):
                v = fmean(fmean(nota(g, t, h, quem, s) for g in perfis) for s in (0, 1))
                linhas.append({"secao": "2", "quem": ESCOLHIDOS[t]["modelo"] if quem == "modelo" else quem,
                               "cenario": "central", "temporada": t, "h": h, "capital": "com", "sementes": 2,
                               "wis_log": round(v, 6) + desvio})
    escrever_csv(dados / "derivados/modelos/modelos.csv", relatorio_modelos.COLUNAS_TABELA, linhas)


@pytest.fixture(scope="module")
def municipal(tmp_path_factory):
    dados, raiz = montar(tmp_path_factory.mktemp("municipal"))
    return tabelas.por_municipio(dados, raiz, conferir=lambda: 0)


def test_limites_das_faixas_e_semana_ausente(municipal):
    todos = {l["geocodigo"]: l for l in municipal["municipios"] if l["temporada"] == "todos"}
    assert {g: todos[g]["faixa_populacao"] for g in PERFIS} == {
        3300100: "menos de 20.000", 3300159: "de 20.000 a menos de 100.000",
        3300209: "de 20.000 a menos de 100.000", 3300225: "de 100.000 a menos de 500.000",
        3300258: "de 100.000 a menos de 500.000", 3300233: "500.000 ou mais", RIO: "500.000 ou mais"}
    # 3300100 tem 10 semanas presentes de 156, 2 zeradas: as ausentes não contam
    assert {g: todos[g]["faixa_zeros"] for g in PERFIS} == {
        RIO: "menos de 20%", 3300159: "menos de 20%", 3300100: "de 20% a menos de 50%",
        3300225: "de 20% a menos de 50%", 3300209: "de 50% a menos de 80%", 3300258: "de 50% a menos de 80%",
        3300233: "80% ou mais"}


def test_cada_municipio_em_uma_faixa_de_cada_tipo(municipal):
    assert len(municipal["municipios"]) == len(PERFIS) * (3 * 4 + 1)
    assert set(municipal["municipios"][0]) == set(tabelas.COLUNAS_MUNICIPIOS)
    for tipo in ("populacao", "zeros"):
        linhas = [l for l in municipal["faixas"] if l["tipo"] == tipo and l["temporada"] == T1
                  and "sem a capital" not in l["faixa"]]
        assert sum(l["municipios"] for l in linhas) == len(PERFIS)


def test_so_a_configuracao_escolhida_entra(municipal):
    um = next(l for l in municipal["municipios"] if (l["geocodigo"], l["temporada"], l["h"]) == (3300159, T2, 2))
    assert um["wis_log_modelo"] == pytest.approx(1.205) and um["wis_modelo"] == pytest.approx(12.05)
    assert um[f"wis_log_{ULTIMA}"] == pytest.approx(2.2) and um["cobre90"] == 1 and um["n"] == 2


def test_faixas_recebem_a_mesma_regua(municipal):
    def faixa(nome):
        return [l for l in municipal["faixas"] if l["faixa"] == nome]

    assert {l["veredito"] for l in faixa("menos de 20.000")} == {"não ganhou"}
    assert {l["veredito"] for l in faixa("500.000 ou mais")} == {"inconclusivo"}
    assert {l["veredito"] for l in faixa("500.000 ou mais, sem a capital")} == {"ganhou"}
    assert [l["municipios"] for l in faixa("500.000 ou mais, sem a capital")] == [1] * 3
    # a faixa de semanas zeradas que tem a capital também sai sem ela, e as outras não
    assert [l["municipios"] for l in faixa("menos de 20%")] == [2] * 3
    assert [l["municipios"] for l in faixa("menos de 20%, sem a capital")] == [1] * 3
    assert sum("sem a capital" in l["faixa"] for l in municipal["faixas"]) == 2 * 3
    assert {l["referencia"] for l in faixa("menos de 20.000")} == {ULTIMA}

    texto = municipal["texto_faixas"]
    mal = texto.split("### Onde o modelo vai mal")[1].split("###")[0]
    assert "- População, menos de 20.000: não ganhou; cobertura de 90% fora de 85% a 95%" in mal
    assert "- População, 500.000 ou mais: inconclusivo" in mal
    assert "varia muito" in texto and "2027-01-01" in texto and "relógio desta máquina" in texto
    assert "git log --format='%h %ad' --date=iso -- protocolo.toml" in texto and "mais de um commit" not in texto
    assert re.search(r"- `protocolo.toml`: [0-9a-f]{7,} \d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4}\n", texto)
    assert "só o dia, gravado no commit `" in texto and "já estavam no commit `" in texto
    assert "git merge-base --is-ancestor" in texto
    # nos textos saem os nomes legíveis; nas linhas dos CSV, os do protocolo
    for rodado in (texto, municipal["texto_municipios"]):
        assert "última semana" in rodado and not any(n in rodado for n in NOMES)


def test_regra_fora_do_historico_do_primeiro_resultado_e_acusada(tmp_path):
    dados, raiz = montar(tmp_path)
    with open(raiz / "protocolo.toml", "a", encoding="utf-8") as f:
        f.write("# depois do resultado\n")
    commitar(raiz, "muda")
    texto = tabelas.prova_das_faixas(dados, raiz)
    assert f"**Atenção:** o Git não mostra estes commits das regras" in texto and "já estavam" not in texto
    assert git(raiz, "rev-parse", "--short=7", "HEAD")[:7] in texto


def test_texto_dos_municipios_em_ordem_alfabetica(municipal):
    linhas = [l for l in municipal["texto_municipios"].splitlines() if l.startswith("| ")][2:]
    nomes = [l.split("|")[1].strip() for l in linhas]
    assert nomes == sorted(MUNICIPIOS[g] for g in PERFIS)
    angra = next(l for l in linhas if f"| {MUNICIPIOS[3300100]} |" in l)
    assert "| 19.999 | 20,0 | 9,000 |" in angra and "| 0 de 3 |" in angra
    assert "| 2 de 3 |" in next(l for l in linhas if f"| {MUNICIPIOS[RIO]} |" in l)


def test_faixa_vazia_aparece_e_segundo_commit_avisa(tmp_path):
    dados, raiz = montar(tmp_path, {RIO: PERFIS[RIO], 3300100: PERFIS[3300100]})
    with open(raiz / "protocolo.toml", "a", encoding="utf-8") as f:
        f.write("# mudou\n")
    commitar(raiz, "muda")
    r = tabelas.por_municipio(dados, raiz, conferir=lambda: 0)
    vazia = [l for l in r["faixas"] if l["faixa"] == "de 20.000 a menos de 100.000"]
    assert [(l["municipios"], l["veredito"]) for l in vazia] == [(0, "nenhum município")] * 3
    assert "nenhum município" in r["texto_faixas"] and "tem mais de um commit" in r["texto_faixas"]


def test_soma_dos_municipios_tem_de_reproduzir_modelos_csv(tmp_path):
    dados, raiz = montar(tmp_path)
    secao2_das_notas(dados, PERFIS, desvio=5e-6)
    tabelas.por_municipio(dados, raiz, conferir=lambda: 0)
    for desvio in (2e-5, float("nan")):
        secao2_das_notas(dados, PERFIS, desvio=desvio)
        with pytest.raises(ValueError, match="não reproduz"):
            tabelas.por_municipio(dados, raiz, conferir=lambda: 0)


# --- teste real

ANGRA = 3300100
PRIMEIRA = date(2027, 1, 5)


def gravada(dados, pasta, nomes, t=PRIMEIRA, municipios=(RIO,), quantis=range(1, 10)):
    """CSV e .json no formato de prever e prever_modelo, h = 1."""
    ref = sabado_ref(t)
    linhas = [{"sabado_ref": ref, "as_of": t, "referencia": nome, "geocodigo": g, "h": 1, "sabado_alvo": ref + SEMANA,
               "ponto": 5, **dict(zip(prever.COLUNAS[-9:], quantis))} for g in municipios for nome in nomes]
    arquivo = dados / "previsoes" / pasta / f"{ref}.csv"
    escrever_csv(arquivo, prever.COLUNAS, linhas)
    arquivo.with_suffix(".json").write_text(
        json.dumps({"sha256": hashlib.sha256(arquivo.read_bytes()).hexdigest()}), encoding="utf-8")
    return arquivo


def avaliar_em(dados, hoje):
    """As notas das referências, pelo caminho de verdade, e depois as do modelo."""
    avaliar.tempo_real(dados, hoje=hoje)
    return tabelas.teste_real(dados, hoje=hoje)


def test_sem_arquivo_nenhum(tmp_path):
    r = tabelas.teste_real(tmp_path, hoje=date(2026, 12, 31))
    assert r["notas"] == [] and "Nenhuma semana foi avaliada ainda." in r["texto"]
    for trecho in ("avaliadas das referências: 0", "avaliadas do modelo: 0", "a partir de 2027-03-23", "otimista"):
        assert trecho in r["texto"]


def test_gravada_sem_nota(tmp_path):
    gravada(tmp_path, "tempo-real", NOMES)
    gravada(tmp_path, "tempo-real-modelo", ["lightgbm"])
    copia(tmp_path, "2027-01-12_120000", serie(12))
    r = avaliar_em(tmp_path, date(2027, 1, 13))
    assert r["notas"] == [] and "Nenhuma semana foi avaliada ainda." in r["texto"]
    for trecho in ("do modelo gravadas e encontradas nesta cópia: 1", "avaliadas do modelo: 0",
                   "das referências gravadas e encontradas nesta cópia: 1"):
        assert trecho in r["texto"]


def test_nota_contra_a_mesma_copia_e_nos_mesmos_casos(tmp_path):
    gravada(tmp_path, "tempo-real", NOMES, municipios=(RIO, ANGRA))
    gravada(tmp_path, "tempo-real-modelo", ["lightgbm"], quantis=range(8, 17))
    copia(tmp_path, "2027-03-16_120000", serie(100))  # cedo demais para ser a verdade
    copia(tmp_path, "2027-03-23_120000", serie(12))
    copia(tmp_path, "2027-03-30_120000", serie(500))  # tarde
    r = avaliar_em(tmp_path, date(2027, 3, 31))

    with open(tmp_path / "derivados/resultados/tempo-real-modelo.csv", encoding="utf-8", newline="") as f:
        notas = list(csv.DictReader(f))
    assert len(notas) == len(r["notas"]) == 1 and set(notas[0]) == set(avaliar.COLUNAS_REAL)
    assert (notas[0]["referencia"], notas[0]["copia_da_verdade"]) == ("lightgbm", "2027-03-23_120000")
    assert float(notas[0]["wis"]) == pytest.approx(metricas.wis(list(range(8, 17)), 12), abs=1e-6)
    texto = r["texto"]
    assert "sem previsão do modelo, fora da comparação: 1" in texto and "avaliadas do modelo: 1" in texto
    # Angra não tem previsão do modelo: as referências também ficam com um caso só
    for nome in ("LightGBM", "última semana", "ano anterior", "média histórica"):
        assert f"| {nome} | 1 | 1 |" in texto
    assert not any(n in texto for n in NOMES)
    assert "ganhou" not in texto


def test_csv_que_nao_confere_fica_fora(tmp_path):
    gravada(tmp_path, "tempo-real", NOMES)
    arquivo = gravada(tmp_path, "tempo-real-modelo", ["lightgbm"])
    with open(arquivo, "ab") as f:
        f.write(b"\n")
    copia(tmp_path, "2027-03-23_120000", serie(12))
    r = avaliar_em(tmp_path, date(2027, 3, 24))
    assert r["notas"] == [] and f"não confere com o registro ao lado: modelo: {arquivo.name}." in r["texto"]


def test_terca_sem_previsao_do_modelo_e_lacuna(tmp_path):
    gravada(tmp_path, "tempo-real-modelo", ["lightgbm"], t=PRIMEIRA + timedelta(weeks=1))
    r = tabelas.teste_real(tmp_path, hoje=date(2027, 1, 27))
    assert "do modelo, que não são refeitas: 2027-01-05, 2027-01-19, 2027-01-26\n" in r["texto"]


# --- gráficos

SVG = "{http://www.w3.org/2000/svg}"


def elementos(svg, classe, serie):
    return [e for e in ET.fromstring(svg).iter() if e.get("class") == classe and e.get("data-serie") == serie]


def secao2(erro=lambda t, h, quem: 1.0 if quem in NOMES else 0.5):
    return {(t, h, "com", quem): {"wis_log": erro(t, h, quem)}
            for t in TEMPORADAS for h in HORIZONTES for quem in ("lightgbm", *NOMES)}


def quantis_do_exemplo(dados, linhas_a_mais=(), sem=()):
    """quantis-modelos.csv.gz com o exemplo (cal_q de 10 a 90) e linhas que não podem aparecer."""
    linhas = []
    for i, domingo in enumerate(semanas_da_temporada(T1)):
        if i in sem:
            continue
        linha = {"modelo": "lightgbm", "config": configuracao(T1), "cenario": "central", "semente": 0,
                 "geocodigo": RIO, "temporada": T1, "h": 4, "sabado_alvo": domingo + timedelta(days=6),
                 **{f"q{n}": 1e9 for n in protocolo.NIVEIS},
                 **{f"cal_q{n}": 10 * (j + 1) for j, n in enumerate(protocolo.NIVEIS)}}
        linhas.append(linha)
        absurda = linha | {f"cal_q{n}": 123456 for n in protocolo.NIVEIS}
        linhas += [absurda | mudanca for mudanca in linhas_a_mais]
    caminho = dados / "derivados/modelos/quantis-modelos.csv.gz"
    with gzip.open(caminho, "wt", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=relatorio_modelos.COLUNAS_QUANTIS, lineterminator="\n", restval="")
        escritor.writeheader()
        escritor.writerows(linhas)


OUTRAS = ({"semente": 1}, {"cenario": "lenta"}, {"h": 3}, {"config": "outra"}, {"modelo": "autoarima"},
          {"temporada": T2}, {"geocodigo": 3300100})


@pytest.fixture(scope="module")
def com_exemplo(tmp_path_factory):
    dados, raiz = montar(tmp_path_factory.mktemp("exemplo"))
    quantis_do_exemplo(dados)
    return dados, raiz


def test_os_dois_svg_sao_xml_com_titulo_e_descricao(com_exemplo):
    for svg in (graficos.erro_por_horizonte(secao2(), TEMPORADAS, HORIZONTES), graficos.exemplo_capital(*com_exemplo)):
        arvore = ET.fromstring(svg)
        assert arvore.tag == f"{SVG}svg" and arvore.findtext(f"{SVG}title") and arvore.findtext(f"{SVG}desc")


def test_um_ponto_por_linha_pedida(com_exemplo):
    svg = graficos.erro_por_horizonte(secao2(), TEMPORADAS, HORIZONTES)
    assert [len(elementos(svg, "ponto", q)) for q in (graficos.MODELO, *NOMES)] == [12] * 4
    assert svg.count("modelo: LightGBM") == 3


def test_falta_abre_buraco_sem_ligar_os_vizinhos():
    def erro(t, h, quem):
        return "" if (t, h, quem) == (T1, 2, ULTIMA) else 1.0

    svg = graficos.erro_por_horizonte(secao2(erro), TEMPORADAS, HORIZONTES)
    primeiro = elementos(svg, "linha", ULTIMA)[0].get("d")
    assert primeiro.count("M") == 2 and primeiro.count("L") == 1
    assert len(elementos(svg, "ponto", ULTIMA)) == 11

    semanas = [date(2023, 10, 14) + timedelta(weeks=i) for i in range(10)]
    previsto = {s: list(range(1, 10)) for i, s in enumerate(semanas) if i != 3}
    observado = {s: None if i == 6 else 5 for i, s in enumerate(semanas)}
    svg = graficos.desenhar_exemplo(semanas, observado, previsto, "lightgbm")
    for serie, buraco in (("mediana", 3), ("observado", 6)):
        d = elementos(svg, "linha", serie)[0].get("d")
        assert d.count("M") == 2 and d.count("L") == 7, buraco
        assert len(elementos(svg, "ponto", serie)) == 9
    assert len(elementos(svg, "faixa", "90")) == len(elementos(svg, "faixa", "50")) == 2


def test_mesma_entrada_mesmos_bytes(com_exemplo):
    assert graficos.exemplo_capital(*com_exemplo) == graficos.exemplo_capital(*com_exemplo)
    assert (graficos.erro_por_horizonte(secao2(), TEMPORADAS, HORIZONTES)
            == graficos.erro_por_horizonte(secao2(), TEMPORADAS, HORIZONTES))


def test_linha_de_outra_rodada_nao_entra_no_exemplo(tmp_path):
    dados, raiz = montar(tmp_path)
    quantis_do_exemplo(dados)
    sozinho = graficos.exemplo_capital(dados, raiz)
    quantis_do_exemplo(dados, OUTRAS)
    assert graficos.exemplo_capital(dados, raiz) == sozinho


# --- python -m resultados

README = ("# Projeto de mentira\n\nAntes.\n\n<!-- resultados:inicio -->\nSem número.\n<!-- resultados:fim -->\n\n"
          "O código é [MIT](LICENSE).\n")


def projeto(tmp_path, readme=README):
    """(dados, raiz) com tudo o que o comando lê, e um README de mentira commitado."""
    dados, raiz = montar(tmp_path)
    (raiz / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    (raiz / "correcoes.toml").write_text('[[correcao]]\ncommit = "0123456789abcdef"\ndata = 2026-12-31\n'
                                         'defeito = "defeito de mentira"\narquivos = ["x.py"]\n', encoding="utf-8")
    commitar(raiz, "readme")
    quantis_do_exemplo(dados)

    # a seção 2 inteira: o wis_log com a capital é o das notas, e o resto é inventado
    with open(dados / "derivados/modelos/modelos.csv", encoding="utf-8", newline="") as f:
        linhas = [l | {"rel_log": 1, "rel": 1, "wis": 10, "cobre90": 0.9} for l in csv.DictReader(f)]
    escrever_csv(dados / "derivados/modelos/modelos.csv", relatorio_modelos.COLUNAS_TABELA,
                 linhas + [l | {"capital": "sem"} for l in linhas])
    vereditos = [{"fator": fator, "modelo": "LightGBM", "veredito": "ajuda",
                  "temporadas": {t: {"com": 1, "sem": 2} for t in TEMPORADAS}} for fator in ("atraso", "clima")]
    (dados / "derivados/modelos/modelos.json").write_text(
        json.dumps({"vereditos": vereditos, "fontes": {"x": "y"}}), encoding="utf-8")
    return dados, raiz


def rodar(dados, raiz, codigo=0):
    return comando.gravar(dados, raiz, conferir=lambda: codigo, hoje=date(2026, 12, 31))


def test_grava_tudo_dentro_de_dados(tmp_path, capsys):
    dados, raiz = projeto(tmp_path)
    antes = {c for c in tmp_path.rglob("*") if c.is_file() and ".git" not in c.parts}
    assert rodar(dados, raiz) == 0
    novos = {c for c in tmp_path.rglob("*") if c.is_file() and ".git" not in c.parts} - antes
    assert {c.parent for c in novos} == {dados / "derivados/resultados"}
    assert sorted(c.name for c in novos) == sorted([
        "principal.csv", "faixas.csv", "municipios.csv", "municipios.md", "tempo-real-modelo.csv",
        "erro-por-horizonte.svg", "exemplo-capital.svg", "README-com-resultados.md", "resultados.json"])
    # no terminal, só os caminhos
    assert sorted(capsys.readouterr().out.splitlines()) == sorted(map(str, novos))

    texto = (dados / "derivados/resultados/README-com-resultados.md").read_text(encoding="utf-8")
    inicio, fim = README.split("\nSem número.\n")
    assert texto.startswith(inicio) and texto.endswith(fim.replace("](LICENSE)", "](../../../LICENSE)"))
    trecho = texto[len(inicio):-len(fim)]
    partes = ["Não publicar", "não é o primeiro resultado", "- 2026-12-31, `0123456789ab`: defeito de mentira.",
              "O modelo ganha da melhor referência", "- h = 1:", "#### Municípios sem a capital",
              "(erro-por-horizonte.svg)", "#### Onde o modelo vai mal", "(municipios.md)", "(exemplo-capital.svg)",
              "Tratar o atraso, no LightGBM: **ajuda**", "## Teste real"]
    assert [trecho.index(p) for p in partes] == sorted(trecho.index(p) for p in partes)
    assert "Sem número." not in texto and MUNICIPIOS[3300159] not in trecho

    registro = json.loads((dados / "derivados/resultados/resultados.json").read_text(encoding="utf-8"))
    assert registro["proveniencia"]["commit_codigo"] and registro["fontes"] == {"x": "y"}
    assert "derivados/modelos/quantis-modelos.csv.gz" in registro["sha256_lidos"]
    assert str(tmp_path) not in json.dumps(registro)


@pytest.mark.parametrize("readme", [
    "sem marca\n", "<!-- resultados:inicio -->\n", "<!-- resultados:fim -->\n",
    "<!-- resultados:fim -->\n<!-- resultados:inicio -->\n"], ids=["sem", "só início", "só fim", "trocadas"])
def test_marcas_erradas_nao_gravam_nada(tmp_path, capsys, readme):
    dados, raiz = projeto(tmp_path, readme)
    assert rodar(dados, raiz) == 1
    assert "README.md precisa de uma marca" in capsys.readouterr().out
    assert not (dados / "derivados/resultados").exists()


def test_sem_correcao_o_texto_diz_que_e_o_primeiro():
    assert "primeiro resultado dos modelos, sem correção" in comando.texto_correcoes([])


def test_lote_incompleto_sai_com_1_sem_gravar(tmp_path):
    dados, raiz = projeto(tmp_path)
    assert rodar(dados, raiz, codigo=1) == 1
    assert not (dados / "derivados/resultados").exists()


def test_recusa_sem_commit_e_pasta_que_nao_e_dados(tmp_path):
    dados, raiz = projeto(tmp_path)
    fora = tmp_path / "numeros"
    dados.rename(fora)
    assert rodar(fora, raiz) == 5 and not (fora / "derivados/resultados").exists()
    fora.rename(dados)
    with open(raiz / "README.md", "a", encoding="utf-8") as f:
        f.write("mudou\n")
    assert rodar(dados, raiz) == 5 and not (dados / "derivados/resultados").exists()


@pytest.mark.parametrize(("com", "veredito", "quedas"), [
    ([1, 1, 1], "ajuda", 3), ([1, 3, 3], "inconclusivo", 1), ([3, 3, 3], "não ajudou", 0)])
def test_frase_de_cada_veredito(com, veredito, quedas):
    temporadas = {t: {"com": c, "sem": 2} for t, c in zip(TEMPORADAS, com)}
    texto = comando.texto_vereditos(
        [{"fator": "clima", "modelo": "AutoARIMA", "veredito": veredito, "temporadas": temporadas}])
    assert f"- O clima, no AutoARIMA: **{veredito}** (o erro caiu em {quedas} de 3 temporadas)." in texto


def test_opcoes_chegam_ao_teste_real(monkeypatch):
    recebido = {}
    monkeypatch.setattr(comando, "gravar", lambda dados, **opcoes: recebido.update(opcoes, dados=dados) or 0)
    assert comando.principal(["--dados", "d", "--copias", "c", "--previsoes-modelo", "m",
                              "--previsoes-referencias", "r"]) == 0
    assert recebido == {"dados": "d", "copias": "c", "previsoes_modelo": "m", "previsoes_referencias": "r"}
