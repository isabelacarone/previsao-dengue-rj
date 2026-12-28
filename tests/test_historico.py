import json
import shutil
import urllib.error
from urllib.parse import parse_qs, urlparse

import pytest

import baixar

CSV = b"data_iniSE,SE,casos\n2010-01-03,201001,0\n"


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    shutil.copy(baixar.RAIZ / "municipios_rj.csv", tmp_path)
    monkeypatch.setattr(baixar, "RAIZ", tmp_path)
    return tmp_path


def troca_buscar(monkeypatch, resposta):
    pedidos = []

    def falso(url, headers=None):
        pedidos.append({k: v[0] for k, v in parse_qs(urlparse(url).query).items()})
        return resposta(len(pedidos))

    monkeypatch.setattr(baixar, "buscar", falso)
    return pedidos


def saida(raiz, fonte):
    [pasta] = (raiz / "dados" / "brutos" / fonte).iterdir()
    return pasta


def test_pedidos_do_historico(raiz, monkeypatch):
    pedidos = troca_buscar(monkeypatch, lambda n: CSV)
    baixar.executar("historico")
    assert len(pedidos) == len({p["geocode"] for p in pedidos}) == 92
    assert {(p["disease"], p["ey_start"], p["ew_start"], p["ew_end"]) for p in pedidos} == {("dengue", "2010", "1", "53")}
    pasta = saida(raiz, "infodengue-historico")
    assert len(json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))) == 92
    assert json.loads((pasta / "falhas.json").read_text(encoding="utf-8")) == []


def test_resposta_vazia_vai_para_falhas(raiz, monkeypatch):
    troca_buscar(monkeypatch, lambda n: b"data_iniSE,SE,casos\n" if n == 5 else CSV)
    baixar.executar("historico")
    pasta = saida(raiz, "infodengue-historico")
    [falha] = json.loads((pasta / "falhas.json").read_text(encoding="utf-8"))
    itens = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    assert len(itens) == 91
    assert not any(str(falha["geocodigo"]) in i["arquivo"] for i in itens)


def test_erro_de_rede_nao_deixa_manifesto(raiz, monkeypatch):
    def resposta(n):
        if n == 3:
            raise urllib.error.URLError("sem rede")
        return CSV

    troca_buscar(monkeypatch, resposta)
    with pytest.raises(urllib.error.URLError):
        baixar.executar("historico")
    assert not (saida(raiz, "infodengue-historico") / "manifesto.json").exists()


def test_semanal_continua_igual(raiz, monkeypatch):
    pedidos = troca_buscar(monkeypatch, lambda n: CSV)
    baixar.executar("semanal")
    assert len(pedidos) == 184
    assert {p["disease"] for p in pedidos} == {"dengue", "chikungunya"}
    assert len(json.loads((saida(raiz, "infodengue-semanal") / "manifesto.json").read_text(encoding="utf-8"))) == 184
