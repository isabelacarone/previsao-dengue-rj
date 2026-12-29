import csv
import gzip
import json
from collections import Counter
from datetime import date, timedelta

import pytest
from test_referencias import ANGRA, MUNICIPIOS, RIO, SEMANAS, TOTAIS, ZEROS, historico

from previsao import avaliar, metricas, protocolo
from previsao.calendario import SEMANA, semanas_da_temporada
from previsao.referencias import NOMES

NIVEIS = protocolo.NIVEIS
TEMPORADAS = ["2023-24", "2024-25", "2025-26"]
SEIS = timedelta(days=6)
NOVO = 3300159  # história curta: nem toda referência tem previsão
FURO = semanas_da_temporada("2024-25")[10]  # alvo ausente na verdade
REGISTRO = {"commit_codigo": "a" * 40, "commits_protocolo": ["b" * 40], "sha256_protocolo": "c" * 64, "python": "3"}
SAIDAS = ["previsoes/retrospectiva/notas.csv.gz", "previsoes/retrospectiva/quantis.csv.gz",
          "derivados/avaliacao/passado.csv", "derivados/avaliacao/passado.md", "derivados/avaliacao/passado.json"]


@pytest.fixture(scope="module")
def dados(tmp_path_factory):
    rio = {d: v for d, v in TOTAIS.items() if d != FURO}
    novo = {d: 50 for d in SEMANAS if d >= date(2024, 1, 7)}
    series = {geo: {SEMANAS[-1]: 0} for geo in MUNICIPIOS} | {RIO: rio, ANGRA: ZEROS, NOVO: novo}
    return historico(tmp_path_factory.mktemp("dados"), series)


def rodar(dados, saida, **opcoes):
    opcoes = {"sementes": [0, 1], "processos": 1, "municipios": [RIO, ANGRA, NOVO],
              "proveniencia": lambda: REGISTRO} | opcoes
    return avaliar.passado(dados, saida=saida, **opcoes)


@pytest.fixture(scope="module")
def saida(dados, tmp_path_factory):
    pasta = tmp_path_factory.mktemp("saida")
    assert rodar(dados, pasta) == 0
    return pasta


def ler(caminho):
    with (gzip.open if caminho.suffix == ".gz" else open)(caminho, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_alvos_sao_as_semanas_das_temporadas_e_a_data_sai_do_alvo(saida):
    linhas = ler(saida / SAIDAS[1])
    esperados = {t: {d + SEIS for d in semanas_da_temporada(t)} for t in TEMPORADAS}
    for h in "1234":
        for t in TEMPORADAS:
            alvos = {date.fromisoformat(l["sabado_alvo"]) for l in linhas if l["h"] == h and l["temporada"] == t}
            assert alvos == esperados[t]
    for l in linhas:
        assert date.fromisoformat(l["sabado_ref"]) == date.fromisoformat(l["sabado_alvo"]) - int(l["h"]) * SEMANA
    assert {(l["cenario"], l["semente"]) for l in linhas} == {(c, "0") for c in ("central", "rapida", "lenta", "revisado")}


def test_as_tres_referencias_somam_o_mesmo_conjunto(saida):
    notas = ler(saida / SAIDAS[0])
    conjuntos = Counter((l["cenario"], l["semente"], l["geocodigo"], l["sabado_alvo"], l["h"]) for l in notas)
    assert set(conjuntos.values()) == {len(NOMES)}
    assert {(l["cenario"], l["semente"]) for l in notas} == {
        *((c, s) for c in ("central", "rapida", "lenta") for s in "01"), ("revisado", "0")}
    assert str(FURO + SEIS) not in {l["sabado_alvo"] for l in notas if l["geocodigo"] == str(RIO)}
    registro = json.loads((saida / SAIDAS[4]).read_text(encoding="utf-8"))
    assert registro["proveniencia"] == REGISTRO and registro["fontes"]
    assert [str(RIO), str(FURO + SEIS)] in [[str(g), d] for g, d in registro["alvos_ausentes"]]
    assert registro["sem_as_tres_referencias"] > 0


def test_a_nota_confere_com_o_total_do_historico(saida):
    notas = {(l["referencia"], l["cenario"], l["semente"], l["geocodigo"], l["sabado_alvo"], l["h"]): l
             for l in ler(saida / SAIDAS[0])}
    conferidas = 0
    for q in ler(saida / SAIDAS[1])[::97]:
        chave = tuple(q[c] for c in ("referencia", "cenario", "semente", "geocodigo", "sabado_alvo", "h"))
        if chave in notas and q["geocodigo"] == str(RIO):
            y = TOTAIS[date.fromisoformat(q["sabado_alvo"]) - SEIS]
            quantis = [float(q[f"q{n}"]) for n in NIVEIS]
            assert float(notas[chave]["wis"]) == pytest.approx(metricas.wis(quantis, y), abs=1e-6)
            assert float(notas[chave]["wis_log"]) == pytest.approx(metricas.wis_log(quantis, y), abs=1e-6)
            conferidas += 1
    assert conferidas > 5


def test_tabela_tem_todos_os_recortes_e_a_razao_das_somas(saida):
    linhas = ler(saida / SAIDAS[2])
    recortes = {(l["referencia"], l["h"], l["temporada"], l["cenario"], l["capital"]) for l in linhas}
    assert len(recortes) == len(linhas) == len(NOMES) * 4 * 3 * 4 * 2
    notas = ler(saida / SAIDAS[0])

    def soma(ref):
        return sum(float(n["wis_log"]) for n in notas if (n["referencia"], n["h"], n["temporada"], n["cenario"])
                   == (ref, "2", "2025-26", "central"))

    l = next(l for l in linhas if (l["referencia"], l["h"], l["temporada"], l["cenario"], l["capital"])
             == ("ano_anterior", "2", "2025-26", "central", "com"))
    assert float(l["rel_log"]) == pytest.approx(soma("ano_anterior") / soma("ultima_semana"), rel=1e-4)
    assert float(l["wis_log_min"]) <= float(l["wis_log"]) <= float(l["wis_log_max"])
    assert {l["rel_log"] for l in linhas if l["referencia"] == "ultima_semana" and l["rel_log"]} == {"1.0"}


def test_relatorio_em_texto(saida):
    texto = (saida / SAIDAS[3]).read_text(encoding="utf-8")
    assert texto.startswith("# Passado com atraso simulado")
    assert "tempo real" not in texto.lower() and "tempo-real" not in texto
    for trecho in [*TEMPORADAS, "central", "rápida", "lenta", "revisado", "otimista", "premissa", "incompleto",
                   "com a capital", "sem a capital", "| 1 |", "| 4 |"]:
        assert trecho in texto, trecho
    assert texto.index("central") < texto.index("rápida")
    assert "mais de um commit" not in texto


def test_avisa_protocolo_com_mais_de_um_commit(dados, tmp_path):
    assert rodar(dados, tmp_path, cenarios=["central"], sementes=[0], temporadas=["2025-26"],
                 proveniencia=lambda: REGISTRO | {"commits_protocolo": ["b" * 40, "c" * 40]}) == 0
    assert "mais de um commit" in (tmp_path / SAIDAS[3]).read_text(encoding="utf-8")


def test_em_paralelo_o_resultado_e_identico(dados, saida, tmp_path):
    assert rodar(dados, tmp_path, processos=3) == 0
    for nome in SAIDAS:
        assert (tmp_path / nome).read_bytes() == (saida / nome).read_bytes(), nome
    assert sorted(p.name for p in (tmp_path / "previsoes/retrospectiva").iterdir()) == ["notas.csv.gz", "quantis.csv.gz"]


def test_arvore_suja_nao_grava(dados, tmp_path):
    def sujo():
        raise RuntimeError("há mudança não commitada")

    assert rodar(dados, tmp_path, proveniencia=sujo) == 5
    assert not list(tmp_path.iterdir())


def test_codigo_que_muda_durante_a_rodada_nao_publica(dados, tmp_path):
    registros = iter([REGISTRO, REGISTRO | {"commit_codigo": "d" * 40}])
    assert rodar(dados, tmp_path, cenarios=["central"], sementes=[0], temporadas=["2025-26"],
                 proveniencia=lambda: next(registros)) == 5
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
