import http.client
import io
import urllib.error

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
