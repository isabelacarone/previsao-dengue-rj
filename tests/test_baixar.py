import http.client
import io
import json
import urllib.error
from datetime import datetime

import pytest

import baixar

QUEDAS = [ConnectionResetError("conexão derrubada"), http.client.IncompleteRead(b"meio")]


class Resposta(io.BytesIO):
    def __init__(self, falha=None):
        super().__init__(b"corpo")
        self.falha = falha

    def read(self, *args):
        if self.falha:
            raise self.falha
        return super().read(*args)


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    monkeypatch.setattr(baixar.time, "sleep", lambda s: None)


def troca_urlopen(monkeypatch, resposta):
    pedidos = []

    def falso(req, timeout=None):
        pedidos.append(req.full_url)
        return resposta(len(pedidos))

    monkeypatch.setattr(baixar.urllib.request, "urlopen", falso)
    return pedidos


@pytest.mark.parametrize("queda", QUEDAS, ids=["reset", "incompleta"])
def test_queda_na_leitura_e_tentada_de_novo(monkeypatch, queda):
    pedidos = troca_urlopen(monkeypatch, lambda n: Resposta(queda if n == 1 else None))
    assert baixar.buscar("http://exemplo.invalid") == b"corpo"
    assert len(pedidos) == 2


@pytest.mark.parametrize("queda", QUEDAS, ids=["reset", "incompleta"])
def test_queda_em_todas_as_tentativas_sobe(monkeypatch, queda):
    pedidos = troca_urlopen(monkeypatch, lambda n: Resposta(queda))
    with pytest.raises(type(queda)):
        baixar.buscar("http://exemplo.invalid")
    assert len(pedidos) == 6


def test_404_sobe_na_primeira(monkeypatch):
    def resposta(n):
        raise urllib.error.HTTPError("http://exemplo.invalid", 404, "não achado", {}, None)

    pedidos = troca_urlopen(monkeypatch, resposta)
    with pytest.raises(urllib.error.HTTPError):
        baixar.buscar("http://exemplo.invalid")
    assert len(pedidos) == 1


def test_manifesto_so_aparece_inteiro(tmp_path, monkeypatch):
    monkeypatch.setattr(baixar, "RAIZ", tmp_path)
    monkeypatch.setitem(baixar.FONTES, "casos", (lambda pasta: [{"arquivo": "a.csv"}], "fonte"))

    def queda(descritor):
        raise OSError("disco cheio")

    sincronizar = baixar.os.fsync
    monkeypatch.setattr(baixar.os, "fsync", queda)
    with pytest.raises(OSError, match="disco cheio"):
        baixar.executar("casos")
    assert not list(tmp_path.rglob("manifesto.json"))

    monkeypatch.setattr(baixar.os, "fsync", sincronizar)
    monkeypatch.setattr(baixar, "datetime", type("D", (), {"now": staticmethod(lambda: datetime(2027, 1, 5, 12))}))
    baixar.executar("casos")
    [manifesto] = tmp_path.rglob("manifesto.json")
    assert json.loads(manifesto.read_text(encoding="utf-8")) == [{"arquivo": "a.csv"}]
    assert list(manifesto.parent.iterdir()) == [manifesto]
