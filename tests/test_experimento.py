"""Unidades, disputa e travas do lote, com dado sintético. Nada aqui é dado real.

A raiz de cada teste é um repositório git com as regras reduzidas, e a proveniência é a de verdade: o código
que roda é o do projeto, e os arquivos vigiados são os da raiz sintética.
"""
import ast
import csv
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from sintetico import GEOS, RIO, SEMANAS, montar
from test_protocolo import commitar, git
from test_referencias import gravar

pytest.importorskip("lightgbm")

from previsao import avaliar, calibrar, experimento, metricas, protocolo, relatorio_modelos, unidades
from previsao.arquivo import Arquivo, sabado_ref
from previsao.referencias import Referencias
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
    # só o cabeçalho: o teste parte de um registro vazio, qualquer que seja o do projeto
    registro = (protocolo.RAIZ / "correcoes.toml").read_text(encoding="utf-8")
    (raiz / "correcoes.toml").write_text(registro.split("\n[[correcao]]")[0] + "\n", encoding="utf-8", newline="\n")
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


def test_executar_agrupa_por_contexto_sem_mudar_a_saida(pronta, tmp_path, monkeypatch):
    dados, raiz = copiar(pronta, tmp_path / "junto")
    lista = [lgbm(), lgbm(semente=1), lgbm(temporada="2023-24"), lgbm(semente=1, temporada="2023-24")]
    refeitos, original = [], unidades.esquecer

    def contar():
        if unidades._CONTEXTO:
            refeitos.append(unidades._CONTEXTO["chave"])
        original()

    monkeypatch.setattr(unidades, "esquecer", contar)
    unidades.executar(lista, dados, raiz, protocolo.proveniencia_modelos(raiz), processos=1)
    assert len(refeitos) == 2  # um contexto por semente, e não um por unidade

    sozinhas, raiz_sozinhas = copiar(pronta, tmp_path / "sozinhas")
    for u in lista:
        rodar(u, sozinhas, raiz_sozinhas)
        assert unidades.arquivos(u, dados)[0].read_bytes() == unidades.arquivos(u, sozinhas)[0].read_bytes()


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


def test_calcular_le_a_pasta_de_copias_pedida(pronta, tmp_path):
    dados, raiz = pronta
    ate = list(unidades.datas([TEMPORADA], [1, 2, 3, 4]))[3]
    zeros = {geo: {d: 0 for d in SEMANAS if d < ate} for geo in GEOS}
    gravar(tmp_path / "copias/2024-09-01_120000", zeros)

    def quantis(**opcoes):
        unidades.esquecer()
        return [l["quantis"] for l in unidades.calcular(lgbm(), dados, raiz, ate, **opcoes)["linhas"]]

    assert quantis(copias=tmp_path / "copias") != quantis()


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


def test_tudo_que_o_lote_importa_e_vigiado():
    nomes = alcancados("unidades", "experimento")
    assert {"unidades", "modelo_arima", "modelo_lgbm", "calibrar", "arquivo", "relatorio_dados", "regra"} <= nomes
    assert fora_da_lista(nomes, protocolo.VIGIADOS_MODELOS) == set()
    assert not {"avaliar", "prever"} & nomes
    sem = tuple(v for v in protocolo.VIGIADOS_MODELOS if v != "previsao/calibrar.py")
    assert fora_da_lista(nomes, sem) == {"calibrar"}


# --- disputa

DISPUTADA = "2023-24"
T_S = min(unidades.datas([DISPUTADA], [1, 2, 3, 4]))


def rodar_disputa(dados, raiz):
    modelos = protocolo.carregar_modelos(raiz)
    registro = protocolo.proveniencia_modelos(raiz)
    lista = experimento.unidades_de_disputa(modelos, [DISPUTADA])
    unidades.executar(lista, dados, raiz, registro, processos=4)
    return dados, raiz, modelos


@pytest.fixture(scope="module")
def limpa(tmp_path_factory):
    return rodar_disputa(*preparar(tmp_path_factory.mktemp("limpa")))


@pytest.fixture(scope="module")
def envenenada(tmp_path_factory):
    """Tudo o que é posterior a t_S vira um número absurdo, inclusive o total do histórico."""
    return rodar_disputa(*preparar(tmp_path_factory.mktemp("veneno"), envenenado=True, t=T_S))


def escolha(pasta):
    return experimento.disputar(*pasta, [DISPUTADA])


def pelo_total(referencias, geo, sabado_alvo, corte):
    """A disputa errada de propósito: o total final, sem corte."""
    return referencias.arquivo.total(geo, sabado_alvo - experimento.SEIS)


def test_nada_posterior_a_t_S_muda_a_escolha(limpa, envenenada):
    certa = escolha(limpa)
    assert escolha(envenenada) == certa
    entrada = certa[DISPUTADA]
    assert entrada["t_S"] == str(T_S) and entrada["temporadas_usadas"] == ["2022-23"]
    assert date.fromisoformat(entrada["corte_da_verdade"]) < T_S
    assert len(entrada["candidatos"]) == 8 and all(c["nota"] > 0 for c in entrada["candidatos"])
    assert entrada["escolhido"] in entrada["melhor"].values()
    # a temporada disputada tem alvos depois de t_S: sem eles o veneno não provaria nada
    linhas = unidades.ler_unidade(lgbm(temporada="2022-23"), limpa[0])
    assert max(l["sabado_alvo"] for l in linhas) > sabado_ref(T_S)


def test_disputa_pontuada_com_o_total_e_acusada(limpa, envenenada, monkeypatch):
    certa = escolha(limpa)
    monkeypatch.setattr(experimento, "_verdade", pelo_total)
    errada = escolha(limpa)
    assert errada != certa  # o total difere do que se via na idade 10
    assert escolha(envenenada) != errada


def test_verdade_so_ate_o_corte_e_sem_o_total(limpa, monkeypatch):
    dados, raiz, _ = limpa
    a = Arquivo(dados, raiz=raiz)
    referencias = Referencias(a)
    corte = sabado_ref(T_S) - experimento.IDADE
    assert experimento._verdade(referencias, RIO, corte + timedelta(weeks=1), corte) is None
    y = experimento._verdade(referencias, RIO, corte, corte)
    assert y == a.valor(RIO, corte - experimento.SEIS, T_S) < a.total(RIO, corte - experimento.SEIS)


def test_empate_vai_para_o_mais_simples():
    modelos = protocolo.carregar_modelos()

    def c(modelo, k, clima=False, tratamento="nao"):
        return {"modelo": modelo, "tamanho_ou_k": k, "clima": clima, "tratamento": tratamento}

    def melhor(*notas):
        return experimento._melhor(list(notas), modelos)

    simples = c("lightgbm", "pequeno")
    assert melhor((c("lightgbm", "pequeno", clima=True), 1.0), (simples, 1.0 + 1e-7)) == simples
    assert melhor((c("lightgbm", "pequeno", tratamento="central"), 1.0), (simples, 1.0)) == simples
    assert melhor((c("lightgbm", "grande"), 1.0), (simples, 1.0)) == simples
    assert melhor((c("autoarima", 2), 1.0), (c("autoarima", 0), 1.0)) == c("autoarima", 0)
    assert melhor((simples, 1.0), (c("autoarima", 0), 1.0)) == c("autoarima", 0)
    # a ordem é essa: sem clima vale mais que sem tratamento
    tratado = c("lightgbm", "pequeno", tratamento="central")
    assert melhor((c("lightgbm", "pequeno", clima=True), 1.0), (tratado, 1.0)) == tratado
    # diferença que não é empate fica com a menor nota
    assert melhor((c("lightgbm", "grande", True, "central"), 1.0), (simples, 1.00001))["tamanho_ou_k"] == "grande"


# --- o que o lote roda


def test_unidades_de_teste_e_sementes():
    regras, modelos = protocolo.carregar(), protocolo.carregar_modelos()
    melhor = {"lightgbm": {"modelo": "lightgbm", "tamanho_ou_k": "grande", "clima": True, "tratamento": "central"},
              "autoarima": {"modelo": "autoarima", "tamanho_ou_k": 2, "clima": False, "tratamento": "nao"}}
    lista = experimento.unidades_de_teste(regras, modelos, {"2024-25": {"melhor": melhor,
                                                                        "escolhido": melhor["lightgbm"]}})
    assert len(lista) == len(set(lista)) and {u.temporada for u in lista} == {"2023-24", "2024-25"}

    def sementes(**filtro):
        return {u.semente for u in lista if all(getattr(u, c) == v for c, v in filtro.items())}

    dez, tres = set(range(10)), {0, 1, 2}
    for cenario in ("central", "rapida", "lenta"):
        assert sementes(modelo="lightgbm", clima=True, tratamento="central", cenario=cenario) == dez
        assert sementes(modelo="lightgbm", clima=True, tratamento="nao", cenario=cenario) == tres
        assert sementes(modelo="autoarima", clima=False, tratamento="nao", cenario=cenario) == tres
        assert sementes(modelo="autoarima", clima=False, tratamento="central", cenario=cenario) == tres
    for modelo, clima, tratamento in (("lightgbm", False, "central"), ("autoarima", True, "nao")):
        trocado = [u for u in lista if (u.modelo, u.clima, u.tratamento) == (modelo, clima, tratamento)]
        assert {u.cenario for u in trocado} == {"central"} and {u.semente for u in trocado} == tres
    assert {u.cenario for u in lista if u.tratamento == "otimista"} == {"rapida", "lenta"}
    assert sementes(cenario="revisado") == {0}
    # por temporada: LightGBM 30 + 9 + 3 + 6 + 1 e AutoARIMA 9 + 9 + 3 + 6 + 1
    assert len(lista) == 2 * (49 + 28)


def falso_relatar(chamadas):
    """Grava arquivos com os nomes das saídas, sem conta nenhuma."""
    def relatar(dados, raiz, proveniencia):
        chamadas.append(proveniencia["sha256_vigiados"])
        for nome in experimento.SAIDAS:
            (dados / "derivados/modelos" / nome).write_bytes(f"{nome} {chamadas[-1]}".encode())

    return relatar


def test_disputa_das_quatro_temporadas_vem_antes_do_teste(pronta, tmp_path, monkeypatch):
    dados, raiz = copiar(pronta, tmp_path)
    modelos = protocolo.carregar_modelos(raiz)
    disputadas = ["2023-24", "2024-25", "2025-26", "2026-27"]
    passos = []
    melhor = {m: {"modelo": m, "tamanho_ou_k": k, "clima": False, "tratamento": "nao"}
              for m, k in (("lightgbm", "pequeno"), ("autoarima", 0))}

    def disputar(dados, raiz, modelos, pedidas):
        passos.append(("disputa", pedidas))
        return {s: {"melhor": melhor, "escolhido": melhor["lightgbm"]} for s in pedidas}

    monkeypatch.setattr(experimento, "disputar", disputar)
    assert experimento.lote(dados, 1, raiz=raiz, executar=lambda lista, *a: passos.append(("executar", lista)),
                            relatar=falso_relatar([])) == 0
    assert [p for p, _ in passos] == ["executar", "disputa", "executar"] and passos[1][1] == disputadas
    primeiras = passos[0][1]
    assert primeiras == experimento.unidades_de_disputa(modelos, disputadas)
    assert {u.temporada for u in primeiras} == {f"{a}-{a - 1999}" for a in range(2022, 2026)}
    assert len(primeiras) == 8 * 4


def test_temporadas_de_disputa_das_regras_de_verdade():
    modelos = protocolo.carregar_modelos()
    disputadas = experimento.temporadas_disputadas(protocolo.carregar(), modelos)
    assert disputadas == ["2023-24", "2024-25", "2025-26", "2026-27"]
    assert experimento.temporadas_de_disputa(modelos, disputadas) == [f"{a}-{a - 1999}" for a in range(2020, 2026)]
    assert len(experimento.candidatos(modelos)) == 16
    assert len(experimento.unidades_de_disputa(modelos, disputadas)) == 16 * 6 * 3


# --- lote, piloto e doença


@pytest.fixture(scope="module")
def feito(tmp_path_factory):
    """Um lote inteiro, uma temporada disputada, com um relatório de mentira."""
    dados, raiz = preparar(tmp_path_factory.mktemp("feito"))
    chamadas = []
    with pytest.MonkeyPatch.context() as m:
        saida = io.StringIO()
        m.setattr(sys, "stdout", saida)
        codigo = experimento.lote(dados, 4, raiz=raiz, temporadas=[DISPUTADA], relatar=falso_relatar(chamadas))
    return dados, raiz, codigo, saida.getvalue(), chamadas


def test_lote_nao_mostra_nota_nem_previsao(feito):
    dados, raiz, codigo, saida, chamadas = feito
    assert codigo == 0 and len(chamadas) == 1
    assert saida and all(re.fullmatch(r"unidade \d+ de \d+: \S+, \d+ s", l) for l in saida.splitlines())
    assert "wis" not in saida.lower()

    selecao = json.loads((dados / "derivados/modelos/selecao.json").read_text(encoding="utf-8"))
    registro = protocolo.proveniencia_modelos(raiz)
    assert selecao["sha256_vigiados"] == registro["sha256_vigiados"] == chamadas[0]
    assert selecao["sha256_modelos"] == registro["sha256_modelos"] and selecao["commit"] == registro["commit_codigo"]
    for entrada in selecao["temporadas"].values():
        assert entrada["temporadas_usadas"] == ["2022-23"] and entrada["corte_da_verdade"] < entrada["t_S"]
    modelos = protocolo.carregar_modelos(raiz)
    lista = experimento.unidades_de_disputa(modelos, [DISPUTADA])
    lista += experimento.unidades_de_teste(protocolo.carregar(raiz), modelos, selecao["temporadas"])
    assert all(unidades.vale(u, dados, registro["sha256_vigiados"]) for u in lista)


def test_lote_retomado_nao_refaz(feito, tmp_path, monkeypatch, capsys):
    dados, raiz = copiar(feito[:2], tmp_path)
    selecao = dados / "derivados/modelos/selecao.json"
    antes = selecao.read_bytes()
    monkeypatch.setattr(unidades, "calcular", lambda *a, **k: pytest.fail("recalculou"))
    monkeypatch.setattr(experimento, "disputar", lambda *a: pytest.fail("disputou de novo"))
    assert experimento.lote(dados, 1, raiz=raiz, temporadas=[DISPUTADA], relatar=falso_relatar([])) == 0
    assert selecao.read_bytes() == antes and capsys.readouterr().out == ""


@pytest.mark.parametrize("modo", ["lote", "piloto"])
def test_doenca_sem_modelo_nem_abre_os_dados(pronta, tmp_path, monkeypatch, capsys, modo):
    monkeypatch.setattr(experimento, "Arquivo", lambda *a, **k: pytest.fail("abriu os dados"))
    monkeypatch.setattr(unidades, "Arquivo", lambda *a, **k: pytest.fail("abriu os dados"))
    dados = tmp_path / "nao-existe"
    assert getattr(experimento, modo)(dados, raiz=pronta[1], doenca="chikungunya") == 6
    assert capsys.readouterr().out == "não há modelo treinado para chikungunya\n" and not dados.exists()


def test_doenca_pela_linha_de_comando(tmp_path, capsys):
    assert experimento.principal(["lote", "--doenca", "chikungunya", "--dados", str(tmp_path / "x")]) == 6
    assert not (tmp_path / "x").exists()


def test_piloto_nao_grava_nada(pronta, tmp_path, capsys):
    dados, raiz = copiar(pronta, tmp_path)
    (raiz / "modelos.toml").write_bytes((raiz / "modelos.toml").read_bytes() + b"# sem commit\n")
    antes = sorted(dados.rglob("*"))
    assert experimento.piloto(dados, 2, raiz=raiz, temporadas=[DISPUTADA, "2026-27"],
                              agora=datetime(2027, 1, 1, 10)) == 0
    assert sorted(dados.rglob("*")) == antes
    saida = capsys.readouterr().out
    assert "wis" not in saida.lower() and "quanti" not in saida.lower()
    for trecho in ("LightGBM", "AutoARIMA", "soma", "mesma configuração", "diferente em cada uma",
                   "a cada 8 semanas", "a cada 13 semanas", "selecao.json", "2027-01-01"):
        assert trecho in saida


def test_piloto_mede_a_temporada_mais_recente_e_soma_as_calibracoes(pronta, tmp_path, monkeypatch, capsys):
    dados, raiz = copiar(pronta, tmp_path)
    medidas = []

    def cronometrar(u, *args):
        medidas.append(u.temporada)
        return 2 * 36.0, 0.5  # 36 s por unidade entregue, com 2 processos

    def calibracao(temporada, *args):
        medidas.append(temporada)
        return 36.0

    monkeypatch.setattr(unidades, "cronometrar", cronometrar)
    monkeypatch.setattr(unidades, "cronometrar_calibracao", calibracao)
    disputadas = [DISPUTADA, "2024-25", "2026-27"]
    assert experimento.piloto(dados, 2, raiz=raiz, temporadas=disputadas, agora=datetime(2027, 1, 1, 10)) == 0
    assert medidas == ["2025-26"] * 3  # disputam 2022-23, 2023-24 e 2025-26

    modelos = protocolo.carregar_modelos(raiz)
    n = len(experimento.unidades_de_disputa(modelos, disputadas))
    saida = capsys.readouterr().out.splitlines()
    no_relatorio = 2 * (len(experimento.unidades_de_teste(protocolo.carregar(raiz), modelos, {"2024-25": {
        "melhor": {m: {"modelo": m, "tamanho_ou_k": k, "clima": True, "tratamento": "central"}
                   for m, k in (("lightgbm", "pequeno"), ("autoarima", 0))},
        "escolhido": {"modelo": "lightgbm"}}})) // 2)
    assert f"calibração da disputa: {n} unidades, {experimento._horas(36 * n)}" in saida
    assert f"calibração do relatório: {no_relatorio} unidades, {experimento._horas(36 * no_relatorio)}" in saida
    primeira = next(l for l in saida if l.startswith("reajuste a cada 8 semanas, mesma"))
    unidades_ = int(re.search(r": (\d+) unidades;", primeira)[1])
    # 72 s de relógio para 2 unidades em paralelo são 36 s por unidade entregue, sem dividir de novo por processo
    assert primeira.endswith(experimento._horas(36 * unidades_ + 36 * (n + no_relatorio)))
    assert f"{experimento._horas(36 * n + 36 * n)}, por volta de" in "\n".join(saida)


def test_calibracao_do_piloto_nao_usa_previsao_dos_modelos(pronta, tmp_path, monkeypatch):
    dados, raiz = copiar(pronta, tmp_path)
    antes, vistas, original = sorted(dados.rglob("*")), [], calibrar.Calibrador.__init__

    def espiar(self, linhas, *args):
        vistas.extend(linhas)
        original(self, linhas, *args)

    monkeypatch.setattr(calibrar.Calibrador, "__init__", espiar)
    monkeypatch.setattr(unidades, "calcular", lambda *a, **k: pytest.fail("chamou os modelos"))
    assert unidades.cronometrar_calibracao("2024-25", dados, raiz) > 0
    assert sorted(dados.rglob("*")) == antes
    assert {l["temporada"] for l in vistas} == {"2023-24", "2024-25"}
    assert len({l["geocodigo"] for l in vistas}) == len(GEOS)


# --- trava de congelamento e de correção


class Queda(Exception):
    pass


def cair(*args, **opcoes):
    raise Queda


def nao_pode(*args, **opcoes):
    pytest.fail("não podia chegar aqui")


def lancar(dados, raiz, **opcoes):
    opcoes = {"executar": nao_pode, "relatar": nao_pode} | opcoes
    return experimento.lote(dados, 1, raiz=raiz, temporadas=[DISPUTADA], **opcoes)


def mudar(raiz, arquivo="modelos.toml", commit=True):
    """Acrescenta um comentário; com commit, devolve o hash."""
    with open(raiz / arquivo, "ab") as f:
        f.write(b"# mudou\n")
    if commit:
        commitar(raiz, f"muda {arquivo}")
        return git(raiz, "rev-parse", "HEAD")


def registrar(raiz, commit, commitando=True):
    with open(raiz / "correcoes.toml", "ab") as f:
        f.write(f'\n[[correcao]]\ncommit = "{commit}"\ndata = 2027-01-02\ndefeito = "teste"\n'
                f'arquivos = ["previsao/unidades.py"]\n'.encode())
    if commitando:
        commitar(raiz, "registra a correção")


def foto(pasta):
    return {str(c.relative_to(pasta)): c.read_bytes() for c in pasta.rglob("*") if c.is_file()
            and c.name != "lote.lock"}


@pytest.fixture
def armada(feito, tmp_path):
    """Cópia própria de um lote que terminou."""
    return copiar(feito[:2], tmp_path)


@pytest.mark.parametrize("estado", ["nunca_commitado", "modificado"])
def test_sem_modelos_commitado_nao_comeca(pronta, tmp_path, capsys, estado):
    dados, raiz = copiar(pronta, tmp_path)
    if estado == "modificado":
        mudar(raiz, commit=False)
    else:
        git(raiz, "checkout", "-q", "--orphan", "outro")
        git(raiz, "rm", "-q", "--cached", "modelos.toml")
        git(raiz, "commit", "-q", "-m", "sem as regras")
    assert lancar(dados, raiz) == 5
    assert "modelos.toml" in capsys.readouterr().out
    assert not (dados / "previsoes").exists()


def test_queda_depois_da_disputa_e_regra_mudada(limpa, tmp_path, capsys):
    dados, raiz = copiar(limpa[:2], tmp_path)
    pasta, chamadas = dados / "derivados/modelos", []

    def executar(lista, *resto):
        chamadas.append(lista)
        if len(chamadas) == 1:
            assert not (pasta / "primeiro-resultado.json").exists()
            return unidades.executar(lista, *resto)
        cair()

    with pytest.raises(Queda):
        lancar(dados, raiz, executar=executar, relatar=cair)
    primeiro = (pasta / "primeiro-resultado.json").read_bytes()
    assert json.loads(primeiro)["commit"] == git(raiz, "rev-parse", "HEAD")

    mudar(raiz)
    capsys.readouterr()
    assert lancar(dados, raiz) == 5
    assert "modelos.toml mudou" in capsys.readouterr().out
    assert (pasta / "primeiro-resultado.json").read_bytes() == primeiro


def test_trava_arma_antes_da_primeira_nota(limpa, tmp_path, monkeypatch):
    dados, raiz = copiar(limpa[:2], tmp_path)
    pasta = dados / "derivados/modelos"

    def disputar(*args):
        assert (pasta / "primeiro-resultado.json").exists() and not (pasta / "selecao.json").exists()
        cair()

    monkeypatch.setattr(experimento, "disputar", disputar)
    with pytest.raises(Queda):
        lancar(dados, raiz, executar=lambda *a: None)


def test_selecao_sozinha_arma_a_trava(armada, capsys):
    dados, raiz = armada
    primeiro = dados / "derivados/modelos/primeiro-resultado.json"
    antes = json.loads(primeiro.read_text(encoding="utf-8"))
    primeiro.unlink()
    mudar(raiz)
    assert lancar(dados, raiz) == 5 and "modelos.toml mudou" in capsys.readouterr().out
    depois = json.loads(primeiro.read_text(encoding="utf-8"))
    assert {c: depois[c] for c in ("commit", "sha256_modelos")} == {c: antes[c] for c in ("commit", "sha256_modelos")}


@pytest.mark.parametrize("registro", ["nenhum", "sem_commit", "sujo", "abreviado"])
def test_codigo_mudado_sem_registro_valido_nao_roda(armada, capsys, registro):
    dados, raiz = armada
    antes = foto(dados)
    commit = mudar(raiz, "previsao/unidades.py")
    if registro == "sem_commit":
        registrar(raiz, commit, commitando=False)
    elif registro == "sujo":
        registrar(raiz, commit)
        mudar(raiz, "correcoes.toml", commit=False)
    elif registro == "abreviado":
        registrar(raiz, commit[:12])
    assert lancar(dados, raiz) == 5
    assert "correcoes.toml" in capsys.readouterr().out and foto(dados) == antes


def test_head_fora_do_historico_do_primeiro_resultado(armada, capsys):
    dados, raiz = armada
    git(raiz, "checkout", "-q", "--orphan", "outro")
    git(raiz, "commit", "-q", "-m", "história nova")
    assert lancar(dados, raiz) == 5 and "não está no histórico" in capsys.readouterr().out


def test_correcao_registrada_guarda_as_saidas_antes_de_refazer(armada):
    dados, raiz = armada
    pasta, pasta_u = dados / "derivados/modelos", unidades.pasta_unidades(dados)
    velho = json.loads((pasta / "selecao.json").read_text(encoding="utf-8"))["commit"]
    antigas = {f"unidades/{c.name}": c.read_bytes() for c in pasta_u.iterdir()}
    for nome in ("selecao.json", "saidas.json", *experimento.SAIDAS):
        antigas[nome] = (pasta / nome).read_bytes()
    primeiro = (pasta / "primeiro-resultado.json").read_bytes()
    registrar(raiz, mudar(raiz, "previsao/unidades.py"))

    def executar(lista, *resto):
        assert foto(pasta / f"anterior-{velho}") == {str(Path(n)): v for n, v in antigas.items()}
        assert not list(pasta_u.iterdir()) and not (pasta / "selecao.json").exists()
        assert not any((pasta / n).exists() for n in experimento.SAIDAS)
        assert (pasta / "primeiro-resultado.json").read_bytes() == primeiro
        cair()

    with pytest.raises(Queda):
        lancar(dados, raiz, executar=executar)


def test_commit_de_documento_nao_muda_a_resposta(armada, capsys):
    dados, raiz = armada
    assert experimento.conferir(dados, raiz=raiz, temporadas=[DISPUTADA]) == 0
    antes = capsys.readouterr().out
    mudar(raiz, "LEIAME.md")
    assert experimento.conferir(dados, raiz=raiz, temporadas=[DISPUTADA]) == 0
    assert capsys.readouterr().out == antes
    assert lancar(dados, raiz, executar=unidades.executar, relatar=falso_relatar([])) == 0
    assert capsys.readouterr().out == "" and not list((dados / "derivados/modelos").glob("anterior-*"))


@pytest.mark.parametrize("falta", ["unidade", "tabela", "quantis", "outra_tabela", "selecao"])
def test_conferir_diz_o_que_falta(armada, capsys, falta):
    dados, raiz = armada
    pasta = dados / "derivados/modelos"
    if falta == "unidade":
        next(unidades.pasta_unidades(dados).glob("*.json")).unlink()
    elif falta == "outra_tabela":
        (pasta / "modelos.md").write_bytes(b"outro conteudo")
    else:
        (pasta / {"tabela": "modelos.csv", "quantis": "quantis-modelos.csv.gz", "selecao": "selecao.json"}[falta]
         ).unlink()
    assert experimento.conferir(dados, raiz=raiz, temporadas=[DISPUTADA]) == 1
    saida = capsys.readouterr().out
    esperado = {"unidade": "faltam 1 de", "tabela": "modelos.csv", "quantis": "quantis-modelos.csv.gz",
                "outra_tabela": "modelos.md", "selecao": "falta selecao.json"}[falta]
    assert esperado in saida and "wis" not in saida.lower()


def test_conferir_a_disputa(limpa, tmp_path, capsys):
    dados, raiz = copiar(limpa[:2], tmp_path)
    caminho = raiz / "modelos.toml"
    assert experimento.conferir(dados, disputa=True, raiz=raiz) == 1  # sem selecao.json

    assert lancar_disputada(dados, raiz, "2026-27") == 0
    capsys.readouterr()
    assert experimento.conferir(dados, disputa=True, raiz=raiz) == 0
    assert capsys.readouterr().out == "a escolha de 2026-27 está pronta\n"
    mudar(raiz, "previsao/unidades.py")
    assert experimento.conferir(dados, disputa=True, raiz=raiz) == 1
    caminho.write_bytes(caminho.read_bytes() + b"# sem commit\n")
    assert experimento.conferir(dados, disputa=True, raiz=raiz) == 5


def lancar_disputada(dados, raiz, temporada):
    """Um lote cuja única disputada é essa: não há unidade de teste para a da previsão real."""
    modelos = protocolo.carregar_modelos(raiz)
    melhor = {m: {"modelo": m, "tamanho_ou_k": k, "clima": False, "tratamento": "nao"}
              for m, k in (("lightgbm", "pequeno"), ("autoarima", 0))}
    with pytest.MonkeyPatch.context() as m:
        assert temporada == modelos["previsao_real"]["temporada"]
        m.setattr(experimento, "disputar",
                  lambda *a: {temporada: {"melhor": melhor, "escolhido": melhor["lightgbm"]}})
        return experimento.lote(dados, 1, raiz=raiz, temporadas=[temporada], executar=lambda *a: None,
                                relatar=falso_relatar([]))


SEGURAR = """
import os, sys, time
from previsao import experimento

with experimento._um_por_vez(sys.argv[1]):
    print(os.getpid(), flush=True)
    time.sleep(120)
"""


def test_segundo_lote_sai_sem_mexer_em_nada(armada, capsys):
    dados, raiz = armada
    registrar(raiz, mudar(raiz, "previsao/unidades.py"))  # sozinho, este lote moveria as saídas
    antes = foto(dados)
    primeiro = subprocess.Popen([sys.executable, "-c", SEGURAR, str(dados)], cwd=protocolo.RAIZ,
                                stdout=subprocess.PIPE, text=True)
    try:
        # no Windows, o python do ambiente é um lançador: quem segura a trava é o processo que se anuncia
        dono = int(primeiro.stdout.readline())
        assert lancar(dados, raiz) == 7
        assert capsys.readouterr().out == "o lote já está rodando\n" and foto(dados) == antes
    finally:
        os.kill(dono, signal.SIGTERM)
        primeiro.wait(timeout=60)
    # a trava caiu com o processo
    with pytest.raises(Queda):
        lancar(dados, raiz, executar=cair)
    assert list((dados / "derivados/modelos").glob("anterior-*"))


# --- entradas na retomada


def nova_populacao(dados):
    """Uma coleta posterior, com um valor retificado."""
    origem = next((dados / "brutos/ibge-populacao").iterdir())
    destino = origem.parent / "2027-01-04_000000"
    shutil.copytree(origem, destino)
    corpo = (destino / "populacao.json").read_bytes().replace(b'"2021": "', b'"2021": "1')
    (destino / "populacao.json").write_bytes(corpo)
    item = {"arquivo": "populacao.json", "sha256": hashlib.sha256(corpo).hexdigest()}
    (destino / "manifesto.json").write_text(json.dumps([item]), encoding="utf-8")
    return destino


def test_unidade_registra_a_populacao(feito):
    dados = feito[0]
    registro = next(unidades.pasta_unidades(dados).glob("*.json"))
    assert "ibge-populacao/2026-12-28_000000" in json.loads(registro.read_text(encoding="utf-8"))["fontes"]
    selecao = json.loads((dados / "derivados/modelos/selecao.json").read_text(encoding="utf-8"))
    assert selecao["fontes"] and all("ibge-populacao/2026-12-28_000000" in f for f in selecao["fontes"].values())


def test_copia_e_clima_novos_nao_invalidam_nada(armada, capsys):
    dados, raiz = armada
    gravar(dados / "brutos/infodengue-semanal/2027-01-05_120000", {geo: {d: 0 for d in SEMANAS} for geo in GEOS})
    clima = next((dados / "brutos/mosqlimate-clima-semanal-92").iterdir())
    shutil.copytree(clima, clima.parent / "2027-01-04_120000")
    assert experimento.conferir(dados, raiz=raiz, temporadas=[DISPUTADA]) == 0
    capsys.readouterr()
    assert lancar(dados, raiz, executar=unidades.executar, relatar=falso_relatar([])) == 0
    assert capsys.readouterr().out == ""


def test_populacao_nova_na_retomada_e_recusada(armada, capsys):
    dados, raiz = armada
    nova = nova_populacao(dados)
    antes = foto(dados)
    assert lancar(dados, raiz) == 5 and foto(dados) == antes
    saida = capsys.readouterr().out
    for trecho in ("população: gravado com 2026-12-28_000000", f"agora {nova.name}", "unidade(s)", "selecao.json"):
        assert trecho in saida
    assert "histórico:" not in saida and "clima:" not in saida
    assert experimento.conferir(dados, raiz=raiz, temporadas=[DISPUTADA]) == 1
    assert "população" in capsys.readouterr().out
    shutil.rmtree(nova)
    assert experimento.conferir(dados, raiz=raiz, temporadas=[DISPUTADA]) == 0


def test_executar_nao_mistura_entradas(pronta, tmp_path):
    dados, raiz = copiar(pronta, tmp_path)
    registro = protocolo.proveniencia_modelos(raiz)
    lista = [lgbm(), lgbm(semente=1)]

    def chega_outra():
        nova_populacao(dados)
        return registro

    # chega no meio: a unidade seguinte não é gravada
    with pytest.raises(unidades.Mudou, match="população"):
        unidades.executar(lista, dados, raiz, registro, processos=1, conferir=chega_outra)
    assert unidades.arquivos(lista[0], dados)[1].exists() and not unidades.arquivos(lista[1], dados)[1].exists()
    with pytest.raises(unidades.Mudou, match="população"):  # e a retomada também recusa
        unidades.executar(lista, dados, raiz, registro, processos=1)


def test_historico_reescrito_e_recusado(armada, capsys):
    dados, raiz = armada
    manifesto = dados / "brutos/infodengue-historico" / protocolo.carregar(raiz)["historico"] / "manifesto.json"
    manifesto.write_bytes(manifesto.read_bytes() + b" ")
    assert lancar(dados, raiz) == 5 and "histórico: gravado com" in capsys.readouterr().out


def test_relatorio_para_com_a_mesma_fonte_em_dois_conteudos(ensaio, tmp_path):
    dados, raiz = copiar(ensaio[:2], tmp_path)
    modelos = protocolo.carregar_modelos(raiz)
    selecao = json.loads((dados / "derivados/modelos/selecao.json").read_text(encoding="utf-8"))
    lista = experimento.unidades_de_teste(protocolo.carregar(raiz), modelos, selecao["temporadas"])
    registro = unidades.arquivos(lista[1], dados)[1]
    feito = json.loads(registro.read_text(encoding="utf-8"))
    chave = next(c for c in feito["fontes"] if c.startswith("ibge-populacao/"))
    for trocas, trecho in ((feito["fontes"] | {chave: "0" * 64}, "dois sha256"),
                           ({"ibge-populacao/2027-01-04_000000": "0" * 64}, "duas coletas de população")):
        registro.write_text(json.dumps(feito | {"fontes": trocas}), encoding="utf-8")
        with pytest.raises(RuntimeError, match=trecho):
            pontuar(dados, raiz)


# --- notas e quantis

REFERENCIAS = ("previsoes/retrospectiva/notas.csv.gz", "previsoes/retrospectiva/quantis.csv.gz",
               "derivados/avaliacao/passado.csv", "derivados/avaliacao/passado.md",
               "derivados/avaliacao/passado.json")


def sha256_de(dados, nomes):
    return {n: hashlib.sha256((dados / n).read_bytes()).hexdigest() for n in nomes}


def ler_gz(caminho):
    with gzip.open(caminho, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# a temporada do ensaio tem 53 semanas e um buraco no histórico do Rio, duas semanas depois do Natal
ENSAIO = "2025-26"
BURACO = date(2025, 12, 21)  # domingo da semana sem linha
SE_53 = date(2026, 1, 3)  # sábado da SE 53 de 2025


@pytest.fixture(scope="module")
def ensaio(tmp_path_factory):
    """avaliar.passado e depois o lote inteiro, com duas sementes e uma temporada de teste."""
    dados, raiz = preparar(tmp_path_factory.mktemp("ensaio"), faltando=[BURACO])
    for nome, antes, depois in (("protocolo.toml", r"(?m)^sementes = .*$", "sementes = [0, 1]"),
                                ("modelos.toml", r"(?m)^minimo = .*$", "minimo = 5")):
        (raiz / nome).write_text(re.sub(antes, depois, (raiz / nome).read_text(encoding="utf-8")), encoding="utf-8")
    commitar(raiz, "regras do ensaio")
    assert avaliar.passado(dados, temporadas=[ENSAIO], processos=1, raiz=raiz) == 0
    antes = sha256_de(dados, REFERENCIAS)
    # o relatório do lote é trocado pelo de mentira; o de verdade é chamado pelos testes
    assert experimento.lote(dados, 4, raiz=raiz, temporadas=[ENSAIO], relatar=falso_relatar([])) == 0
    return dados, raiz, antes


def pontuar(dados, raiz):
    return relatorio_modelos.pontuar(dados, raiz, protocolo.proveniencia_modelos(raiz))


@pytest.fixture(scope="module")
def pontuado(ensaio, tmp_path_factory):
    dados, raiz = copiar(ensaio[:2], tmp_path_factory.mktemp("pontuado"))
    pontuar(dados, raiz)
    return dados, raiz


def test_caso_das_referencias_sem_previsao_para(ensaio, tmp_path):
    dados, raiz = copiar(ensaio[:2], tmp_path)
    saidas = [f"derivados/modelos/{n}" for n in ("notas-modelos.csv.gz", "quantis-modelos.csv.gz",
                                                 "erros-usados.csv")]
    antes = sha256_de(dados, saidas)
    with gzip.open(dados / REFERENCIAS[0], "at", encoding="utf-8", newline="") as f:
        f.write(f"ultima_semana,central,0,{RIO},{ENSAIO},2030-01-05,1,1,1,1,1\n")
    with pytest.raises(RuntimeError, match="sem previsão"):
        pontuar(dados, raiz)
    assert sha256_de(dados, saidas) == antes


def test_passado_de_outro_protocolo_para(ensaio, tmp_path):
    dados, raiz = copiar(ensaio[:2], tmp_path)
    caminho = dados / "derivados/avaliacao/passado.json"
    feito = json.loads(caminho.read_text(encoding="utf-8"))
    feito["proveniencia"]["sha256_protocolo"] = "0" * 64
    caminho.write_text(json.dumps(feito), encoding="utf-8")
    with pytest.raises(RuntimeError, match="protocolo"):
        pontuar(dados, raiz)


def test_quantis_uma_linha_por_nota_e_o_wis_confere(pontuado):
    dados, raiz = pontuado
    pasta = dados / "derivados/modelos"
    notas, quantis = ler_gz(pasta / "notas-modelos.csv.gz"), ler_gz(pasta / "quantis-modelos.csv.gz")
    chaves = ("modelo", "config", "cenario", "semente", "geocodigo", "temporada", "h", "sabado_alvo")
    assert len(notas) == len({tuple(n[c] for c in chaves) for n in notas}) == len(quantis) > 0
    assert [[n[c] for c in chaves] for n in notas] == [[q[c] for c in chaves] for q in quantis]
    assert {n["temporada"] for n in notas} == {ENSAIO}
    assert {n["modelo"] for n in notas} == {"lightgbm", "autoarima"}

    a, mudou = Arquivo(dados, raiz=raiz), False
    for n, linha in zip(notas, quantis):
        brutos = [float(linha[f"q{nivel}"]) for nivel in protocolo.NIVEIS]
        calibrados = [float(linha[f"cal_q{nivel}"]) for nivel in protocolo.NIVEIS]
        for q in (brutos, calibrados):
            assert q[0] >= 0 and q == sorted(q)
        mudou = mudou or brutos != calibrados
        y = a.total(int(n["geocodigo"]), date.fromisoformat(n["sabado_alvo"]) - experimento.SEIS)
        assert float(n["wis"]) == round(metricas.wis(calibrados, y), 6)
        assert float(n["wis_log"]) == round(metricas.wis_log(calibrados, y), 6)
    assert mudou

    # os mesmos casos das referências, rodada por rodada
    casos = lambda linhas: {(l["cenario"], l["semente"], l["geocodigo"], l["sabado_alvo"], l["h"]) for l in linhas}
    referencias = casos(ler_gz(dados / REFERENCIAS[0]))
    assert casos(notas) <= referencias
    assert {c[:2] for c in casos(notas)} == {c[:2] for c in referencias}

    erros = list(csv.DictReader((pasta / "erros-usados.csv").read_text(encoding="utf-8").splitlines()))
    assert erros and set(erros[0]) == {"unidade", "data", "primeira", "ultima", "h", "faixa", "erros"}
    assert all(e["ultima"] < e["data"] for e in erros if e["ultima"])


# --- tabelas e ensaio de ponta a ponta

M = ["WIS em log", "WIS em casos", "WIS relativo em log", "WIS relativo em casos", "cobertura 50% (%)",
     "cobertura 90% (%)"]
C = ["cobertura 50% antes", "cobertura 50% depois", "cobertura 90% antes", "cobertura 90% depois",
     "largura 90% antes", "largura 90% depois"]


@pytest.mark.parametrize("pares, esperado", [
    ([(1, 2), (1, 2), (1, 2)], "ajuda"),
    ([(1, 2), (1, 2), (3, 2)], "inconclusivo"),
    ([(1, 2), (3, 2), (3, 2)], "inconclusivo"),
    ([(3, 2), (3, 2), (3, 2)], "não ajudou"),
    ([(2, 2), (2, 2), (2, 2)], "não ajudou"),  # empate não é queda
    ([(1, 2), (1, 2), (2, 2)], "inconclusivo"),
])
def test_veredito(pares, esperado):
    assert relatorio_modelos.veredito(pares) == esperado


def test_limite_otimista_fora_da_disputa_e_do_veredito(ensaio, tmp_path):
    dados, raiz = copiar(ensaio[:2], tmp_path)
    r = pontuar(dados, raiz)
    modelos = r["regras"]
    assert {c["tratamento"] for c in experimento.candidatos(modelos)} == {"nao", "central"}

    def quais(somas):
        return relatorio_modelos.vereditos(somas, r["escolhas"], modelos, "central", [1, 2, 3, 4])

    antes = quais(r["somas"])
    assert [(v["fator"], v["modelo"]) for v in antes] == [
        ("atraso", "LightGBM"), ("atraso", "AutoARIMA"), ("clima", "LightGBM"), ("clima", "AutoARIMA")]
    otimistas = [k for k in r["somas"] if isinstance(k[0], Unidade) and k[0].tratamento == "otimista"]
    assert otimistas
    for chave in otimistas:
        r["somas"][chave] = [v * 1000 for v in r["somas"][chave]]
    assert quais(r["somas"]) == antes

    por_escolhido = modelos | {"veredito": {"por": "escolhido"}}
    assert [v["modelo"] for v in relatorio_modelos.vereditos(
        r["somas"], r["escolhas"], por_escolhido, "central", [1, 2, 3, 4])] == ["modelo escolhido"] * 2


@pytest.fixture(scope="module")
def completo(ensaio, tmp_path_factory):
    """O lote com o relatório de verdade, sobre as unidades já prontas do ensaio."""
    dados, raiz = copiar(ensaio[:2], tmp_path_factory.mktemp("completo"))
    assert experimento.lote(dados, 1, raiz=raiz, temporadas=[ENSAIO]) == 0
    return dados, raiz, ensaio[2]


def test_ensaio_gera_tudo_e_nao_toca_nas_referencias(completo, capsys):
    dados, raiz, antes = completo
    assert all((dados / "derivados/modelos" / n).is_file() for n in experimento.SAIDAS)
    assert sha256_de(dados, REFERENCIAS) == antes
    assert experimento.conferir(dados, raiz=raiz, temporadas=[ENSAIO]) == 0

    # com as mesmas sementes, as referências saem aqui com os números de passado.csv
    def ler(caminho):
        return list(csv.DictReader((dados / caminho).read_text(encoding="utf-8").splitlines()))

    chaves = ("referencia", "h", "temporada", "cenario", "capital")
    passado = {tuple(l[c] for c in chaves): l for l in ler("derivados/avaliacao/passado.csv")}
    tabelas = [l for l in ler("derivados/modelos/modelos.csv") if l["secao"] == "2" and "(" not in l["quem"]
               and l["quem"] not in experimento.MODELOS]
    assert len(tabelas) == len(passado) > 0
    for l in tabelas:
        oficial = passado[tuple(l["quem" if c == "referencia" else c] for c in chaves)]
        for metrica in ("wis_log", "wis", "rel_log", "rel", "cobre50", "cobre90"):
            assert float(l[metrica]) == pytest.approx(float(oficial[metrica]), abs=2e-6)


@pytest.mark.parametrize("estrago, trecho", [
    ("sem_passado", "passado.json"), ("passado_ilegivel", "passado.json"), ("outro_protocolo", "outro protocolo"),
    ("sem_notas", "notas.csv.gz"), ("correcao_incompleta", "correção 1: falta data, arquivos")])
def test_o_que_o_relatorio_le_e_conferido_antes_da_primeira_unidade(ensaio, tmp_path, capsys, estrago, trecho):
    dados, raiz = copiar(ensaio[:2], tmp_path)
    passado = dados / "derivados/avaliacao/passado.json"
    if estrago == "sem_passado":
        passado.unlink()
    elif estrago == "passado_ilegivel":
        passado.write_bytes(b"{}")
    elif estrago == "outro_protocolo":
        passado.write_text(json.dumps({"proveniencia": {"sha256_protocolo": "0" * 64}}), encoding="utf-8")
    elif estrago == "sem_notas":
        (dados / REFERENCIAS[0]).unlink()
    else:
        with open(raiz / "correcoes.toml", "ab") as f:
            f.write(b'\n[[correcao]]\ncommit = "abc"\ndefeito = "teste"\n')
        commitar(raiz, "registro incompleto")
    antes = foto(dados)
    # sem relatar trocado: é o relatório de verdade que será chamado
    assert lancar(dados, raiz, relatar=None) == 5
    assert trecho in capsys.readouterr().out and foto(dados) == antes


def cabecalhos(texto):
    """{número da seção: [cabeçalho de cada tabela, na ordem]}."""
    saida, secao = {}, None
    linhas = texto.splitlines()
    for i, linha in enumerate(linhas):
        if achou := re.match(r"## (\d(?:\.\d)?)\. ", linha):
            secao = achou[1]
            saida[secao] = []
        elif secao and linha.startswith("| --- "):
            saida[secao].append([c.strip() for c in linhas[i - 1].strip("| ").split("|")])
    return saida


def test_ensaio_atravessa_a_se_53_e_a_semana_sem_linha(completo):
    dados = completo[0]
    notas = ler_gz(dados / "derivados/modelos/notas-modelos.csv.gz")
    for geo in GEOS:
        alvos = {n["sabado_alvo"] for n in notas if n["geocodigo"] == str(geo)}
        assert str(SE_53) in alvos
        # sem total não há nota, e só o Rio tem o buraco
        assert (str(BURACO + experimento.SEIS) in alvos) == (geo != RIO)
    assert {n["sabado_alvo"] for n in notas if n["modelo"] == "autoarima"} == {
        n["sabado_alvo"] for n in notas if n["modelo"] == "lightgbm"}
    assert len(unidades.datas([ENSAIO], [1])) == 53


def test_cada_secao_tem_as_colunas_de_metrica(completo):
    texto = (completo[0] / "derivados/modelos/modelos.md").read_text(encoding="utf-8")
    tabelas = cabecalhos(texto)
    assert list(tabelas) == ["1", "2", "3", "4", "5", "5.1", "6", "7"]
    principal_ = ["temporada", "h", "modelo ou referência", "cenário", *M]
    assert tabelas["1"] == tabelas["2"] == [principal_, principal_]  # com e sem a capital
    atraso = ["temporada", "h", "modelo", "tratamento", "cenário", *M]
    assert tabelas["3"][:2] == [atraso, atraso]
    assert tabelas["3"][2] == ["modelo", "temporada", "WIS em log com tratamento", "WIS em log sem tratamento",
                               "caiu"]
    clima = ["temporada", "h", "modelo", "clima", "cenário", *M]
    assert tabelas["4"][:2] == [clima, clima]
    cobertura = ["temporada", "h", "modelo", "cenário", *C]
    assert tabelas["5"] == [cobertura, cobertura]
    nivel = ["temporada", "h", "modelo", "nível recente", *C]
    assert tabelas["5.1"] == [nivel, nivel]

    assert "limite otimista" in texto and "acerta a curva usada na simulação" in texto
    assert "revisado (otimista)" in texto and "**" in texto and "—" not in texto
    assert "Correções de defeito depois do primeiro resultado: nenhuma." in texto
    # a reserva usa a série tratada: com tratamento ela não repete o que foi visto
    assert "repete o valor da última semana presente (já corrigido do atraso, nas versões com tratamento)" in texto
    assert "último valor visto" not in texto
