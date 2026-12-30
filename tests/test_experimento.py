"""Unidades, disputa e travas do lote, com dado sintético. Nada aqui é dado real.

A raiz de cada teste é um repositório git com as regras reduzidas, e a proveniência é a de verdade: o código
que roda é o do projeto, e os arquivos vigiados são os da raiz sintética.
"""
import ast
import json
import re
import shutil
from datetime import date

import pytest
from sintetico import GEOS, RIO, montar
from test_protocolo import commitar, git

pytest.importorskip("lightgbm")

from previsao import avaliar, protocolo, unidades
from previsao.arquivo import Arquivo
from previsao.unidades import Unidade

TEMPORADA = "2024-25"


def reduzir(raiz):
    """Um tamanho, sem Fourier, uma semente na disputa e uma temporada anterior."""
    caminho = raiz / "modelos.toml"
    texto = caminho.read_text(encoding="utf-8")
    texto = re.sub(r"(?ms)^\[lightgbm\.tamanhos\.grande\].*?(?=^\[arima\])", "", texto)
    for chave, valor in (("fourier", "[0]"), ("disputa", "[0]"), ("comparacoes", "[0]"), ("escolhido", "[0, 1]"),
                         ("temporadas_anteriores", "1")):
        texto = re.sub(rf"(?m)^{chave} = .*$", f"{chave} = {valor}", texto)
    caminho.write_text(texto, encoding="utf-8")


def preparar(pasta, **opcoes):
    """(dados, raiz): a raiz é um repositório com tudo commitado."""
    dados, raiz = montar(pasta, **opcoes)
    reduzir(raiz)
    (raiz / "previsao").mkdir()
    for nome in ("unidades", "prever"):
        (raiz / f"previsao/{nome}.py").write_bytes(b"X = 1\n")
    (raiz / "LEIAME.md").write_bytes(b"documento\n")
    git(raiz, "init", "-q")
    git(raiz, "config", "core.autocrlf", "false")
    commitar(raiz, "inicial")
    return dados, raiz


def copiar(base, destino):
    """Cópia própria da pasta dados e do repositório já montados."""
    saida = []
    for pasta in base:
        saida.append(destino / pasta.name)
        shutil.copytree(pasta, saida[-1])
    return tuple(saida)


@pytest.fixture(scope="module")
def pronta(tmp_path_factory):
    return preparar(tmp_path_factory.mktemp("pronta"))


def lgbm(**outros):
    return Unidade(**{"modelo": "lightgbm", "tamanho_ou_k": "pequeno", "clima": False, "tratamento": "central",
                      "cenario": "central", "semente": 0, "temporada": TEMPORADA} | outros)


def arima(**outros):
    return lgbm(**{"modelo": "autoarima", "tamanho_ou_k": 0} | outros)


def rodar(u, dados, raiz):
    unidades.esquecer()
    return unidades.rodar_unidade(u, dados, raiz)


def sha_de(raiz):
    return protocolo.proveniencia_modelos(raiz)["sha256_vigiados"]


# --- unidade


def test_rodar_duas_vezes_nao_recalcula(pronta, tmp_path, monkeypatch):
    dados, raiz = copiar(pronta, tmp_path)
    u = lgbm()
    assert rodar(u, dados, raiz) is not None
    csv, registro = unidades.arquivos(u, dados)
    antes = csv.read_bytes(), registro.read_bytes()
    monkeypatch.setattr(unidades, "calcular", lambda *a, **k: pytest.fail("recalculou"))
    assert rodar(u, dados, raiz) is None
    assert (csv.read_bytes(), registro.read_bytes()) == antes

    feito = json.loads(registro.read_text(encoding="utf-8"))
    assert feito["proveniencia"]["sha256_vigiados"] == sha_de(raiz)
    assert feito["fontes"] and feito["reservas"] == [] and feito["segundos"] >= 0
    linhas = unidades.ler_unidade(u, dados)
    agenda = unidades.datas([TEMPORADA], [1, 2, 3, 4])
    assert len(linhas) == len(GEOS) * sum(map(len, agenda.values()))
    assert {l["referencia"] for l in linhas} == {"lightgbm"}
    assert all(l["quantis"] == sorted(l["quantis"]) and l["ponto"] == l["quantis"][4] for l in linhas)


@pytest.mark.parametrize("estrago", ["sem_json", "outro_csv", "outros_vigiados"])
def test_unidade_incompleta_ou_velha_e_refeita(pronta, tmp_path, estrago):
    dados, raiz = copiar(pronta, tmp_path)
    u = lgbm()
    rodar(u, dados, raiz)
    csv, registro = unidades.arquivos(u, dados)
    bons = csv.read_bytes()
    if estrago == "sem_json":
        registro.unlink()
    elif estrago == "outro_csv":
        csv.write_bytes(bons + b"\0")
    else:
        feito = json.loads(registro.read_text(encoding="utf-8"))
        feito["proveniencia"]["sha256_vigiados"] = "0" * 64
        registro.write_text(json.dumps(feito), encoding="utf-8")
    assert not unidades.vale(u, dados, sha_de(raiz))
    assert rodar(u, dados, raiz) is not None
    assert unidades.vale(u, dados, sha_de(raiz)) and csv.read_bytes() == bons


def test_so_o_codigo_vigiado_invalida(pronta, tmp_path):
    dados, raiz = copiar(pronta, tmp_path)
    u = lgbm()
    rodar(u, dados, raiz)
    sha = sha_de(raiz)

    (raiz / "LEIAME.md").write_bytes(b"outro documento\n")
    commitar(raiz, "docs")
    (raiz / "previsao/prever.py").write_bytes(b"X = 2\n")  # nem commitado precisa estar
    assert sha_de(raiz) == sha and unidades.vale(u, dados, sha_de(raiz))
    assert rodar(u, dados, raiz) is None

    (raiz / "previsao/unidades.py").write_bytes(b"X = 2\n")
    commitar(raiz, "codigo")
    assert not unidades.vale(u, dados, sha_de(raiz))


def test_regra_mudada_no_meio_da_unidade_nao_deixa_unidade(pronta, tmp_path, monkeypatch):
    dados, raiz = copiar(pronta, tmp_path)
    u, calcular = lgbm(), unidades.calcular

    def com_mudanca(*args, **opcoes):
        saida = calcular(*args, **opcoes)
        (raiz / "previsao/unidades.py").write_bytes(b"X = 3\n")
        return saida

    monkeypatch.setattr(unidades, "calcular", com_mudanca)
    with pytest.raises(unidades.Mudou):
        rodar(u, dados, raiz)
    assert not unidades.arquivos(u, dados)[1].exists()


def test_executar_para_quando_um_vigiado_fica_sujo(pronta, tmp_path, capsys):
    dados, raiz = copiar(pronta, tmp_path)
    registro = protocolo.proveniencia_modelos(raiz)
    lista = [lgbm(), lgbm(semente=1)]

    def sujo():
        (raiz / "modelos.toml").write_bytes((raiz / "modelos.toml").read_bytes() + b"# mudou\n")
        return protocolo.proveniencia_modelos(raiz)

    with pytest.raises(unidades.Mudou):
        unidades.executar(lista, dados, raiz, registro, processos=1, conferir=sujo)
    assert not unidades.arquivos(lista[1], dados)[1].exists()
    saida = capsys.readouterr().out
    assert re.fullmatch(rf"unidade 1 de 2: {re.escape(lista[0].chave)}, \d+ s\n", saida)


def test_executar_em_dois_processos(pronta, tmp_path, capsys):
    dados, raiz = copiar(pronta, tmp_path)
    registro = protocolo.proveniencia_modelos(raiz)
    lista = [lgbm(), lgbm(clima=True), lgbm()]
    unidades.executar(lista, dados, raiz, registro, processos=2)
    assert all(unidades.vale(u, dados, registro["sha256_vigiados"]) for u in lista)
    assert capsys.readouterr().out.count(" de 2: ") == 2


def test_autoarima_sai_com_o_nivel_recente_do_lightgbm_e_calibra(pronta, tmp_path):
    dados, raiz = copiar(pronta, tmp_path)
    for u in (lgbm(), arima(clima=True)):
        rodar(u, dados, raiz)
    niveis = [{(l["geocodigo"], l["h"], l["sabado_ref"]): l["nivel_recente"] for l in unidades.ler_unidade(u, dados)}
              for u in (lgbm(), arima(clima=True))]
    assert niveis[0] == niveis[1] and len(niveis[0]) > 0 and any(niveis[0].values())

    regras = protocolo.carregar_modelos(raiz)
    regras["calibracao"]["minimo"] = 5
    brutas = unidades.ler_unidade(arima(clima=True), dados)
    linhas, registros = unidades.calibrar_unidade(arima(clima=True), None, Arquivo(dados, raiz=raiz), dados, regras)
    chaves = ("referencia", "geocodigo", "h", "sabado_alvo")
    assert [[l[c] for c in chaves] for l in linhas] == [[l[c] for c in chaves] for l in brutas]
    assert {l["referencia"] for l in linhas} == {"autoarima"}
    assert any(a["quantis"] != b["quantis"] for a, b in zip(linhas, brutas))
    assert len(registros) == len(unidades.datas([TEMPORADA], [1, 2, 3, 4])) and any(registros[-1]["erros"].values())


def test_calcular_ate_uma_data_nao_grava(pronta):
    dados, raiz = pronta
    agenda = list(unidades.datas([TEMPORADA], [1, 2, 3, 4]))
    unidades.esquecer()
    saida = unidades.rodar_unidade(lgbm(), dados, raiz, ate=agenda[9])
    assert {l["sabado_ref"] for l in saida["linhas"]} == {t - unidades.TERCA for t in agenda[:10]}
    assert saida["ajustes"] == 2  # reajuste nas datas 0 e 8
    assert not (dados / "previsoes").exists()


def test_tratamento_normalizado():
    assert lgbm(tratamento="otimista") == lgbm(tratamento="central")
    assert lgbm(tratamento="otimista").chave == lgbm(tratamento="central").chave
    assert lgbm(tratamento="otimista", cenario="lenta") != lgbm(tratamento="central", cenario="lenta")
    assert lgbm(tratamento="central", cenario="revisado") == lgbm(tratamento="nao", cenario="revisado")


def test_doenca_no_arquivo(pronta):
    dados, raiz = pronta
    t = date(2025, 3, 4)
    padrao, dengue = Arquivo(dados, raiz=raiz), Arquivo(dados, raiz=raiz, doenca="dengue")
    assert dengue.serie(RIO, t) == padrao.serie(RIO, t) and dengue.fontes(t) == padrao.fontes(t)


def test_datas_iguais_as_de_avaliar():
    temporadas = [f"{a}-{(a + 1) % 100:02d}" for a in range(2020, 2026)]
    assert unidades.datas(temporadas, [1, 2, 3, 4]) == avaliar.datas(temporadas, [1, 2, 3, 4])


# --- lista vigiada


def alcancados(*inicio):
    """Módulos de previsao importados a partir desses, inclusive os de dentro de funções."""
    vistos, fila = set(), ["__init__", *inicio]
    while fila:
        nome = fila.pop()
        caminho = protocolo.RAIZ / f"previsao/{nome}.py"
        if nome in vistos:
            continue
        vistos.add(nome)
        if not caminho.exists():
            continue
        for no in ast.walk(ast.parse(caminho.read_text(encoding="utf-8"))):
            if isinstance(no, ast.ImportFrom) and no.module == "previsao":
                fila += [a.name for a in no.names]
            elif isinstance(no, ast.ImportFrom) and no.module.startswith("previsao."):
                fila.append(no.module.split(".")[1])
            elif isinstance(no, ast.Import):
                fila += [a.name.split(".")[1] for a in no.names if a.name.startswith("previsao.")]
    return vistos


def fora_da_lista(nomes, vigiados):
    return {n for n in nomes if f"previsao/{n}.py" not in vigiados}


INICIOS = [m for m in ("unidades", "experimento") if (protocolo.RAIZ / f"previsao/{m}.py").exists()]


def test_tudo_que_o_lote_importa_e_vigiado():
    nomes = alcancados(*INICIOS)
    assert {"unidades", "modelo_arima", "modelo_lgbm", "calibrar", "arquivo", "relatorio_dados", "regra"} <= nomes
    assert fora_da_lista(nomes, protocolo.VIGIADOS_MODELOS) == set()
    assert not {"avaliar", "prever"} & nomes
    sem = tuple(v for v in protocolo.VIGIADOS_MODELOS if v != "previsao/calibrar.py")
    assert fora_da_lista(nomes, sem) == {"calibrar"}
