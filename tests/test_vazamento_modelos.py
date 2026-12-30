"""Vazamento nos modelos: envenenar o que é posterior a t não muda nada, e o código errado é acusado."""
import copy
from datetime import date, timedelta
from math import log1p

import pytest
from sintetico import ANGRA, ARARUAMA, RIO, VENENO, montar
from test_vazamento import CENARIOS, verificar_sem_vazamento

from previsao import atributos, populacao, protocolo
from previsao.arquivo import Arquivo, sabado_ref
from previsao.calendario import SEMANA

pytest.importorskip("lightgbm")
pytest.importorskip("statsforecast")
from previsao import calibrar, modelo_arima, modelo_lgbm, unidades

T = date(2025, 3, 4)


@pytest.fixture(scope="module", params=[False, True], ids=["simulado", "com_copia"])
def pastas(request, tmp_path_factory):
    """{envenenado: (Arquivo, população, regras)}. A leitura é uma só para todas as combinações."""
    saida = {}
    for envenenado in (False, True):
        dados, raiz = montar(tmp_path_factory.mktemp("v"), envenenado, T, com_copia=request.param)
        saida[envenenado] = (Arquivo(dados, raiz=raiz), populacao.carregar(raiz, dados),
                             protocolo.carregar_modelos(raiz))
    return saida


def prever(construtor, tratamento, clima):
    """Atributos e quantis em t, treinando também em t. O repr compara NaN com NaN."""
    def fazer(montado, t):
        a, pop, regras = montado
        treino = atributos.treino(a, t, a.municipios, pop, regras, tratamento, clima)
        boosters = modelo_lgbm.treinar([l["x"] for l in treino], [l["z"] for l in treino], regras, "pequeno")
        linhas = construtor(a, t, a.municipios, pop, regras, tratamento, clima)
        return repr(linhas), modelo_lgbm.prever(boosters, [l["x"] for l in linhas], [l["b"] for l in linhas])
    return fazer


def montagem(pastas, cenario):
    def fazer(envenenado):
        a, pop, regras = pastas[envenenado]
        return a.com(cenario=cenario), pop, regras
    return fazer


def le_semana_seguinte(a, t, *args):
    """Errada de propósito: a semana 0 é a que termina depois do sábado de referência."""
    linhas = atributos.linhas(a, t, *args)
    for l in linhas:
        seguinte = sabado_ref(t) - timedelta(days=6) + SEMANA
        l["x"][0] = log1p(a.total(l["geocodigo"], seguinte)) - l["b"]
    return linhas


@pytest.mark.parametrize("clima", [False, True])
@pytest.mark.parametrize("tratamento", ["nao", "central"])
@pytest.mark.parametrize("cenario", CENARIOS)
def test_o_que_e_posterior_nao_muda_os_quantis(pastas, cenario, tratamento, clima):
    verificar_sem_vazamento(prever(atributos.linhas, tratamento, clima), montagem(pastas, cenario), T)


def test_controle_positivo_ler_a_semana_seguinte_e_acusado(pastas):
    with pytest.raises(AssertionError):
        verificar_sem_vazamento(prever(le_semana_seguinte, "central", False), montagem(pastas, "central"), T)


def test_o_veneno_esta_nos_dados(pastas):
    (limpo, pop_limpa, _), (envenenado, pop_envenenada, _) = pastas[False], pastas[True]
    seguinte = sabado_ref(T) - timedelta(days=6) + SEMANA
    assert envenenado.total(3304557, seguinte) == VENENO != limpo.total(3304557, seguinte)
    assert max(l["pop"] for l in pop_envenenada) > VENENO > max(l["pop"] for l in pop_limpa)


def prever_arima(tratamento, clima):
    """Forma escolhida 8 semanas antes de t e previsão em t; a série e os coeficientes entram na comparação."""
    def fazer(montado, t):
        a, _, regras = montado
        config = {"fourier": 2 if clima else 0, "clima": clima, "tratamento": tratamento, "regras": regras}
        saida = []
        for geo in (RIO, ARARUAMA):
            forma = modelo_arima.escolher_forma(a, geo, t - 8 * SEMANA, config)
            linhas, reservas = modelo_arima.prever(forma, a, geo, t, config)
            ajuste = forma["modelo"] and forma["modelo"].model_["coef"]
            saida.append(repr((ajuste, reservas, linhas)))
        return saida
    return fazer


# as quatro versões no cenário central, e a mais completa nos outros dois
@pytest.mark.parametrize(("cenario", "tratamento", "clima"), [
    ("central", "nao", False), ("central", "central", False), ("central", "nao", True),
    ("central", "central", True), ("rapida", "central", True), ("lenta", "central", True)])
def test_o_que_e_posterior_nao_muda_o_autoarima(pastas, cenario, tratamento, clima):
    verificar_sem_vazamento(prever_arima(tratamento, clima), montagem(pastas, cenario), T)


def test_controle_positivo_arima_com_a_semana_seguinte_e_acusado(pastas, monkeypatch):
    certa = modelo_arima.serie

    def com_a_seguinte(a, geo, t, curva):
        """Errada de propósito: a última posição recebe a semana que termina depois do sábado de referência."""
        y = certa(a, geo, t, curva)
        y[-1] = log1p(a.total(geo, sabado_ref(t) - timedelta(days=6) + SEMANA))
        return y

    monkeypatch.setattr(modelo_arima, "serie", com_a_seguinte)
    with pytest.raises(AssertionError):
        verificar_sem_vazamento(prever_arima("nao", False), montagem(pastas, "central"), T)


def brutas(montado, t, modelo):
    """(linhas passadas, linhas de t) de um modelo, todas com o que se sabia em cada origem.

    As passadas saem das 30 semanas antes de t, ajustadas uma vez na primeira delas. Os alvos das últimas
    passam de t: é o calibrador que tem de deixá-las de fora.
    """
    a, pop, regras = montado
    municipios = (RIO, ANGRA)
    origens = [t - k * SEMANA for k in range(30, -1, -1)]
    if modelo == "lightgbm":
        treino = atributos.treino(a, origens[0], a.municipios, pop, regras, "central", False)
        boosters = modelo_lgbm.treinar([l["x"] for l in treino], [l["z"] for l in treino], regras, "pequeno")
    else:
        config = {"fourier": 0, "clima": False, "tratamento": "central", "regras": regras}
        formas = {geo: modelo_arima.escolher_forma(a, geo, origens[0], config) for geo in municipios}

    saida = []
    for origem in origens:
        atrib = atributos.linhas(a, origem, municipios, pop, regras, "central", False)
        if modelo == "lightgbm":
            quantis = modelo_lgbm.prever(boosters, [l["x"] for l in atrib], [l["b"] for l in atrib])
            linhas = [{"referencia": modelo, **{c: l[c] for c in ("geocodigo", "h", "sabado_ref", "sabado_alvo")},
                       "ponto": q[4], "quantis": q} for l, q in zip(atrib, quantis, strict=True)]
        else:
            linhas = [l for geo in municipios
                      for l in modelo_arima.prever(formas[geo], a, geo, origem, config)[0]]
        niveis = {(l["geocodigo"], l["h"]): l["nivel_recente"] for l in atrib}
        saida.append([l | {"nivel_recente": niveis[l["geocodigo"], l["h"]]} for l in linhas])
    return [l for linhas in saida[:-1] for l in linhas], saida[-1]


def calibrados(modelo):
    """Quantis calibrados em t. O mínimo é baixo para o ajuste existir, o que se confere aqui."""
    def fazer(montado, t):
        a, _, regras = montado
        regras = copy.deepcopy(regras)
        regras["calibracao"]["minimo"] = 5
        passadas, de_t = brutas(montado, t, modelo)
        saida, registro = calibrar.calibrar(passadas, de_t, a, t, regras)
        assert [l["quantis"] for l in saida] != [l["quantis"] for l in de_t], "a calibração não mudou nada"
        return repr([l["quantis"] for l in saida]), repr(registro)
    return fazer


@pytest.mark.parametrize("modelo", ["lightgbm", "autoarima"])
@pytest.mark.parametrize("cenario", CENARIOS)
def test_o_que_e_posterior_nao_muda_os_quantis_calibrados(pastas, cenario, modelo):
    verificar_sem_vazamento(calibrados(modelo), montagem(pastas, cenario), T)


@pytest.mark.parametrize("modelo", ["lightgbm", "autoarima"])
def test_controle_positivo_calibrar_com_o_total_do_futuro_e_acusado(pastas, monkeypatch, modelo):
    """Errado de propósito: o limite passa de t e o observado é o total."""
    monkeypatch.setattr(calibrar, "limite_de_erro", lambda t: sabado_ref(t) + 4 * SEMANA)
    monkeypatch.setattr(calibrar.Referencias, "observado",
                        lambda self, geo, domingo: self.arquivo.total(geo, domingo))
    with pytest.raises(AssertionError) as erro:
        verificar_sem_vazamento(calibrados(modelo), montagem(pastas, "central"), T)
    assert "não mudou nada" not in str(erro.value)  # a falha é a comparação, e não a falta de ajuste


def pelo_lote(montado, t, monkeypatch, tmp_path):
    """unidades.calibrar_unidade, o caminho do lote: várias datas, até t, sobre uma preparação só."""
    a, _, regras = montado
    regras = copy.deepcopy(regras)
    regras["calibracao"]["minimo"] = 5
    passadas, de_t = brutas(montado, t, "lightgbm")
    antigas = [l for l in passadas if l["sabado_ref"] < sabado_ref(t) - 15 * SEMANA]
    atuais = [l for l in passadas if l["sabado_ref"] >= sabado_ref(t) - 15 * SEMANA] + de_t
    anterior, u = (unidades.Unidade("lightgbm", "pequeno", False, "central", a.cenario, 0, s)
                   for s in ("2023-24", "2024-25"))
    monkeypatch.setattr(unidades, "ler_unidade", lambda qual, dados: atuais if qual == u else antigas)
    saida, registros = unidades.calibrar_unidade(u, anterior, a, tmp_path, regras, {})
    assert [l["quantis"] for l in saida] != [l["quantis"] for l in atuais], "a calibração não mudou nada"
    return repr([l["quantis"] for l in saida]), repr(registros)


@pytest.mark.parametrize("cenario", CENARIOS)
def test_o_que_e_posterior_nao_muda_a_calibracao_do_lote(pastas, monkeypatch, tmp_path, cenario):
    verificar_sem_vazamento(lambda m, t: pelo_lote(m, t, monkeypatch, tmp_path), montagem(pastas, cenario), T)


def test_controle_positivo_calibracao_do_lote_com_o_total_do_futuro(pastas, monkeypatch, tmp_path):
    monkeypatch.setattr(calibrar, "limite_de_erro", lambda t: sabado_ref(t) + 4 * SEMANA)
    monkeypatch.setattr(calibrar.Referencias, "observado",
                        lambda self, geo, domingo: self.arquivo.total(geo, domingo))
    with pytest.raises(AssertionError) as erro:
        verificar_sem_vazamento(lambda m, t: pelo_lote(m, t, monkeypatch, tmp_path), montagem(pastas, "central"), T)
    assert "não mudou nada" not in str(erro.value)
