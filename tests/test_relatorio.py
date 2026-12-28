import csv
import hashlib
import json
import shutil
from datetime import date

import pytest

from previsao import relatorio_dados as rel
from previsao.calendario import INICIO_HISTORICO, grade, semana_de

FIM = date(2026, 12, 20)
SEMANAS = grade(INICIO_HISTORICO, FIM)


def corpo(semanas, casos=lambda d: 2):
    linhas = ["data_iniSE,SE,casos,casprov"]
    for d in reversed(semanas):
        ano, se = semana_de(d)
        linhas.append(f"{d},{ano}{se:02d},{casos(d)},1.0")
    return ("\n".join(linhas) + "\n").encode()


def montar(raiz, especiais, nome="2026-12-28_100000", manifesto=True):
    """Coleta sintética: todos completos, menos os geocódigos em especiais (None = falha)."""
    shutil.copy(rel.RAIZ / "municipios_rj.csv", raiz)
    pasta = raiz / "dados/brutos/infodengue-historico" / nome
    pasta.mkdir(parents=True)
    with open(raiz / "municipios_rj.csv", encoding="utf-8") as f:
        municipios = list(csv.DictReader(f))
    completo, itens = corpo(SEMANAS), []
    for m in municipios:
        c = especiais.get(int(m["geocodigo"]), completo)
        if c is None:
            continue
        arquivo = f"dengue_{m['slug']}_{m['geocodigo']}.csv"
        (pasta / arquivo).write_bytes(c)
        itens.append({"arquivo": arquivo, "sha256": hashlib.sha256(c).hexdigest()})
    if manifesto:
        (pasta / "manifesto.json").write_text(json.dumps(itens), encoding="utf-8")
    return pasta


def test_relatorio_completo(tmp_path):
    inicio = SEMANAS.index(date(2023, 10, 8))
    sem_tres = SEMANAS[:inicio] + SEMANAS[inicio + 3:]
    montar(tmp_path, {3300100: None, 3300159: corpo(sem_tres), 3300209: corpo(SEMANAS, lambda d: 0)})
    montar(tmp_path, {}, nome="2026-12-29_100000", manifesto=False)  # interrompida: ignorada
    relatorio = rel.gerar(tmp_path, "abc1234")
    assert relatorio.parent.name == "2026-12-28_100000"
    texto = relatorio.read_text(encoding="utf-8")
    assert "Resultado da regra: seguir" in texto and "90 de 92" in texto and "abc1234" in texto
    with open(relatorio.parent / "municipios.csv", encoding="utf-8") as f:
        linhas = {int(l["geocodigo"]): l for l in csv.DictReader(f)}
    assert len(linhas) == 92
    assert linhas[3300100]["passa"] == "não" and linhas[3300100]["motivo"] == "sem nenhuma semana"
    assert linhas[3300159]["passa"] == "não" and linhas[3300159]["2023-24_ausentes"] == "3"
    assert linhas[3300209]["passa"] == "sim"
    assert linhas[3300209]["2023-24_zeradas"] == "52" and linhas[3300209]["2023-24_ausentes"] == "0"


def test_soma_por_ano():
    serie = {d: (2, 1) for d in SEMANAS}
    serie[date(2025, 12, 28)] = (5, None)  # SE 53 de 2025, embora termine em 2026
    anos = {a["ano"]: a for a in rel.por_ano({1: serie}, FIM, n_municipios=2)}
    assert anos[2025] == {"ano": 2025, "ausentes": 53, "zeradas": 0, "casos": 109, "casprov": 52, "sem_casprov": 1}


@pytest.mark.parametrize("texto, erro", [
    ("2024-01-07,202402,1,1\n2024-01-07,202402,1,1\n", "repetida"),
    ("2024-01-07,202401,1,1\n", "não corresponde"),
    ("2024-01-08,202402,1,1\n", "não corresponde"),
])
def test_linha_invalida(tmp_path, texto, erro):
    arquivo = tmp_path / "x.csv"
    arquivo.write_text("data_iniSE,SE,casos,casprov\n" + texto, encoding="utf-8")
    with pytest.raises(ValueError, match=erro):
        rel.ler_serie(arquivo)


def test_arquivo_alterado(tmp_path):
    pasta = montar(tmp_path, {})
    next(pasta.glob("*.csv")).write_bytes(corpo(SEMANAS[:10]))
    with pytest.raises(ValueError, match="manifesto"):
        rel.gerar(tmp_path)


def test_ultima_semana_completa():
    assert rel.ultima_semana_completa(date(2026, 12, 28)) == date(2026, 12, 20)
    assert rel.ultima_semana_completa(date(2026, 12, 26)) == date(2026, 12, 13)
