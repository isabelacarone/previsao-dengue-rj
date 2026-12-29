import csv
import hashlib
import json
from datetime import date, timedelta

import pytest

from previsao import arquivo, clima, protocolo
from previsao.arquivo import Arquivo, sabado_ref, ver_em
from previsao.calendario import SEMANA, grade, semana_de

HISTORICO = protocolo.carregar()["historico"]
with open(arquivo.RAIZ / "municipios_rj.csv", encoding="utf-8", newline="") as f:
    MUNICIPIOS = {int(m["geocodigo"]): m["slug"] for m in csv.DictReader(f)}
RIO, ANGRA = 3304557, 3300100
SEMANAS = grade(date(2023, 1, 1), date(2026, 12, 27))  # a última estava em curso quando o histórico foi baixado
FALTA_HISTORICO, FALTA_COPIA = date(2025, 5, 4), date(2026, 3, 1)
COPIA = "2026-12-29_120000"


def corpo(semanas, casos):
    linhas = ["data_iniSE,SE,casos,casprov"]
    for d in semanas:
        ano, se = semana_de(d)
        linhas.append(f"{d},{ano}{se:02d},{casos},1.0")
    return ("\n".join(linhas) + "\n").encode()


def gravar(pasta, arquivos, manifesto=True, **campos):
    pasta.mkdir(parents=True)
    itens = []
    for nome, conteudo in arquivos.items():
        (pasta / nome).write_bytes(conteudo)
        itens.append({"arquivo": nome, "sha256": hashlib.sha256(conteudo).hexdigest(), **campos})
    if manifesto:
        (pasta / "manifesto.json").write_text(json.dumps(itens), encoding="utf-8")
    return pasta


def copia(dados, nome=COPIA, casos=200, municipios=MUNICIPIOS, manifesto=True):
    """Cópia semanal sintética, com dengue e chikungunya e uma semana a menos no Rio."""
    arquivos = {}
    for geo in municipios:
        semanas = [d for d in SEMANAS[:-1] if d.year >= 2024 or d == date(2023, 12, 31)]
        if geo == RIO:
            semanas.remove(FALTA_COPIA)
        arquivos[f"dengue_{MUNICIPIOS[geo]}_{geo}.csv"] = corpo(semanas, casos)
        arquivos[f"chikungunya_{MUNICIPIOS[geo]}_{geo}.csv"] = corpo(semanas, 999)
    return gravar(dados / "brutos/infodengue-semanal" / nome, arquivos, manifesto)


def coleta_de_clima(dados, nome, valor, **campos):
    itens = []
    for d in SEMANAS:
        ano, se = semana_de(d)
        itens.append({"geocodigo": RIO, "epiweek": ano * 100 + se, **dict.fromkeys(clima.CAMPOS.values(), valor)})
    conteudo = json.dumps({"items": itens}).encode()
    return gravar(dados / "brutos/mosqlimate-clima-semanal-92" / nome, {"a.json": conteudo}, **campos)


@pytest.fixture
def dados(tmp_path):
    tmp_path = tmp_path / "dados"
    arquivos = {}
    for geo, slug in MUNICIPIOS.items():
        semanas = [d for d in SEMANAS if (geo, d) != (RIO, FALTA_HISTORICO)]
        arquivos[f"dengue_{slug}_{geo}.csv"] = corpo(semanas, 0 if geo == ANGRA else 100)
    gravar(tmp_path / "brutos/infodengue-historico" / HISTORICO, arquivos)
    coleta_de_clima(tmp_path, "2026-12-28_150923", 1.0)
    return tmp_path


@pytest.mark.parametrize("t, esperado", [
    (date(2023, 10, 10), date(2023, 10, 7)),
    (date(2023, 10, 7), date(2023, 9, 30)),
    (date(2023, 10, 8), date(2023, 10, 7)),
])
def test_sabado_de_referencia(t, esperado):
    assert sabado_ref(t) == esperado


@pytest.mark.parametrize("cenario", ["central", "rapida", "lenta"])
def test_simulado_mostra_so_a_fracao_ate_o_sabado_de_referencia(dados, cenario):
    t = date(2025, 3, 4)
    a = Arquivo(dados, cenario=cenario)
    serie = a.serie(RIO, t)
    ultima = sabado_ref(t) - timedelta(days=6)
    assert (ultima in serie) == (cenario != "lenta")
    assert max(serie) == (ultima - SEMANA if cenario == "lenta" else ultima)
    assert all(0 <= v <= 100 for v in serie.values()) and any(v < 100 for v in serie.values())
    assert serie[date(2024, 1, 7)] == 100  # mais velha que a última idade da curva
    assert a.valor(RIO, ultima + SEMANA, t) is None


def test_vistos_nunca_diminuem_entre_datas(dados):
    semana = date(2024, 1, 7)
    for cenario in ("central", "rapida", "lenta"):
        a = Arquivo(dados, cenario=cenario)
        valores = [a.valor(RIO, semana, date(2024, 1, 16) + i * SEMANA) for i in range(25)]
        presentes = [v for v in valores if v is not None]
        assert presentes == sorted(presentes) and presentes[-1] == 100 == a.total(RIO, semana)
        assert valores.count(None) == (1 if cenario == "lenta" else 0)


def test_revisado_devolve_o_total(dados):
    serie = Arquivo(dados, cenario="revisado").serie(RIO, date(2025, 3, 4))
    assert set(serie.values()) == {100} and max(serie) == date(2025, 2, 23)


def test_cenario_desconhecido(dados):
    with pytest.raises(ValueError, match="cenário"):
        Arquivo(dados, cenario="otimista")


def test_outra_semente_reaproveita_as_leituras(dados):
    t = date(2025, 3, 4)
    a = Arquivo(dados)
    serie = a.serie(RIO, t)
    b = a.com(semente=1)
    assert b.serie(RIO, t) == Arquivo(dados, semente=1).serie(RIO, t) != serie
    assert b._lidos is a._lidos and a.serie(RIO, t) == serie


def test_ausente_nao_vira_zero_e_zero_continua_zero(dados):
    a = Arquivo(dados)
    t = date(2025, 6, 3)
    assert FALTA_HISTORICO not in a.serie(RIO, t) and a.total(RIO, FALTA_HISTORICO) is None
    assert set(a.serie(ANGRA, t).values()) == {0} and FALTA_HISTORICO in a.serie(ANGRA, t)


def test_semana_em_curso_no_historico_nao_conta(dados):
    a = Arquivo(dados)
    assert max(a.serie(RIO, date(2027, 2, 2))) == date(2026, 12, 20)
    assert a.total(RIO, date(2026, 12, 27)) is None


def test_sem_copia_semanal_tudo_e_simulado(dados):
    assert not (dados / "brutos/infodengue-semanal").exists()
    serie = Arquivo(dados).serie(RIO, date(2026, 12, 29))
    assert serie[date(2026, 12, 20)] < 100 and FALTA_COPIA in serie


def test_copia_real_vale_na_janela_e_o_historico_antes_dela(dados):
    copia(dados)
    a = Arquivo(dados)
    serie = a.serie(RIO, date(2026, 12, 29))  # data igual à da cópia
    assert FALTA_COPIA not in serie and a.total(RIO, FALTA_COPIA) == 100
    assert serie[date(2026, 12, 20)] == serie[date(2024, 1, 7)] == 200
    assert serie[date(2023, 12, 31)] == 200  # começa em 2023, mas é a SE 1 de 2024
    assert serie[date(2023, 12, 24)] == 100
    assert a.serie(RIO, date(2026, 12, 28))[date(2024, 1, 7)] == 100


def test_so_a_dengue_entra(dados):
    copia(dados)
    casos = ver_em(date(2026, 12, 29), dados=dados)["casos"]
    assert set(casos) == set(MUNICIPIOS)
    assert not any(999 in serie.values() for serie in casos.values())


def test_usa_a_copia_completa_mais_recente(dados):
    copia(dados)
    copia(dados, "2027-01-05_120000", casos=300)
    copia(dados, "2027-01-12_120000", casos=400, manifesto=False)
    copia(dados, "2027-01-12_130000", casos=500, municipios=[RIO, 3306305, 3303104])  # a sonda de 3
    a = Arquivo(dados)
    assert a.valor(RIO, date(2026, 12, 20), date(2027, 1, 4)) == 200
    assert a.valor(RIO, date(2026, 12, 20), date(2027, 1, 12)) == 300


def test_so_a_sonda_nao_vale_como_copia(dados):
    t = date(2027, 1, 5)
    simulado = Arquivo(dados).serie(RIO, t)
    copia(dados, municipios=[RIO, 3306305, 3303104])
    a = Arquivo(dados)
    assert a.serie(RIO, t) == simulado and a.origem(date(2026, 12, 20), t).startswith("simulado")


def test_raiz_das_copias_pode_ser_outra(dados, tmp_path_factory):
    outro = tmp_path_factory.mktemp("backup")
    pasta = copia(outro)
    a = Arquivo(dados, copias=pasta.parent)
    assert a.valor(RIO, date(2026, 12, 20), date(2026, 12, 29)) == 200


def test_arquivo_alterado_na_copia(dados):
    pasta = copia(dados)
    (pasta / f"dengue_{MUNICIPIOS[RIO]}_{RIO}.csv").write_bytes(corpo(SEMANAS[:3], 1))
    with pytest.raises(ValueError, match="manifesto"):
        Arquivo(dados).serie(RIO, date(2026, 12, 29))


def test_copia_posterior_nao_muda_nada(dados):
    copia(dados)
    t = date(2026, 12, 29)
    antes, fontes = ver_em(t, dados=dados), Arquivo(dados).fontes(t)
    copia(dados, "2027-01-05_120000", casos=10**6)
    (dados / "brutos/infodengue-semanal/2027-01-12_120000").mkdir()
    (dados / "brutos/infodengue-semanal/2027-01-12_120000/manifesto.json").write_text("estragado", encoding="utf-8")
    coleta_de_clima(dados, "2027-01-04_100000", 9.0)
    assert ver_em(t, dados=dados) == antes and Arquivo(dados).fontes(t) == fontes


def test_fontes_lidas(dados):
    copia(dados)
    a = Arquivo(dados)
    nomes = [f"infodengue-historico/{HISTORICO}", "mosqlimate-clima-semanal-92/2026-12-28_150923"]
    assert list(a.fontes(date(2025, 3, 4))) == nomes
    fontes = a.fontes(date(2026, 12, 29))
    assert set(fontes) == {*nomes, f"infodengue-semanal/{COPIA}"}
    manifesto = dados / "brutos/infodengue-semanal" / COPIA / "manifesto.json"
    assert fontes[f"infodengue-semanal/{COPIA}"] == hashlib.sha256(manifesto.read_bytes()).hexdigest()


def test_fontes_incluem_as_copias_lidas_em_datas_anteriores(dados):
    copia(dados)
    copia(dados, "2027-01-05_120000")
    t, antiga = date(2027, 1, 5), f"infodengue-semanal/{COPIA}"
    a = Arquivo(dados)
    assert antiga not in a.fontes(t)
    a.valor(RIO, date(2026, 12, 13), date(2026, 12, 29))
    assert {antiga, "infodengue-semanal/2027-01-05_120000"} <= set(a.fontes(t))
    assert antiga not in a.com(semente=1).fontes(t)  # outra configuração começa sem leituras


def test_clima_respeita_a_versao_e_a_margem(dados):
    # retomada: o nome da pasta é anterior ao dia em que a coleta terminou
    pasta = coleta_de_clima(dados, "2027-01-04_100000", 2.0, baixado_em="2027-01-12T03:00:00+00:00")
    assert clima.versao(pasta) == date(2027, 1, 12)
    a = Arquivo(dados)

    def visto(t):
        linhas = a.clima(t)
        return max(d for _, d in linhas), {v["temp_med"] for v in linhas.values()}

    # antes de qualquer coleta, vale a mais antiga, cortada em t - 14 dias
    assert visto(date(2025, 3, 4)) == (date(2025, 2, 9), {1.0})
    assert visto(date(2027, 1, 11)) == (date(2026, 12, 6), {1.0})
    assert visto(date(2027, 1, 12)) == (date(2026, 12, 20), {2.0})


def test_ver_em_junta_casos_e_clima(dados):
    t = date(2025, 3, 4)
    visto = ver_em(t, dados=dados, cenario="rapida", semente=3)
    assert visto["casos"][RIO] == Arquivo(dados, cenario="rapida", semente=3).serie(RIO, t)
    assert visto["clima"][RIO, date(2025, 2, 9)] == dict.fromkeys(clima.CAMPOS, 1.0)


def test_comando_mostra_a_origem(dados, capsys):
    copia(dados)
    antes = sorted(p for p in dados.rglob("*"))
    assert arquivo.principal(["2025-03-04", "--municipio", str(RIO), "--dados", str(dados), "--cenario", "lenta"]) == 0
    simulado = capsys.readouterr().out
    assert "simulado" in simulado and "ausente" in simulado and "clima" in simulado
    assert arquivo.principal(["2026-12-29", "--municipio", str(RIO), "--dados", str(dados)]) == 0
    assert f"cópia {COPIA}" in capsys.readouterr().out
    assert sorted(p for p in dados.rglob("*")) == antes


@pytest.mark.parametrize("estragado", [b"", b'[{"arquivo": "a', b"\xc3"])
def test_manifesto_de_copia_truncado_deixa_a_pasta_de_fora(dados, estragado):
    copia(dados)
    ruim = copia(dados, "2027-01-05_120000", casos=300)
    (ruim / "manifesto.json").write_bytes(estragado)
    copia(dados, "2027-01-12_120000", casos=400)
    a = Arquivo(dados)
    with pytest.warns(UserWarning, match="2027-01-05_120000"):
        assert a.valor(RIO, date(2026, 12, 20), date(2027, 1, 5)) == 200  # vale a anterior
    assert a.valor(RIO, date(2026, 12, 20), date(2027, 1, 12)) == 400


def test_manifesto_de_clima_truncado_deixa_a_pasta_de_fora(dados):
    ruim = coleta_de_clima(dados, "2027-01-04_100000", 9.0)
    (ruim / "manifesto.json").write_bytes(b"[{")
    with pytest.warns(UserWarning, match="2027-01-04_100000"):
        linhas = Arquivo(dados).clima(date(2027, 1, 12))
    assert {v["temp_med"] for v in linhas.values()} == {1.0}
    with pytest.warns(UserWarning, match="2027-01-04_100000"):
        completa = clima.pasta_completa("mosqlimate-clima-semanal-92", dados.parent)
    assert completa != ruim


def test_manifesto_do_historico_truncado_continua_sendo_erro(dados):
    (dados / "brutos/infodengue-historico" / HISTORICO / "manifesto.json").write_bytes(b"[{")
    with pytest.raises(json.JSONDecodeError):
        Arquivo(dados).serie(RIO, date(2025, 3, 4))


def test_coleta_retomada_corta_pela_pagina_mais_antiga(dados):
    pasta = coleta_de_clima(dados, "2027-01-04_100000", 2.0, baixado_em="2027-01-12T03:00:00+00:00")
    manifesto = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    antiga = manifesto[0] | {"arquivo": "antiga.json", "baixado_em": "2027-01-04T13:00:00+00:00"}
    (pasta / "antiga.json").write_bytes(b'{"items": []}')
    antiga["sha256"] = hashlib.sha256(b'{"items": []}').hexdigest()
    (pasta / "manifesto.json").write_text(json.dumps([antiga, *manifesto]), encoding="utf-8")
    assert clima.versao(pasta) == date(2027, 1, 12)  # a versão continua sendo o dia em que terminou
    assert max(d for _, d in clima.carregar_pasta(pasta)) == date(2026, 12, 13)  # sábado 19 <= 04/01 - 14 dias
