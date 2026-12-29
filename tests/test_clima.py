import functools
import io
import json
import shutil
import urllib.error
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest

import baixar_clima as bc
from previsao.calendario import semana_de

SEGUNDA = datetime(2026, 12, 28, 15, 0)
CHAVE = "segredo-de-teste"
semanas = functools.lru_cache(bc.semanas)  # a API falsa repete o mesmo período em cada pedido


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    shutil.copy(bc.RAIZ / "municipios_rj.csv", tmp_path)
    monkeypatch.setattr(bc, "RAIZ", tmp_path)
    monkeypatch.setattr(bc, "chave", lambda: CHAVE)
    monkeypatch.setattr(bc, "travar", lambda pasta: io.StringIO())
    monkeypatch.setattr(bc, "semanas", semanas)
    return tmp_path


class Api:
    """API falsa: 2 páginas por município, com a semana 201002 faltando. sem é {geocodigo: semanas a mais}."""

    def __init__(self, falhar_em=None, sem=None):
        self.pedidos, self.falhar_em, self.sem = [], falhar_em, sem or {}

    def __call__(self, url, headers=None):
        assert headers == {"X-UID-Key": CHAVE}
        q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        self.pedidos.append(q)
        if len(self.pedidos) == self.falhar_em:
            raise urllib.error.URLError("queda")
        fora = {201002, *self.sem.get(int(q["geocode"]), ())}
        todas = [s for s in semanas(int(q["start"]), int(q["end"])) if s not in fora]
        meio = len(todas) // 2
        parte = todas[:meio] if q["page"] == "1" else todas[meio:]
        return json.dumps({"items": [{"epiweek": s, "geocodigo": int(q["geocode"])} for s in parte],
                           "pagination": {"total_pages": 2, "total_items": len(todas)}}).encode()


def pasta_unica(raiz):
    [pasta] = [p for p in (raiz / "dados/brutos/mosqlimate-clima-semanal-92").iterdir() if p.is_dir()]
    return pasta


def test_coleta_completa(raiz, monkeypatch, capsys):
    api = Api()
    monkeypatch.setattr(bc, "buscar", api)
    assert bc.coletar(agora=SEGUNDA) == 0
    pasta = pasta_unica(raiz)
    plano = json.loads((pasta / "plano.json").read_text(encoding="utf-8"))
    assert (plano["start"], plano["end"], plano["per_page"], plano["precip_fixed"]) == (201001, 202651, 300, True)
    assert len(plano["municipios"]) == 92 and tuple(m[1] for m in plano["municipios"][:3]) == bc.PRIMEIROS
    assert len(api.pedidos) == 184 and api.pedidos[0]["precip_fixed"] == "true"
    nomes = [i["arquivo"] for i in json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))]
    assert len(nomes) == len(set(nomes)) == 184 and not list(pasta.glob("*.tmp"))
    assert json.loads((pasta / "faltas.json").read_text(encoding="utf-8"))["3304557"] == [201002]
    assert bc.conferir(pasta) == 184
    assert CHAVE not in capsys.readouterr().out
    assert not any(CHAVE.encode() in a.read_bytes() for a in pasta.iterdir())
    assert bc.coletar(agora=SEGUNDA) == 0 and len(api.pedidos) == 184  # já completa: não pede nada
    alvo = pasta / nomes[0]
    alvo.write_bytes(alvo.read_bytes()[:-1] + b" ")
    with pytest.raises(ValueError, match="manifesto"):
        bc.conferir(pasta)


def test_retoma_depois_de_queda(raiz, monkeypatch):
    monkeypatch.setattr(bc, "buscar", Api(falhar_em=6))
    with pytest.raises(urllib.error.URLError):
        bc.coletar(agora=SEGUNDA)
    pasta = pasta_unica(raiz)
    assert not (pasta / "manifesto.json").exists()
    linhas = (pasta / "parcial.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(linhas) == 5
    # perde o registro da quinta página: ela precisa ser baixada de novo
    (pasta / "parcial.jsonl").write_text("\n".join(linhas[:4]) + "\n" + linhas[4][:20], encoding="utf-8")
    api = Api()
    monkeypatch.setattr(bc, "buscar", api)
    assert bc.coletar(agora=SEGUNDA + timedelta(days=10)) == 0
    assert pasta_unica(raiz) == pasta
    assert len(api.pedidos) == 180 and {q["end"] for q in api.pedidos} == {"202651"}
    assert bc.conferir(pasta) == 184


def pastas_de(raiz):
    return sorted(p for p in (raiz / "dados/brutos/mosqlimate-clima-semanal-92").iterdir() if p.is_dir())


def conteudo(pasta):
    return {a.name: a.read_bytes() for a in pasta.iterdir()}


def test_nova_coleta_na_semana_seguinte(raiz, monkeypatch):
    api = Api()
    monkeypatch.setattr(bc, "buscar", api)
    assert bc.coletar(agora=SEGUNDA) == 0
    antiga = pasta_unica(raiz)
    antes = conteudo(antiga)
    assert bc.coletar(agora=SEGUNDA + timedelta(days=5)) == 0  # sábado da mesma semana
    assert pasta_unica(raiz) == antiga and len(api.pedidos) == 184
    assert bc.coletar(agora=SEGUNDA + timedelta(days=7)) == 0
    velha, nova = pastas_de(raiz)
    assert velha == antiga and conteudo(antiga) == antes
    plano = json.loads((nova / "plano.json").read_text(encoding="utf-8"))
    assert (plano["start"], plano["end"]) == (201001, 202652)
    assert len(api.pedidos) == 368 and bc.conferir(nova) == 184


def test_depois_de_retomar_a_antiga_a_proxima_execucao_pega_a_da_semana(raiz, monkeypatch):
    monkeypatch.setattr(bc, "buscar", Api(falhar_em=6))
    with pytest.raises(urllib.error.URLError):
        bc.coletar(agora=SEGUNDA)
    antiga = pasta_unica(raiz)
    monkeypatch.setattr(bc, "buscar", Api())
    depois = SEGUNDA + timedelta(days=10)
    assert bc.coletar(agora=depois) == 0 and pasta_unica(raiz) == antiga
    assert bc.coletar(agora=depois) == 0
    velha, nova = pastas_de(raiz)
    assert velha == antiga
    assert json.loads((nova / "plano.json").read_text(encoding="utf-8"))["end"] == 202652


def test_tempo_esgotado(raiz, monkeypatch):
    api = Api()
    monkeypatch.setattr(bc, "buscar", api)
    relogio = iter(range(0, 6000, 20))
    assert bc.coletar(max_minutos=1, agora=SEGUNDA, relogio=lambda: next(relogio)) == bc.TEMPO_ESGOTADO
    assert 0 < len(api.pedidos) < 184 and not (pasta_unica(raiz) / "manifesto.json").exists()


def rejeitada(pasta):
    """Sem manifesto e sem plano, mas com tudo o que foi baixado."""
    return ((pasta / "plano.rejeitado.json").exists() and not (pasta / "plano.json").exists()
            and not (pasta / "manifesto.json").exists() and len(list(pasta.glob("clima_*.json"))) == 184)


def test_total_que_nao_bate_rejeita_a_pasta_e_a_seguinte_comeca_outra(raiz, monkeypatch, capsys):
    api = Api()
    monkeypatch.setattr(bc, "buscar", lambda u, h=None: api(u, h).replace(b'"total_items": ', b'"total_items": 1'))
    assert bc.coletar(agora=SEGUNDA) == bc.REJEITADA == 6
    assert "total informado" in capsys.readouterr().out
    antiga = pasta_unica(raiz)
    assert rejeitada(antiga)
    antes = conteudo(antiga)
    monkeypatch.setattr(bc, "buscar", Api())
    assert bc.coletar(agora=SEGUNDA + timedelta(hours=1)) == 0
    velha, nova = pastas_de(raiz)
    assert velha == antiga and conteudo(antiga) == antes and bc.conferir(nova) == 184


def test_municipio_sem_nenhuma_linha_e_recusado(raiz, monkeypatch, capsys):
    monkeypatch.setattr(bc, "buscar", Api(sem={3300100: semanas(201001, 202651)}))
    assert bc.coletar(agora=SEGUNDA) == bc.REJEITADA
    assert "3300100" in capsys.readouterr().out and rejeitada(pasta_unica(raiz))


def test_menos_semanas_que_a_coleta_anterior_e_recusado(raiz, monkeypatch, capsys):
    monkeypatch.setattr(bc, "buscar", Api())
    assert bc.coletar(agora=SEGUNDA) == 0
    # a semana nova faltando não conta: está fora do período comum
    monkeypatch.setattr(bc, "buscar", Api(sem={3300100: {202652}}))
    assert bc.coletar(agora=SEGUNDA + timedelta(days=7)) == 0
    monkeypatch.setattr(bc, "buscar", Api(sem={3300100: {202001, 202652}}))
    assert bc.coletar(agora=SEGUNDA + timedelta(days=14)) == bc.REJEITADA
    assert "3300100" in capsys.readouterr().out
    assert rejeitada(pastas_de(raiz)[-1])
    # a comparação continua sendo com a última completa, não com a rejeitada
    monkeypatch.setattr(bc, "buscar", Api(sem={3300100: {202001, 202652}}))
    assert bc.coletar(agora=SEGUNDA + timedelta(days=15)) == bc.REJEITADA
    monkeypatch.setattr(bc, "buscar", Api())
    assert bc.coletar(agora=SEGUNDA + timedelta(days=16)) == 0
    assert bc.conferir(pastas_de(raiz)[-1]) == 184


def test_janela_e_trava_nao_pedem_nada(raiz, monkeypatch):
    api = Api()
    monkeypatch.setattr(bc, "buscar", api)
    assert bc.coletar(agora=datetime(2026, 12, 29, 12, 0)) == bc.NA_JANELA
    monkeypatch.setattr(bc, "travar", lambda pasta: None)
    assert bc.coletar(agora=SEGUNDA) == bc.OCUPADO
    assert api.pedidos == []


@pytest.mark.parametrize("quando, esperado", [
    (datetime(2026, 12, 29, 11, 29), False), (datetime(2026, 12, 29, 11, 30), True),
    (datetime(2026, 12, 29, 12, 30), True), (datetime(2026, 12, 29, 12, 31), False),
    (datetime(2026, 12, 30, 12, 0), False),
])
def test_em_janela(quando, esperado):
    assert bc.em_janela(quando) is esperado


def test_calendario_igual_ao_do_projeto():
    dia = date(2010, 1, 1)
    while dia < date(2027, 2, 1):
        ano, se = semana_de(dia)
        assert bc.epiweek(dia) == ano * 100 + se
        dia += timedelta(days=1)
    todas = bc.semanas(201001, 202651)
    assert {201453, 202053, 202553} <= set(todas) and 202453 not in todas


def test_manifesto_ilegivel_e_refeito_sem_pedir_de_novo(raiz, monkeypatch):
    api = Api()
    monkeypatch.setattr(bc, "buscar", api)
    assert bc.coletar(agora=SEGUNDA) == 0
    pasta = pasta_unica(raiz)
    (pasta / "manifesto.json").write_bytes(b"[{")
    assert bc.coletar(agora=SEGUNDA) == 0 and len(api.pedidos) == 184
    assert bc.conferir(pasta) == 184
