"""Tabelas finais, com números montados à mão. Nada aqui é dado real."""
import csv
import shutil

import pytest

from previsao import protocolo, relatorio_modelos
from previsao.referencias import NOMES
from resultados import tabelas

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
