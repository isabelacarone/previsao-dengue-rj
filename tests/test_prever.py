import csv
import hashlib
import json
import os
import subprocess
import sys
import threading
from datetime import date, datetime

import pytest
from test_referencias import (
    ANGRA,
    MUNICIPIOS,
    RIO,
    SEMANAS,
    TOTAIS,
    ZEROS,
    copia,
    historico,
)

from previsao import arquivo, prever

TERCA = datetime(2027, 1, 5, 14, 0)  # primeira terça do teste real
REGISTRO = {"commit_codigo": "a" * 40, "commits_protocolo": [], "sha256_protocolo": "b" * 64, "python": "3"}
COLUNAS = ("sabado_ref,as_of,referencia,geocodigo,h,sabado_alvo,ponto,"
           "q0.025,q0.05,q0.1,q0.25,q0.5,q0.75,q0.9,q0.95,q0.975")


@pytest.fixture
def dados(tmp_path):
    # Rio e Angra com histórico longo; os outros 90 com uma semana só, para a rodada ser rápida
    series = {geo: {SEMANAS[-1]: 0} for geo in MUNICIPIOS} | {RIO: TOTAIS, ANGRA: ZEROS}
    return historico(tmp_path / "dados", series)


def rodar(dados, agora=TERCA, **opcoes):
    return prever.rodar(dados, agora=agora, **({"proveniencia": lambda: REGISTRO} | opcoes))


def tempo_real(dados):
    return dados / "previsoes/tempo-real"


def conteudo(pasta):
    return {p.name: p.read_bytes() for p in pasta.iterdir()}


def sujo():
    raise RuntimeError("há mudança não commitada")


def test_grava_uma_vez_com_a_copia_do_dia_e_o_registro(dados):
    copia(dados, "2027-01-05_120000", TOTAIS)
    assert rodar(dados) == 0
    pasta = tempo_real(dados)
    assert sorted(conteudo(pasta)) == ["2027-01-02.csv", "2027-01-02.json", "prever.lock"]
    texto = (pasta / "2027-01-02.csv").read_bytes()
    assert b"\r" not in texto and texto.decode().splitlines()[0] == COLUNAS
    linhas = list(csv.DictReader(texto.decode().splitlines()))
    assert {(l["sabado_ref"], l["as_of"]) for l in linhas} == {("2027-01-02", "2027-01-05")}
    assert {int(l["geocodigo"]) for l in linhas} >= {RIO, ANGRA}
    registro = json.loads((pasta / "2027-01-02.json").read_text(encoding="utf-8"))
    assert registro["proveniencia"] == REGISTRO and registro["sha256"] == hashlib.sha256(texto).hexdigest()
    assert "infodengue-semanal/2027-01-05_120000" in registro["fontes"] and registro["gravado_em"].startswith("2027-01-05")

    antes = conteudo(pasta)
    copia(dados, "2027-01-05_130000", dict.fromkeys(SEMANAS, 5))
    assert rodar(dados) == 0 and conteudo(pasta) == antes


def test_registro_lista_as_copias_antigas_lidas(dados):
    copia(dados, "2027-01-05_120000", TOTAIS)
    copia(dados, "2027-05-04_120000", TOTAIS)
    assert rodar(dados, datetime(2027, 5, 4, 14, 0)) == 0
    registro = json.loads((tempo_real(dados) / "2027-05-01.json").read_text(encoding="utf-8"))
    assert {"infodengue-semanal/2027-01-05_120000", "infodengue-semanal/2027-05-04_120000"} <= set(registro["fontes"])


def test_nunca_sobrescreve_um_csv_que_ja_existe(dados):
    copia(dados, "2027-01-05_120000", TOTAIS)
    pasta = tempo_real(dados)
    pasta.mkdir(parents=True)
    (pasta / "2027-01-02.csv").write_bytes(b"anterior")
    assert rodar(dados) == 1  # CSV sem .json: avisa e não mexe
    assert conteudo(pasta) == {"2027-01-02.csv": b"anterior"}


def test_csv_criado_durante_a_rodada_nao_e_trocado(dados, monkeypatch):
    copia(dados, "2027-01-05_120000", TOTAIS)
    ligar = os.link

    def outra_rodada_primeiro(origem, destino):
        destino.write_bytes(b"da outra rodada")
        ligar(origem, destino)

    monkeypatch.setattr(prever.os, "link", outra_rodada_primeiro)
    assert rodar(dados) == 0
    assert conteudo(tempo_real(dados))["2027-01-02.csv"] == b"da outra rodada"


@pytest.mark.parametrize("copias", [[], ["2027-01-04_120000"]])
def test_sem_copia_de_hoje_registra_a_tentativa(dados, copias):
    for nome in copias:
        copia(dados, nome, TOTAIS)
    assert rodar(dados) == 3
    assert list(conteudo(tempo_real(dados))) == ["tentativas.jsonl"]
    linha = json.loads((tempo_real(dados) / "tentativas.jsonl").read_text(encoding="utf-8"))
    assert linha["data"].startswith("2027-01-05") and "cópia" in linha["motivo"]


def test_erro_na_leitura_registra_a_tentativa_e_nao_grava(dados):
    pasta = copia(dados, "2027-01-05_120000", TOTAIS)
    (pasta / f"dengue_{MUNICIPIOS[RIO]}_{RIO}.csv").write_bytes(b"alterado")
    with pytest.raises(ValueError, match="manifesto"):
        rodar(dados)
    assert list(conteudo(tempo_real(dados))) == ["tentativas.jsonl"]


@pytest.mark.parametrize("agora", [datetime(2027, 1, 6, 14, 0), datetime(2026, 12, 29, 14, 0)])
def test_outro_dia_ou_antes_da_primeira_terca_nao_grava(dados, agora):
    copia(dados, f"{agora.date()}_120000", TOTAIS)
    assert rodar(dados, agora) == 4 and not (dados / "previsoes").exists()


@pytest.mark.parametrize("ensaio", [False, True])
def test_arvore_suja_nao_grava(dados, ensaio):
    copia(dados, "2027-01-05_120000", TOTAIS)
    assert rodar(dados, ensaio=ensaio, proveniencia=sujo) == 5
    assert not (dados / "previsoes").exists()


def test_ensaio_percorre_a_gravacao_e_nao_deixa_nada(dados, monkeypatch, capsys):
    copia(dados, "2026-12-29_120000", TOTAIS)
    passos, ligar, trocar, fontes = [], os.link, os.replace, arquivo.Arquivo.fontes

    def link(origem, destino):
        passos.append(("link", destino.parent.parent.name, destino.suffix))
        ligar(origem, destino)

    def replace(origem, destino):
        passos.append(("replace", destino.parent.parent.name, destino.suffix))
        trocar(origem, destino)

    monkeypatch.setattr(prever.os, "link", link)
    monkeypatch.setattr(prever.os, "replace", replace)
    monkeypatch.setattr(arquivo.Arquivo, "fontes", lambda self, t: (passos.append("fontes"), fontes(self, t))[1])
    sexta = datetime(2027, 1, 1, 9, 0)
    assert rodar(dados, sexta, ensaio=True, proveniencia=lambda: (passos.append("registro"), REGISTRO)[1]) == 0
    assert passos == ["registro", "fontes", ("replace", "previsoes", ".json"), ("link", "previsoes", ".csv")]
    assert list((dados / "previsoes").iterdir()) == []
    saida = capsys.readouterr().out.strip()
    assert saida.startswith("ensaio: ") and "linhas" in saida and len(saida.splitlines()) == 1


def test_ensaio_sem_copia_nenhuma(dados):
    assert rodar(dados, ensaio=True) == 3 and not (dados / "previsoes").exists()


@pytest.mark.parametrize("falha", [1, 2], ids=["no_json", "no_csv"])
def test_gravacao_interrompida_nao_publica_e_a_rodada_seguinte_completa(dados, monkeypatch, falha):
    copia(dados, "2027-01-05_120000", TOTAIS)
    chamadas, sincronizar = [], os.fsync

    def disco_cheio(descritor):
        chamadas.append(descritor)
        if len(chamadas) == falha:
            raise OSError("disco cheio")
        sincronizar(descritor)

    monkeypatch.setattr(prever.os, "fsync", disco_cheio)
    with pytest.raises(OSError, match="disco cheio"):
        rodar(dados)
    pasta = tempo_real(dados)
    assert not list(pasta.glob("*.csv")) and not list(pasta.glob("*.json")) and not list(pasta.glob("*.tmp"))
    monkeypatch.setattr(prever.os, "fsync", sincronizar)
    assert rodar(dados) == 0 and prever.conferir(dados, date(2027, 1, 6)) == 0


def test_json_sem_csv_e_substituido_na_mesma_terca(dados):
    copia(dados, "2027-01-05_120000", TOTAIS)
    pasta = tempo_real(dados)
    pasta.mkdir(parents=True)
    (pasta / "2027-01-02.json").write_bytes(b'{"sha')
    assert rodar(dados) == 0 and prever.conferir(dados, date(2027, 1, 6)) == 0


def test_json_so_e_publicado_antes_do_csv(dados, monkeypatch):
    copia(dados, "2027-01-05_120000", TOTAIS)

    def queda(origem, destino):
        raise KeyboardInterrupt

    monkeypatch.setattr(prever.os, "link", queda)
    with pytest.raises(KeyboardInterrupt):
        rodar(dados)
    pasta = tempo_real(dados)
    assert not list(pasta.glob("*.csv"))
    assert json.loads((pasta / "2027-01-02.json").read_text(encoding="utf-8"))["sha256"]


def test_duas_rodadas_ao_mesmo_tempo_nao_misturam_os_arquivos(dados, monkeypatch):
    copia(dados, "2027-01-05_120000", TOTAIS)
    ligar, parada, soltar, codigos = os.link, threading.Event(), threading.Event(), {}

    def link(origem, destino):
        if threading.current_thread().name == "primeira":
            parada.set()
            assert soltar.wait(60)
        ligar(origem, destino)

    monkeypatch.setattr(prever.os, "link", link)

    def rodada(nome, commit):
        codigos[nome] = rodar(dados, proveniencia=lambda: REGISTRO | {"commit_codigo": commit})

    primeira = threading.Thread(target=rodada, args=("primeira", "1" * 40), name="primeira")
    segunda = threading.Thread(target=rodada, args=("segunda", "2" * 40), name="segunda")
    primeira.start()
    assert parada.wait(60)
    segunda.start()
    segunda.join(3)
    esperou = segunda.is_alive()
    soltar.set()
    primeira.join(60)
    segunda.join(60)
    assert esperou and codigos == {"primeira": 0, "segunda": 0}
    registro = json.loads((tempo_real(dados) / "2027-01-02.json").read_text(encoding="utf-8"))
    assert registro["proveniencia"]["commit_codigo"] == "1" * 40


@pytest.mark.parametrize("estragado", [b"", b'{"sha256": "ab', b"[]", b"\xc3"])
def test_json_ilegivel_e_problema_so_daquele_arquivo(dados, capsys, estragado):
    copia(dados, "2027-01-05_120000", TOTAIS)
    assert rodar(dados) == 0
    pasta = tempo_real(dados)
    (pasta / "2027-01-09.csv").write_bytes(b"x")
    (pasta / "2027-01-09.json").write_bytes(estragado)
    capsys.readouterr()
    assert prever.conferir(dados, date(2027, 1, 20)) == 1
    saida = capsys.readouterr().out
    assert "2027-01-02.csv: sha256 confere" in saida and "2027-01-09.csv: .json ilegível" in saida
    assert "terças sem previsão" in saida


def test_csv_existente_com_json_ilegivel_nao_e_tocado(dados):
    copia(dados, "2027-01-05_120000", TOTAIS)
    pasta = tempo_real(dados)
    pasta.mkdir(parents=True)
    (pasta / "2027-01-02.csv").write_bytes(b"anterior")
    (pasta / "2027-01-02.json").write_bytes(b"{")
    antes = conteudo(pasta)
    assert rodar(dados) == 1 and conteudo(pasta) == antes


def test_lacunas_contam_terca_sem_csv_mesmo_sem_tentativa(tmp_path):
    (tmp_path / "2027-01-09.csv").write_bytes(b"x")  # terça 12
    primeira = date(2027, 1, 5)
    assert prever.lacunas(tmp_path, date(2027, 1, 26), primeira) == [date(2027, 1, 5), date(2027, 1, 19)]
    assert prever.lacunas(tmp_path / "nao-existe", date(2027, 1, 5), primeira) == []


def test_conferir_acusa_csv_alterado_e_sem_json(dados, capsys):
    copia(dados, "2027-01-05_120000", TOTAIS)
    assert rodar(dados) == 0
    assert prever.conferir(dados, date(2027, 1, 20)) == 0
    saida = capsys.readouterr().out
    assert "2027-01-02.csv: sha256 confere, gravado em 2027-01-05" in saida
    assert "2027-01-12" in saida and "2027-01-19" in saida  # lacunas
    assert "ultima_semana" not in saida
    with open(tempo_real(dados) / "2027-01-02.csv", "ab") as f:
        f.write(b"x")
    (tempo_real(dados) / "2027-01-09.csv").write_bytes(b"x")
    assert prever.conferir(dados, date(2027, 1, 20)) == 1
    saida = capsys.readouterr().out
    assert "2027-01-02.csv: sha256 DIFERE" in saida and "2027-01-09.csv: CSV sem .json" in saida


@pytest.mark.parametrize("argv", [["2027-01-05"], ["--data", "2027-01-05"], ["--ensaio", "--conferir"]])
def test_linha_de_comando_nao_aceita_data(argv):
    with pytest.raises(SystemExit) as erro:
        prever.principal(argv)
    assert erro.value.code == 2


def test_importar_nao_carrega_o_duckdb():
    codigo = "import previsao.prever, sys; assert 'duckdb' not in sys.modules"
    assert subprocess.run([sys.executable, "-c", codigo], cwd=arquivo.RAIZ, check=False).returncode == 0
