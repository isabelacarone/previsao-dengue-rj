import csv
import hashlib
import json
from datetime import date, timedelta
from math import expm1, log1p
from statistics import fmean, quantiles

import pytest

from previsao import arquivo, protocolo
from previsao.arquivo import Arquivo, sabado_ref
from previsao.calendario import SEMANA, grade, semana_de
from previsao.referencias import NOMES, Referencias

HISTORICO = protocolo.carregar()["historico"]
with open(arquivo.RAIZ / "municipios_rj.csv", encoding="utf-8", newline="") as f:
    MUNICIPIOS = {int(m["geocodigo"]): m["slug"] for m in csv.DictReader(f)}
RIO, ANGRA = 3304557, 3300100
SEMANAS = grade(date(2022, 1, 2), date(2026, 12, 20))
# totais grandes e diferentes a cada semana, para uma semana trocada aparecer na conta
TOTAIS = {d: 100_000 + 700 * i + 9_000 * (i % 5) for i, d in enumerate(SEMANAS)}
ZEROS = dict.fromkeys(SEMANAS, 0)
SEIS = timedelta(days=6)
CORTES = (1, 2, 4, 10, 20, 30, 36, 38, 39)


def gravar(pasta, series):
    """Coleta sintética. series é {geocodigo: {domingo: casos}}."""
    pasta.mkdir(parents=True)
    itens = []
    for geo, serie in series.items():
        linhas = ["data_iniSE,SE,casos,casprov"]
        for d, casos in sorted(serie.items()):
            ano, se = semana_de(d)
            linhas.append(f"{d},{ano}{se:02d},{casos},1.0")
        conteudo = ("\n".join(linhas) + "\n").encode()
        nome = f"dengue_{MUNICIPIOS[geo]}_{geo}.csv"
        (pasta / nome).write_bytes(conteudo)
        itens.append({"arquivo": nome, "sha256": hashlib.sha256(conteudo).hexdigest()})
    (pasta / "manifesto.json").write_text(json.dumps(itens), encoding="utf-8")
    return pasta


def historico(dados, series=None):
    gravar(dados / "brutos/infodengue-historico" / HISTORICO, series or {RIO: TOTAIS, ANGRA: ZEROS})
    return dados


def copia(dados, nome, serie):
    """Cópia semanal completa: os 92, com a mesma série no Rio e uma semana zerada nos outros."""
    series = {geo: {SEMANAS[-1]: 0} for geo in MUNICIPIOS} | {RIO: serie, ANGRA: dict.fromkeys(serie, 0)}
    return gravar(dados / "brutos/infodengue-semanal" / nome, series)


def por_chave(linhas):
    return {(l["referencia"], l["geocodigo"], l["h"]): l for l in linhas}


def a_mao(a, t, h, g, ponto):
    """Quantis refeitos sem a classe: ponto(t da origem, sábado da origem, domingo do alvo)."""
    erros, r = [], date(2022, 1, 8)
    while r + h * SEMANA <= sabado_ref(t) - 10 * SEMANA:
        alvo = r + h * SEMANA
        p = ponto(r + timedelta(days=3), r - g * SEMANA, alvo - SEIS)
        visto = a.valor(RIO, alvo - SEIS, alvo + timedelta(days=73))
        if p is not None and visto is not None:
            e = log1p(visto) - log1p(p)
            erros += [e, -e]
        r += SEMANA
    atual = ponto(t, sabado_ref(t) - g * SEMANA, sabado_ref(t) + h * SEMANA - SEIS)
    cortes = quantiles(erros, n=40, method="inclusive")
    return [round(max(0.0, expm1(log1p(atual) + cortes[c - 1])), 6) for c in CORTES]


def ultima_presente(a):
    def ponto(t, ate, _alvo):
        presentes = [v for d, v in a.serie(RIO, t).items() if d + SEIS <= ate]
        return presentes[-1] if presentes else None
    return ponto


@pytest.fixture
def dados(tmp_path):
    return historico(tmp_path)


def test_nomes():
    assert NOMES == tuple(protocolo.carregar()["referencias"]["nomes"])


def test_formato_ordem_e_mediana(dados):
    t = date(2025, 3, 4)
    linhas = Referencias(Arquivo(dados)).prever(t, [RIO, ANGRA])
    assert set(por_chave(linhas)) == {(n, g, h) for n in NOMES for g in (RIO, ANGRA) for h in (1, 2, 3, 4)}
    for l in linhas:
        assert set(l) == {"referencia", "geocodigo", "h", "sabado_ref", "sabado_alvo", "ponto", "quantis"}
        assert l["sabado_ref"] == date(2025, 3, 1) and l["sabado_alvo"] == date(2025, 3, 1) + l["h"] * SEMANA
        q = l["quantis"]
        assert len(q) == 9 and q == sorted(q) and q[0] >= 0 and q[4] == pytest.approx(l["ponto"])
        if l["geocodigo"] == ANGRA:
            assert q == [0.0] * 9 and l["ponto"] == 0


@pytest.mark.parametrize("h", [1, 4])
def test_ultima_semana_repete_a_lacuna_nas_origens(tmp_path, h):
    t = date(2025, 3, 4)
    faltando = {date(2025, 2, 16), date(2025, 2, 23)}  # as duas semanas antes de t
    historico(tmp_path, {RIO: {d: v for d, v in TOTAIS.items() if d not in faltando}})
    a = Arquivo(tmp_path, cenario="revisado")
    linha = por_chave(Referencias(a).prever(t, [RIO]))["ultima_semana", RIO, h]
    assert linha["ponto"] == TOTAIS[date(2025, 2, 9)]
    assert linha["quantis"] == pytest.approx(a_mao(a, t, h, 2, ultima_presente(a)))
    assert linha["quantis"] != pytest.approx(a_mao(a, t, h, 0, ultima_presente(a)))


def test_ano_anterior_na_mesma_se_e_na_presente_anterior(tmp_path):
    historico(tmp_path, {RIO: {d: v for d, v in TOTAIS.items() if d != date(2024, 3, 3)}})
    saida = por_chave(Referencias(Arquivo(tmp_path, cenario="revisado")).prever(date(2025, 3, 4), [RIO]))
    # alvo na SE 10 de 2025: a SE 10 de 2024 falta, vale a SE 9
    assert saida["ano_anterior", RIO, 1]["ponto"] == TOTAIS[date(2024, 2, 25)]
    assert saida["ano_anterior", RIO, 2]["ponto"] == TOTAIS[date(2024, 3, 10)]


def test_se_53_usa_a_se_52(dados):
    saida = por_chave(Referencias(Arquivo(dados, cenario="revisado")).prever(date(2025, 12, 30), [RIO]))
    assert semana_de(saida["ano_anterior", RIO, 1]["sabado_alvo"] - SEIS) == (2025, 53)
    assert saida["ano_anterior", RIO, 1]["ponto"] == TOTAIS[date(2024, 12, 22)]
    se_52 = [TOTAIS[d] for d in (date(2022, 12, 25), date(2023, 12, 24), date(2024, 12, 22))]
    assert saida["media_historica", RIO, 1]["ponto"] == pytest.approx(fmean(se_52))


def test_media_historica_usa_so_os_anos_anteriores_ao_do_alvo(dados):
    saida = por_chave(Referencias(Arquivo(dados, cenario="revisado")).prever(date(2025, 3, 4), [RIO]))
    se_10 = [TOTAIS[d] for d in (date(2022, 3, 6), date(2023, 3, 5), date(2024, 3, 3))]
    assert saida["media_historica", RIO, 1]["ponto"] == pytest.approx(fmean(se_10))


def test_sem_ponto_ou_sem_erro_a_combinacao_nao_aparece(dados):
    r = Referencias(Arquivo(dados))
    assert r.prever(date(2022, 3, 1), [RIO]) == []  # nenhuma origem tem idade para virar erro
    cedo = {l["referencia"] for l in r.prever(date(2022, 6, 7), [RIO])}
    assert cedo == {"ultima_semana"}  # sem ano anterior nem média
    assert r.prever(date(2025, 3, 4), [3300209]) == []  # município sem série: nunca vira zero


@pytest.mark.parametrize("cenario", ["central", "lenta"])
def test_datas_em_sequencia_dao_o_mesmo_que_instancia_nova(dados, cenario):
    r = Referencias(Arquivo(dados, cenario=cenario))
    datas = [date(2023, 5, 2), date(2023, 5, 9), date(2024, 1, 2), date(2025, 3, 4), date(2023, 5, 16)]
    for t in datas:  # a última volta no tempo
        assert r.prever(t, [RIO]) == Referencias(Arquivo(dados, cenario=cenario)).prever(t, [RIO])
