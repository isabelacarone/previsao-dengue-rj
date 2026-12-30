"""Calibração dos intervalos (D-13): o que alarga, o que estreita e quais erros entram. Dado sintético."""
import copy
import random
from bisect import bisect_left
from datetime import date, timedelta
from math import ceil, expm1, log1p

import pytest
from sintetico import ANGRA, RIO, montar

from previsao import calibrar, protocolo, unidades
from previsao.arquivo import Arquivo, sabado_ref
from previsao.calendario import SEMANA
from previsao.referencias import TERCA, Referencias
from previsao.unidades import Unidade

T = date(2025, 3, 4)  # terça
DOMINGO = date(2025, 3, 2)  # o alvo mais novo de terça ainda não completou a idade 10
SEIS = timedelta(days=6)
ESTREITO = [90, 92, 94, 96, 100, 104, 106, 108, 110]  # todo acima do que se observa em Angra
LARGO = [0, 0, 0, 1, 40, 5000, 20000, 50000, 90000]
ATUAL = [30, 35, 40, 45, 50, 55, 60, 65, 70]


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    dados, raiz = montar(tmp_path_factory.mktemp("cal"))
    return Arquivo(dados, cenario="revisado", raiz=raiz), protocolo.carregar_modelos(raiz)


def com_minimo(regras, minimo):
    regras = copy.deepcopy(regras)
    regras["calibracao"]["minimo"] = minimo
    return regras


def linha(geo, h, sabado_alvo, quantis, nivel=50.0):
    return {"referencia": "lightgbm", "geocodigo": geo, "h": h, "sabado_ref": sabado_alvo - h * SEMANA,
            "sabado_alvo": sabado_alvo, "ponto": quantis[4], "quantis": list(quantis), "nivel_recente": nivel}


def passadas(quantis, t=T, semanas=70, copias=1, geo=ANGRA, h=1, nivel=50.0):
    """Linhas com alvo em cada um dos últimos sábados até o sábado de referência de t."""
    return [linha(geo, h, sabado_ref(t) - k * SEMANA, quantis, nivel) for k in range(semanas)] * copias


def atual(t=T, h=1, nivel=50.0, quantis=ATUAL):
    return [linha(ANGRA, h, sabado_ref(t) + h * SEMANA, quantis, nivel)]


def calibradas(base, antigas, novas=None, t=T, minimo=20):
    a, regras = base
    return calibrar.calibrar(antigas, atual(t) if novas is None else novas, a, t, com_minimo(regras, minimo))


def verificar_forma(q):
    assert len(q) == 9 and q == sorted(q) and q[0] >= 0 and q == [round(v, 6) for v in q]
    assert q[4] == ATUAL[4]


def test_intervalos_passados_estreitos_alargam_os_novos(base):
    (nova,), _ = calibradas(base, passadas(ESTREITO))
    q = nova["quantis"]
    verificar_forma(q)
    assert all(q[i] < ATUAL[i] for i in range(4))
    assert all(q[i] >= ATUAL[i] for i in range(5, 9))


def test_intervalos_passados_largos_estreitam_sem_passar_da_mediana(base):
    (nova,), _ = calibradas(base, passadas(LARGO))
    q = nova["quantis"]
    verificar_forma(q)
    assert q != ATUAL
    assert all(ATUAL[i] <= q[i] <= ATUAL[4] for i in range(4))
    assert all(ATUAL[4] <= q[i] <= ATUAL[i] for i in range(5, 9))
    # no de 50% a sobra é maior que o intervalo: os dois limites encostam na mediana, sem cruzar
    assert q[3] == q[5] == ATUAL[4]


def test_menos_de_200_erros_no_grupo_nao_muda_nada(base):
    a, regras = base
    assert regras["calibracao"]["minimo"] == 200
    antigas = passadas(ESTREITO, semanas=62, copias=4)  # 62 sábados, 52 deles na janela: 208
    novas = atual()
    saida, registro = calibrar.calibrar(antigas[:199], novas, a, T, regras)
    assert saida == novas and sum(registro["erros"].values()) < 200
    saida, registro = calibrar.calibrar(antigas, novas, a, T, regras)
    assert saida != novas and registro["erros"][1, 2] == 208


@pytest.mark.parametrize(("t", "ultima"), [(T, date(2024, 12, 21)), (DOMINGO, date(2024, 12, 14))],
                         ids=["terca", "domingo"])
def test_so_entra_erro_que_ja_se_podia_ver(base, t, ultima):
    _, registro = calibradas(base, passadas(ESTREITO, t), t=t)
    assert registro["data"] == t
    assert registro["ultima"] == ultima
    assert registro["primeira"] == ultima - 51 * SEMANA
    assert registro["erros"] == {(1, 2): 52}


def verificar_limite(base, t):
    _, registro = calibradas(base, passadas(ESTREITO, t), t=t)
    assert registro["ultima"] <= min(sabado_ref(t) - 10 * SEMANA, t - 10 * SEMANA - timedelta(days=3))


@pytest.mark.parametrize("t", [T, DOMINGO], ids=["terca", "domingo"])
def test_controle_positivo_alvo_com_idade_0_e_acusado(base, monkeypatch, t):
    verificar_limite(base, t)
    monkeypatch.setattr(calibrar, "limite_de_erro", sabado_ref)
    with pytest.raises(AssertionError):
        verificar_limite(base, t)


def test_grupos_por_horizonte_e_nivel_recente(base):
    niveis = {0: 0, 0.25: 1, 10: 1, 10.25: 2}
    antigas = [l for h in (1, 2) for n in niveis for l in passadas(ESTREITO, h=h, nivel=n)]
    _, registro = calibradas(base, antigas)
    assert registro["erros"] == {(h, faixa): 52 * list(niveis.values()).count(faixa)
                                 for h in (1, 2) for faixa in (0, 1, 2)}
    # erro de um grupo não mexe em linha de outro
    novas = atual(h=1, nivel=0) + atual(h=2, nivel=0) + atual(h=1, nivel=500)
    saida, registro = calibradas(base, passadas(ESTREITO, h=1, nivel=0), novas)
    assert saida[0] != novas[0] and saida[1:] == novas[1:]
    assert registro["erros"] == {(1, 0): 52, (2, 0): 0, (1, 2): 0}


def test_alvo_sem_valor_na_idade_10_fica_de_fora(tmp_path):
    ultimo = date(2024, 12, 21)
    dados, raiz = montar(tmp_path, faltando=[ultimo - SEIS])
    a = Arquivo(dados, cenario="revisado", raiz=raiz)
    antigas = passadas(ESTREITO, geo=RIO)
    _, registro = calibrar.calibrar(antigas, atual(), a, T, com_minimo(protocolo.carregar_modelos(raiz), 20))
    assert registro["ultima"] == ultimo - SEMANA and registro["erros"] == {(1, 2): 52}


def test_sem_erro_nenhum_e_sem_mudar_a_entrada(base):
    novas = atual()
    saida, registro = calibradas(base, [], novas)
    assert saida == novas and saida[0] is not novas[0]
    assert registro == {"data": T, "primeira": None, "ultima": None, "erros": {(1, 2): 0}}
    antigas = passadas(ESTREITO)
    copias = copy.deepcopy((antigas, novas))
    saida, _ = calibradas(base, antigas, novas)
    assert (antigas, novas) == copias and saida != novas
    assert set(saida[0]) == set(novas[0])


# --- o caminho do lote: várias datas sobre uma preparação só


def data_a_data(linhas_passadas, linhas_de_t, a, t, regras):
    """A calibração como era antes do Calibrador, para uma data: tudo refeito das linhas passadas."""
    r = regras["calibracao"]

    def grupo(linha):
        return linha["h"], bisect_left(r["grupos_nivel"], linha["nivel_recente"])

    referencias, limite, vistos, elegiveis = Referencias(a), calibrar.limite_de_erro(t), {}, []
    for l in linhas_passadas:
        if l["sabado_alvo"] <= limite:
            chave = (l["geocodigo"], l["sabado_alvo"])
            if chave not in vistos:
                vistos[chave] = referencias.observado(chave[0], chave[1] - SEIS)
            if vistos[chave] is not None:
                elegiveis.append((l, vistos[chave]))
    semanas = set(sorted({l["sabado_alvo"] for l, _ in elegiveis})[-r["janela_semanas"]:])
    elegiveis = [(l, y) for l, y in elegiveis if l["sabado_alvo"] in semanas]

    amostras = {grupo(l): [] for l in linhas_de_t}
    for l, y in elegiveis:
        amostras.setdefault(grupo(l), []).append((l["quantis"], log1p(y)))
    ajustes = {}
    for chave, amostra in amostras.items():
        n = len(amostra)
        if n < r["minimo"] or not n:
            continue
        for cobertura in r["coberturas"]:
            baixo, alto = calibrar._indices(cobertura)
            erros = sorted(max(log1p(q[baixo]) - y, y - log1p(q[alto])) for q, y in amostra)
            ajustes[chave, cobertura] = erros[min(ceil(round((n + 1) * cobertura, 6)), n) - 1]
    saida = []
    for l in linhas_de_t:
        q = list(l["quantis"])
        mediana = log1p(q[calibrar.MEDIANA])
        for cobertura in r["coberturas"]:
            if ajuste := ajustes.get((grupo(l), cobertura), 0):
                baixo, alto = calibrar._indices(cobertura)
                q[baixo] = min(log1p(l["quantis"][baixo]) - ajuste, mediana)
                q[alto] = max(log1p(l["quantis"][alto]) + ajuste, mediana)
                q[baixo], q[alto] = (round(max(expm1(v), 0.0), 6) for v in (q[baixo], q[alto]))
        saida.append(l | {"quantis": sorted(q)})
    dias = [l["sabado_alvo"] for l, _ in elegiveis]
    return saida, {"data": t, "primeira": min(dias, default=None), "ultima": max(dias, default=None),
                   "erros": {chave: len(amostra) for chave, amostra in sorted(amostras.items())}}


def unidade_sintetica(sabados, semente):
    """Linhas de uma unidade, na ordem das datas: dois municípios, h de 1 a 4 e níveis das três faixas."""
    rnd = random.Random(semente)
    return [linha(geo, h, s + h * SEMANA, sorted(round(rnd.uniform(0, 300), 6) for _ in range(9)),
                  rnd.choice([0, 5.0, 40.0]))
            for s in sabados for geo in (RIO, ANGRA) for h in (1, 2, 3, 4)]


@pytest.mark.parametrize("com_anterior", [True, False], ids=["com_anterior", "sem_temporada_anterior"])
def test_a_unidade_inteira_sai_igual_a_calibrar_data_a_data(tmp_path, monkeypatch, com_anterior):
    # uma semana sem observado, janela que corta, grupos abaixo do mínimo no começo e acima no fim
    buraco = date(2024, 8, 17)
    dados, raiz = montar(tmp_path, faltando=[buraco - SEIS])
    a = Arquivo(dados, raiz=raiz)
    regras = com_minimo(protocolo.carregar_modelos(raiz), 12)
    regras["calibracao"]["janela_semanas"] = 20
    anteriores = unidade_sintetica([date(2023, 10, 7) + k * SEMANA for k in range(52)], 1)
    atuais = unidade_sintetica([date(2024, 10, 5) + k * SEMANA for k in range(45)], 2)
    anterior, u = (Unidade("lightgbm", "pequeno", False, "central", "central", 0, t) for t in ("2023-24", "2024-25"))
    monkeypatch.setattr(unidades, "ler_unidade", lambda qual, dados: atuais if qual == u else anteriores)
    passadas = (anteriores if com_anterior else []) + atuais

    linhas, registros = [], []
    for sabado in sorted({l["sabado_ref"] for l in atuais}):
        do_dia = [l for l in atuais if l["sabado_ref"] == sabado]
        novas, registro = data_a_data(passadas, do_dia, a, sabado + TERCA, regras)
        linhas += novas
        registros.append(registro)
    vistos = {}
    for _ in range(2):  # a segunda volta usa o observado guardado
        saida = unidades.calibrar_unidade(u, anterior if com_anterior else None, a, dados, regras, vistos)
        assert repr(saida) == repr((linhas, registros))
    assert not com_anterior or vistos["central", 0][RIO, buraco] is None

    contagens = [n for r in registros for n in r["erros"].values()]
    assert min(contagens) < 12 <= max(contagens)
    assert linhas != atuais
    janelas = [(r["ultima"] - r["primeira"]).days // 7 + 1 for r in registros if r["ultima"]]
    assert max(janelas) >= 20  # a janela chegou a encher e cortar o mais antigo


def test_datas_fora_de_ordem_dao_o_mesmo(base):
    a, regras = base
    regras = com_minimo(regras, 20)
    antigas = passadas(ESTREITO, semanas=90)
    preparadas = calibrar.Calibrador(antigas, a, regras)
    for t in (T, T - 20 * SEMANA, T - 5 * SEMANA, DOMINGO):
        assert preparadas.calibrar(atual(t), t) == data_a_data(antigas, atual(t), a, t, regras)


def test_o_observado_posterior_ao_limite_nem_e_lido(base, monkeypatch):
    a, regras = base
    lidos, original = [], calibrar.Referencias.observado
    monkeypatch.setattr(calibrar.Referencias, "observado",
                        lambda self, geo, domingo: lidos.append(domingo + SEIS) or original(self, geo, domingo))
    preparadas = calibrar.Calibrador(passadas(ESTREITO, semanas=90), a, regras)
    for t in (T - 8 * SEMANA, T):
        preparadas.calibrar(atual(t), t)
        assert lidos and max(lidos) <= calibrar.limite_de_erro(t)
    assert len(lidos) == len(set(lidos))
