import hashlib
import json
from datetime import date, timedelta

import pytest

from previsao import clima
from previsao.calendario import SEMANA, grade, semana_de

GEO = 3304557


def gravar(raiz, fonte, itens, nome="2026-12-28_100000"):
    pasta = raiz / "dados/brutos" / fonte / nome
    pasta.mkdir(parents=True)
    corpo = json.dumps({"items": itens}).encode()
    (pasta / "a.json").write_bytes(corpo)
    manifesto = [{"arquivo": "a.json", "sha256": hashlib.sha256(corpo).hexdigest()}]
    (pasta / "manifesto.json").write_text(json.dumps(manifesto), encoding="utf-8")
    return pasta


def valores_do_dia(dia):
    n = dia.toordinal()
    return {c: (n * (i + 3)) % 17 + i for i, c in enumerate(clima.CAMPOS)}


def diario(inicio, fim):
    dias = [inicio + timedelta(days=i) for i in range((fim - inicio).days + 1)]
    saida = []
    for d in dias:
        ano, se = semana_de(d)
        saida.append({"date": str(d), "geocodigo": GEO, "epiweek": ano * 100 + se, **valores_do_dia(d)})
    return saida


def semanal(domingos, deslocamento=0):
    saida = []
    for d in domingos:
        ano, se = semana_de(d)
        dias = [valores_do_dia(d + timedelta(days=deslocamento + i)) for i in range(7)]
        linha = {"epiweek": ano * 100 + se, "geocodigo": GEO}
        for c, campo in clima.CAMPOS.items():
            soma = sum(v[c] for v in dias)
            linha[campo] = soma if c == "precip_tot" else soma / 7
        saida.append(linha)
    return saida


TODAS = grade(date(2010, 1, 3), date(2026, 12, 20))


def test_domingo_de():
    assert clima.domingo_de(202553) == date(2025, 12, 28)
    assert clima.domingo_de(202601) == date(2026, 1, 4)
    for invalida in (202453, 202500):
        with pytest.raises(ValueError, match="não existe"):
            clima.domingo_de(invalida)


def test_semana_ausente_ou_recente_nao_aparece(tmp_path):
    gravar(tmp_path, "mosqlimate-clima-semanal-92", semanal([d for d in TODAS if d != date(2020, 5, 3)]))
    linhas = clima.carregar(tmp_path)
    assert (GEO, date(2020, 5, 3)) not in linhas
    # baixado em 28/12: vale a semana que terminou em 12/12, e não a que terminou em 19/12
    assert max(d for _, d in linhas) == date(2026, 12, 6)
    assert set(linhas[GEO, date(2026, 12, 6)]) == set(clima.CAMPOS)


@pytest.mark.parametrize("deslocamento", [0, 1, -1])
def test_conferencia_aponta_o_primeiro_dia(tmp_path, deslocamento):
    gravar(tmp_path, "mosqlimate-clima-semanal-92", semanal(TODAS, deslocamento))
    gravar(tmp_path, "mosqlimate-era5", diario(date(2024, 12, 29), date(2026, 12, 19)))
    assert clima.principal(tmp_path) == (0 if deslocamento == 0 else 1)
    resultado = clima.conferir_semana(clima.carregar(tmp_path), clima.carregar_diario(tmp_path))
    assert {r["deslocamento"] for r in resultado} == {deslocamento}
    assert {r["coluna"]: r["agregado"] for r in resultado}["precip_tot"] == "soma"


def test_falta_da_se_53_reprova(tmp_path):
    gravar(tmp_path, "mosqlimate-clima-semanal-92", semanal([d for d in TODAS if semana_de(d) != (2020, 53)]))
    gravar(tmp_path, "mosqlimate-era5", diario(date(2024, 12, 29), date(2026, 12, 19)))
    assert clima.principal(tmp_path) == 1
    assert "202053" in (tmp_path / "dados/derivados/clima/verificacao.md").read_text(encoding="utf-8")


def test_epiweek_do_diario_errada(tmp_path):
    itens = diario(date(2025, 1, 5), date(2025, 1, 11))
    itens[0]["epiweek"] = 202501
    gravar(tmp_path, "mosqlimate-era5", itens)
    with pytest.raises(ValueError, match="calendário"):
        clima.carregar_diario(tmp_path)


def test_arquivo_alterado(tmp_path):
    pasta = gravar(tmp_path, "mosqlimate-clima-semanal-92", semanal(TODAS[:5]))
    (pasta / "a.json").write_text('{"items": []}', encoding="utf-8")
    with pytest.raises(ValueError, match="manifesto"):
        clima.carregar(tmp_path)
