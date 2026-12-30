"""Previsão real do modelo escolhido, com dado sintético. Nada aqui é dado real."""
import csv
import hashlib
import json
import os
import subprocess
import sys
from datetime import date, datetime

import pytest
from sintetico import GEOS, montar
from test_experimento import copiar, preparar
from test_protocolo import commitar

pytest.importorskip("lightgbm")

from previsao import arquivo, calibrar, prever, prever_modelo, protocolo, unidades
from previsao.arquivo import Arquivo
from previsao.unidades import Unidade

T = date(2027, 1, 5)  # primeira terça do teste real
TERCA = datetime(2027, 1, 5, 14, 0)
TEMPORADA = "2026-27"
LGBM = {"modelo": "lightgbm", "tamanho_ou_k": "pequeno", "clima": False, "tratamento": "central"}
ARIMA = {"modelo": "autoarima", "tamanho_ou_k": 0, "clima": False, "tratamento": "central"}


def baixar_minimo(raiz):
    """Com três municípios não há 200 erros por grupo: baixa o mínimo para a calibração agir."""
    caminho = raiz / "modelos.toml"
    texto = caminho.read_text(encoding="utf-8")
    assert "\nminimo = 200\n" in texto
    caminho.write_text(texto.replace("\nminimo = 200\n", "\nminimo = 20\n"), encoding="utf-8")


@pytest.fixture(scope="module")
def pronta(tmp_path_factory):
    dados, raiz = preparar(tmp_path_factory.mktemp("pronta"), com_copia=True, t=T)
    baixar_minimo(raiz)
    commitar(raiz, "calibração")
    return dados, raiz


@pytest.fixture
def base(pronta, tmp_path):
    return copiar(pronta, tmp_path)


def congelar(dados, raiz, escolhido=LGBM, **trocas):
    """selecao.json sintética, feita com o código e as regras da raiz."""
    registro = protocolo.proveniencia_modelos(raiz)
    selecao = {c: registro[c] for c in ("sha256_modelos", "sha256_vigiados")}
    selecao |= {"temporadas": {TEMPORADA: {"escolhido": escolhido}}} | trocas
    caminho = dados / "derivados/modelos/selecao.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(selecao), encoding="utf-8")
    return caminho


def rodar(dados, raiz, agora=TERCA, **opcoes):
    return prever_modelo.rodar(dados, agora=agora, raiz=raiz, **opcoes)


def pasta_do_modelo(dados):
    return dados / "previsoes/tempo-real-modelo"


def conteudo(pasta):
    return {p.name: p.read_bytes() for p in pasta.iterdir()}


def sentinela(dados):
    """Previsão das referências já gravada, que o modelo não pode tocar."""
    pasta = dados / "previsoes/tempo-real"
    pasta.mkdir(parents=True)
    (pasta / "2027-01-02.csv").write_bytes(b"das referencias")
    return pasta


def esperado(dados, raiz, config):
    """(calibradas, brutas) das linhas de T, refeitas só com unidades e calibrar."""
    regras = protocolo.carregar_modelos(raiz)
    passadas = []
    for temporada in ("2025-26", TEMPORADA):
        unidades.esquecer()
        u = Unidade(**config, cenario="central", semente=0, temporada=temporada)
        passadas += unidades.calcular(u, dados, raiz, ate=T)["linhas"]
    unidades.esquecer()
    brutas = [l for l in passadas if l["sabado_ref"] == date(2027, 1, 2)]
    calibradas, _ = calibrar.calibrar(passadas, brutas, Arquivo(dados, raiz=raiz), T, regras)
    return calibradas, brutas


@pytest.mark.parametrize("config", [LGBM, ARIMA], ids=["lightgbm", "autoarima"])
def test_grava_o_escolhido_calibrado_uma_vez(base, config):
    dados, raiz = base
    selecao = congelar(dados, raiz, config)
    referencias = sentinela(dados)
    assert rodar(dados, raiz) == 0
    pasta = pasta_do_modelo(dados)
    assert sorted(conteudo(pasta)) == ["2027-01-02.csv", "2027-01-02.json", "prever.lock"]
    assert conteudo(referencias) == {"2027-01-02.csv": b"das referencias"}

    texto = (pasta / "2027-01-02.csv").read_bytes()
    assert b"\r" not in texto and texto.decode().splitlines()[0] == ",".join(prever.COLUNAS)
    linhas = list(csv.DictReader(texto.decode().splitlines()))
    assert {(l["sabado_ref"], l["as_of"], l["referencia"]) for l in linhas} == {
        ("2027-01-02", "2027-01-05", config["modelo"])}
    assert sorted((int(l["geocodigo"]), int(l["h"])) for l in linhas) == sorted((g, h) for g in GEOS
                                                                              for h in (1, 2, 3, 4))
    calibradas, brutas = esperado(dados, raiz, config)
    quantis = {(int(l["geocodigo"]), int(l["h"])): [float(l[c]) for c in unidades.QUANTIS] for l in linhas}
    assert quantis == {(l["geocodigo"], l["h"]): l["quantis"] for l in calibradas}
    assert quantis != {(l["geocodigo"], l["h"]): l["quantis"] for l in brutas}  # a calibração agiu
    assert all(float(l["ponto"]) == float(l["q0.5"]) for l in linhas)

    registro = json.loads((pasta / "2027-01-02.json").read_text(encoding="utf-8"))
    assert registro["sha256"] == hashlib.sha256(texto).hexdigest()
    assert registro["selecao_sha256"] == hashlib.sha256(selecao.read_bytes()).hexdigest()
    assert registro["unidade"] == config | {"cenario": "central", "semente": 0, "temporada": TEMPORADA}
    assert registro["proveniencia"] == protocolo.proveniencia_modelos(raiz)
    assert {"infodengue-semanal/2027-01-05_120000", "ibge-populacao/2026-12-28_000000"} <= set(registro["fontes"])
    assert registro["gravado_em"].startswith("2027-01-05")

    antes = conteudo(pasta)
    assert rodar(dados, raiz) == 0 and conteudo(pasta) == antes


def test_o_que_e_posterior_a_data_nao_muda_a_previsao(tmp_path):
    saidas = []
    for nome, envenenado in (("limpo", False), ("envenenado", True)):
        dados, raiz = montar(tmp_path / nome, com_copia=True, t=T, envenenado=envenenado)
        baixar_minimo(raiz)
        selecao = dados / "derivados/modelos/selecao.json"
        selecao.parent.mkdir(parents=True)
        registro = {"sha256_modelos": "a", "sha256_vigiados": "b"}
        selecao.write_text(json.dumps(registro | {"temporadas": {TEMPORADA: {"escolhido": LGBM}}}), encoding="utf-8")
        assert rodar(dados, raiz, proveniencia=lambda registro=registro: registro) == 0
        saidas.append((pasta_do_modelo(dados) / "2027-01-02.csv").read_bytes())
    assert saidas[0] == saidas[1]


@pytest.mark.parametrize("estrago", ["sem_selecao", "ilegivel", "sem_2026_27", "outras_regras", "outro_codigo"])
@pytest.mark.parametrize("ensaio", [False, True])
def test_sem_modelo_congelado_nao_ha_csv_e_fora_do_ensaio_fica_a_tentativa(base, estrago, ensaio):
    dados, raiz = base
    if estrago != "sem_selecao":
        trocas = {"sem_2026_27": {"temporadas": {"2025-26": {"escolhido": LGBM}}},
                  "outras_regras": {"sha256_modelos": "0" * 64},
                  "outro_codigo": {"sha256_vigiados": "0" * 64}}.get(estrago, {})
        caminho = congelar(dados, raiz, **trocas)
        if estrago == "ilegivel":
            caminho.write_bytes(b"{")
    assert rodar(dados, raiz, ensaio=ensaio) == 7
    if ensaio:
        assert not (dados / "previsoes").exists()
    else:
        tentativa_registrada(dados, "não há modelo congelado para 2026-27")


def tentativa_registrada(dados, trecho):
    pasta = pasta_do_modelo(dados)
    assert list(conteudo(pasta)) == ["tentativas.jsonl"]
    linha = json.loads((pasta / "tentativas.jsonl").read_text(encoding="utf-8"))
    assert trecho in linha["motivo"] and linha["data"]


def test_depois_da_temporada_escolhida_nao_ha_csv(base, capsys):
    dados, raiz = base
    congelar(dados, raiz)
    assert rodar(dados, raiz, datetime(2027, 11, 2, 14, 0)) == 7
    assert TEMPORADA in capsys.readouterr().out
    tentativa_registrada(dados, "nenhum alvo é de 2026-27")


def test_doenca_sem_modelo(base, capsys):
    dados, raiz = base
    congelar(dados, raiz)
    assert rodar(dados, raiz, doenca="chikungunya") == 6
    assert "não há modelo treinado para chikungunya" in capsys.readouterr().out
    assert not (dados / "previsoes").exists()


@pytest.mark.parametrize("agora", [datetime(2027, 1, 6, 14, 0), datetime(2026, 12, 29, 14, 0)])
def test_outro_dia_ou_antes_da_primeira_terca_nao_grava(base, agora):
    dados, raiz = base
    congelar(dados, raiz)
    assert rodar(dados, raiz, agora) == 4 and not (dados / "previsoes").exists()


def test_sem_copia_de_hoje_registra_a_tentativa(base):
    dados, raiz = base
    congelar(dados, raiz)
    copias = dados / "brutos/infodengue-semanal"
    os.replace(copias / "2027-01-05_120000", copias / "2027-01-04_120000")
    assert rodar(dados, raiz) == 3
    assert list(conteudo(pasta_do_modelo(dados))) == ["tentativas.jsonl"]


@pytest.mark.parametrize("sujo", ["previsao/unidades.py", "previsao/prever.py"],
                         ids=["vigiado_dos_modelos", "fora_da_lista_dos_modelos"])
def test_codigo_sem_commit_nao_grava(base, sujo):
    dados, raiz = base
    congelar(dados, raiz)
    (raiz / sujo).write_bytes(b"X = 2\n")
    assert rodar(dados, raiz) == 5
    assert list(conteudo(pasta_do_modelo(dados))) == ["tentativas.jsonl"]


@pytest.mark.parametrize("onde", ["no_calculo", "na_publicacao"])
def test_falha_no_meio_registra_e_nao_toca_nas_referencias(base, monkeypatch, onde):
    dados, raiz = base
    congelar(dados, raiz)
    referencias = sentinela(dados)

    def quebra(*args, **opcoes):
        raise OSError("disco cheio")

    if onde == "no_calculo":
        monkeypatch.setattr(unidades, "calcular", quebra)
    else:
        monkeypatch.setattr(prever.os, "link", quebra)
    with pytest.raises(OSError, match="disco cheio"):
        rodar(dados, raiz)
    pasta = pasta_do_modelo(dados)
    assert not list(pasta.glob("*.csv")) and not list(pasta.glob("*.tmp"))
    linha = json.loads((pasta / "tentativas.jsonl").read_text(encoding="utf-8"))
    assert linha["data"].startswith("2027-01-05") and "disco cheio" in linha["motivo"]
    assert conteudo(referencias) == {"2027-01-02.csv": b"das referencias"}


def test_csv_sem_json_nao_e_tocado(base):
    dados, raiz = base
    pasta = pasta_do_modelo(dados)
    pasta.mkdir(parents=True)
    (pasta / "2027-01-02.csv").write_bytes(b"anterior")
    assert rodar(dados, raiz) == 1
    assert conteudo(pasta) == {"2027-01-02.csv": b"anterior"}


def test_ensaio_roda_fora_da_terca_e_nao_deixa_nada(base, capsys):
    dados, raiz = base
    congelar(dados, raiz)
    assert rodar(dados, raiz, datetime(2027, 1, 8, 9, 0), ensaio=True) == 0
    assert list((dados / "previsoes").iterdir()) == []
    saida = capsys.readouterr().out.strip()
    assert saida.startswith("ensaio: 12 linhas") and len(saida.splitlines()) == 1


@pytest.mark.parametrize("argv", [["2027-01-05"], ["--data", "2027-01-05"]])
def test_linha_de_comando_nao_aceita_data(argv):
    with pytest.raises(SystemExit) as erro:
        prever_modelo.principal(argv)
    assert erro.value.code == 2


def test_importar_nao_carrega_os_modelos():
    codigo = ("import previsao.prever_modelo, sys; "
              "assert not {'lightgbm', 'statsforecast', 'numpy'} & set(sys.modules)")
    assert subprocess.run([sys.executable, "-c", codigo], cwd=arquivo.RAIZ, check=False).returncode == 0
