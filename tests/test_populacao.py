import json
import shutil
from datetime import date
from urllib.parse import unquote

import pytest

import baixar
from previsao import populacao


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    for nome in ("municipios_rj.csv", "populacao_publicacoes.csv"):
        shutil.copy(populacao.RAIZ / nome, tmp_path)
    geos = [l.split(",")[1] for l in (tmp_path / "municipios_rj.csv").read_text(encoding="utf-8").splitlines()[1:]]

    def buscar(url, headers=None):
        url = unquote(url)
        anos = [2010] if "/202/" in url else [2022] if "/4714/" in url else [2009, *range(2011, 2022), 2024, 2025, 2026]
        series = [{"localidade": {"id": g}, "serie": {str(a): str(a * 10) for a in anos}} for g in geos]
        return json.dumps([{"resultados": [{"series": series}]}]).encode()

    monkeypatch.setattr(baixar, "RAIZ", tmp_path)
    monkeypatch.setattr(baixar, "buscar", buscar)
    baixar.executar("populacao")
    return tmp_path


@pytest.mark.parametrize("dia, ano", [
    (date(2010, 1, 3), 2009), (date(2010, 11, 28), 2009), (date(2010, 12, 5), 2010),
    (date(2023, 6, 25), 2021), (date(2023, 7, 2), 2022), (date(2023, 12, 31), 2022),
    (date(2024, 9, 1), 2024), (date(2026, 8, 23), 2025), (date(2026, 8, 30), 2026),
])
def test_usa_so_o_que_ja_foi_publicado(raiz, dia, ano):
    linha = populacao.vigente(populacao.carregar(raiz), 3304557, dia)
    assert linha["pop_ano_ref"] == ano and linha["pop"] == ano * 10


def test_municipio_faltando_da_erro(raiz):
    csv = raiz / "municipios_rj.csv"
    csv.write_text(csv.read_text(encoding="utf-8") + "novo,3399999,Novo\n", encoding="utf-8")
    with pytest.raises(ValueError, match="falta ou sobra"):
        populacao.carregar(raiz)


def test_publicacoes_tem_fonte_e_ordem():
    linhas = (populacao.RAIZ / "populacao_publicacoes.csv").read_text(encoding="utf-8").splitlines()[1:]
    assert [int(l.split(",")[0]) for l in linhas] == [*range(2009, 2023), 2024, 2025, 2026]
    assert all(l.split(",")[4].startswith("https://") for l in linhas)
    datas = list(populacao.ler_publicacoes().values())
    assert datas == sorted(datas)
