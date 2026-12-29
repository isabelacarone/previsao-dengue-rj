import csv
import gzip
import hashlib
import json
import subprocess
from collections import Counter
from datetime import date, timedelta

import pytest
from test_referencias import (
    ANGRA,
    MUNICIPIOS,
    RIO,
    SEMANAS,
    TOTAIS,
    ZEROS,
    copia,
    gravar,
    historico,
)

from previsao import avaliar, metricas, prever, protocolo
from previsao.arquivo import sabado_ref
from previsao.calendario import SEMANA, grade, semanas_da_temporada
from previsao.referencias import NOMES

NIVEIS = protocolo.NIVEIS
TEMPORADAS = ["2023-24", "2024-25", "2025-26"]
SEIS = timedelta(days=6)
NOVO = 3300159  # história curta: nem toda referência tem previsão
FURO = semanas_da_temporada("2024-25")[10]  # alvo ausente na verdade
REGISTRO = {"commit_codigo": "a" * 40, "commits_protocolo": ["b" * 40], "sha256_protocolo": "c" * 64, "python": "3"}
NOMES_DE_SAIDA = [("previsoes/retrospectiva", "notas.csv.gz"), ("previsoes/retrospectiva", "quantis.csv.gz"),
                  ("derivados/avaliacao", "passado.csv"), ("derivados/avaliacao", "passado.md"),
                  ("derivados/avaliacao", "passado.json")]
OFICIAIS = [f"{pasta}/{nome}" for pasta, nome in NOMES_DE_SAIDA]
SAIDAS = [f"{pasta}-parcial/{nome}" for pasta, nome in NOMES_DE_SAIDA]  # os testes rodam só 2 sementes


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
    assert sorted(p.name for p in (tmp_path / "previsoes/retrospectiva-parcial").iterdir()) == ["notas.csv.gz",
                                                                                            "quantis.csv.gz"]


@pytest.mark.parametrize("opcoes", [{"sementes": [0]}, {"sementes": None, "cenarios": ["central"]}],
                         ids=["sementes", "cenarios"])
def test_rodada_parcial_nao_substitui_a_tabela_oficial(dados, tmp_path, opcoes):
    for nome in OFICIAIS:
        (tmp_path / nome).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / nome).write_bytes(b"aprovada")
    assert rodar(dados, tmp_path, temporadas=["2025-26"], municipios=[RIO], **opcoes) == 0
    assert {(tmp_path / nome).read_bytes() for nome in OFICIAIS} == {b"aprovada"}
    assert (tmp_path / SAIDAS[3]).read_text(encoding="utf-8").startswith(
        "# Passado com atraso simulado (rodada parcial)")


def test_rodada_com_todos_os_cenarios_e_sementes_e_a_oficial(dados, tmp_path):
    assert rodar(dados, tmp_path, sementes=None, temporadas=["2025-26"], municipios=[RIO]) == 0
    assert all((tmp_path / nome).is_file() for nome in OFICIAIS)
    assert "parcial" not in (tmp_path / OFICIAIS[3]).read_text(encoding="utf-8")
    assert not (tmp_path / "derivados/avaliacao-parcial").exists()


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


def test_commit_so_de_documento_nao_conta_como_codigo_novo(tmp_path):
    def git(*args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=tmp_path,
                              capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-q")
    commits = []
    for nome in ("previsao/a.py", "LEIAME.md", "previsao/b.py"):
        (tmp_path / nome).parent.mkdir(exist_ok=True)
        (tmp_path / nome).write_text("x", encoding="utf-8")
        git("add", nome)
        git("commit", "-q", "-m", nome)
        commits.append(git("rev-parse", "HEAD"))
    primeiro, documento, codigo = (REGISTRO | {"commit_codigo": c} for c in commits)
    assert not avaliar._mudou(tmp_path, primeiro, documento)
    assert avaliar._mudou(tmp_path, primeiro, codigo)
    assert avaliar._mudou(tmp_path, primeiro, primeiro | {"sha256_protocolo": "d" * 64})


# Teste real

PRIMEIRA = date(2027, 1, 5)
ALVO = date(2027, 1, 9)  # sábado do alvo h = 1 da primeira terça
SEMANAS_REAIS = grade(date(2026, 1, 4), date(2027, 3, 28))


def serie(casos):
    return dict.fromkeys(SEMANAS_REAIS, casos)


def prever_na_mao(pasta, t=PRIMEIRA, municipios=(RIO,), horizontes=(1,)):
    """CSV e .json no formato de prever, com quantis 1 a 9."""
    ref = sabado_ref(t)
    pasta.mkdir(parents=True, exist_ok=True)
    linhas = [",".join(prever.COLUNAS)]
    for geo in municipios:
        for h in horizontes:
            for nome in NOMES:
                linhas.append(",".join(map(str, [ref, t, nome, geo, h, ref + h * SEMANA, 5, *range(1, 10)])))
    conteudo = ("\n".join(linhas) + "\n").encode()
    (pasta / f"{ref}.csv").write_bytes(conteudo)
    (pasta / f"{ref}.json").write_text(json.dumps({"sha256": hashlib.sha256(conteudo).hexdigest()}),
                                       encoding="utf-8")


@pytest.fixture
def real(tmp_path):
    return historico(tmp_path / "dados")


def nota_real(dados, hoje, **opcoes):
    assert avaliar.tempo_real(dados, hoje=hoje, **opcoes) == 0
    pasta = dados / "derivados/avaliacao"
    return ler(pasta / "tempo-real.csv"), (pasta / "tempo-real.md").read_text(encoding="utf-8")


def fotografia(pasta):
    return {p.name: p.read_bytes() for p in pasta.iterdir()}


def test_alvo_com_9_semanas_fica_pendente(real):
    prever_na_mao(real / "previsoes/tempo-real")
    copia(real, "2027-03-16_120000", serie(12))  # 9 semanas depois do alvo
    notas, texto = nota_real(real, date(2027, 3, 17))
    assert notas == [] and "Semanas-alvo avaliadas: 0" in texto and "Semanas-alvo pendentes: 1" in texto


def test_a_verdade_e_a_primeira_copia_com_10_semanas(real):
    pasta = real / "previsoes/tempo-real"
    prever_na_mao(pasta)
    antes = fotografia(pasta)
    copia(real, "2027-03-16_120000", serie(100))
    copia(real, "2027-03-23_120000", serie(12))
    notas, texto = nota_real(real, date(2027, 3, 24))
    assert {l["copia_da_verdade"] for l in notas} == {"2027-03-23_120000"}
    assert [l["referencia"] for l in notas] == list(NOMES)
    assert float(notas[0]["wis"]) == pytest.approx(5.088889, abs=1e-6)
    assert float(notas[0]["wis_log"]) == pytest.approx(0.526629, abs=1e-6)
    assert "Semanas-alvo avaliadas: 1" in texto and texto.startswith("# Teste real")

    copia(real, "2027-03-30_120000", serie(500))
    assert nota_real(real, date(2027, 3, 31))[0] == notas
    assert fotografia(pasta) == antes


def test_alvo_ausente_na_verdade_e_contado_sem_nota(real):
    prever_na_mao(real / "previsoes/tempo-real")
    sem_o_alvo = {d: v for d, v in serie(12).items() if d != ALVO - SEIS}
    copia(real, "2027-03-23_120000", sem_o_alvo)
    copia(real, "2027-03-30_120000", serie(12))  # chegou depois: não vale
    notas, texto = nota_real(real, date(2027, 3, 31))
    assert notas == [] and "Alvos ausentes na cópia da verdade, sem nota: 1" in texto


def test_lacunas_saem_no_relatorio_e_nada_e_recriado(real):
    pasta = real / "previsoes/tempo-real"
    prever_na_mao(pasta, date(2027, 1, 12))
    copia(real, "2027-01-12_120000", serie(12))
    antes = fotografia(pasta)
    _, texto = nota_real(real, date(2027, 1, 27))
    assert "2027-01-05, 2027-01-19, 2027-01-26" in texto
    assert fotografia(pasta) == antes


def test_previsoes_em_outra_pasta(real, tmp_path):
    outra = tmp_path / "do-servidor"
    prever_na_mao(outra)
    copia(real, "2027-01-04_120000", serie(12))
    _, texto = nota_real(real, date(2027, 1, 13), previsoes=outra)
    assert "Previsões gravadas: 1" in texto and "2027-01-12" in texto and "2027-01-05" not in texto


def test_sem_previsao_nenhuma(real):
    notas, texto = nota_real(real, date(2026, 12, 29))
    assert notas == [] and "Previsões gravadas: 0" in texto and "Semanas-alvo avaliadas: 0" in texto
    assert not (real / "previsoes").exists()
    assert "Cópias semanais completas encontradas: 0" in texto and "Cópia mais recente: nenhuma" in texto


def test_o_relatorio_diz_quantas_copias_achou(real):
    copia(real, "2027-01-05_120000", serie(12))
    copia(real, "2027-01-12_120000", serie(12))
    gravar(real / "brutos/infodengue-semanal/2027-01-19_120000", {RIO: serie(12)})  # incompleta
    _, texto = nota_real(real, date(2027, 1, 20))
    assert "Cópias semanais completas encontradas: 2" in texto
    assert "Cópia mais recente: 2027-01-12_120000" in texto


@pytest.mark.parametrize("onde", ["vazia", "um_nivel_acima", "nao_existe"])
def test_previsao_gravada_sem_copia_na_pasta_e_erro(real, capsys, onde):
    prever_na_mao(real / "previsoes/tempo-real")
    copia(real, "2027-03-23_120000", serie(12))
    (real / "vazia").mkdir()
    pasta = {"vazia": real / "vazia", "um_nivel_acima": real / "brutos", "nao_existe": real / "nada"}[onde]
    assert avaliar.tempo_real(real, copias=pasta, hoje=date(2027, 3, 24)) == 1
    assert "nenhuma cópia semanal completa" in capsys.readouterr().out
    texto = (real / "derivados/avaliacao/tempo-real.md").read_text(encoding="utf-8")
    assert "Cópias semanais completas encontradas: 0" in texto


def test_csv_que_nao_confere_nao_recebe_nota(real):
    pasta = real / "previsoes/tempo-real"
    prever_na_mao(pasta)
    with open(pasta / "2027-01-02.csv", "ab") as f:
        f.write(b"\n")
    copia(real, "2027-03-23_120000", serie(12))
    assert avaliar.tempo_real(real, hoje=date(2027, 3, 24)) == 1
    pasta_saida = real / "derivados/avaliacao"
    assert ler(pasta_saida / "tempo-real.csv") == []
    assert "2027-01-02.csv" in (pasta_saida / "tempo-real.md").read_text(encoding="utf-8")


def test_registro_ilegivel_nao_derruba_a_nota_das_outras(real):
    pasta = real / "previsoes/tempo-real"
    prever_na_mao(pasta)
    prever_na_mao(pasta, date(2027, 1, 12))
    (pasta / "2027-01-09.json").write_bytes(b'{"sha')
    copia(real, "2027-03-30_120000", serie(12))
    assert avaliar.tempo_real(real, hoje=date(2027, 3, 31)) == 1
    saida = real / "derivados/avaliacao"
    assert {l["sabado_ref"] for l in ler(saida / "tempo-real.csv")} == {"2027-01-02"}
    assert "2027-01-09.csv" in (saida / "tempo-real.md").read_text(encoding="utf-8")
