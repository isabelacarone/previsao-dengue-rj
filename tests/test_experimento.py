"""Unidades, disputa e travas do lote, com dado sintético. Nada aqui é dado real.

A raiz de cada teste é um repositório git com as regras reduzidas, e a proveniência é a de verdade: o código
que roda é o do projeto, e os arquivos vigiados são os da raiz sintética.
"""
import ast
import io
import json
import re
import shutil
import sys
from datetime import date, datetime, timedelta

import pytest
from sintetico import GEOS, RIO, montar
from test_protocolo import commitar, git

pytest.importorskip("lightgbm")

from previsao import avaliar, experimento, protocolo, unidades
from previsao.arquivo import Arquivo, sabado_ref
from previsao.referencias import Referencias
from previsao.unidades import Unidade

TEMPORADA = "2024-25"


def reduzir(raiz):
    """Um tamanho, sem Fourier, uma semente na disputa e uma temporada anterior."""
    caminho = raiz / "modelos.toml"
    texto = caminho.read_text(encoding="utf-8")
    texto = re.sub(r"(?ms)^\[lightgbm\.tamanhos\.grande\].*?(?=^\[arima\])", "", texto)
    for chave, valor in (("fourier", "[0]"), ("disputa", "[0]"), ("comparacoes", "[0]"), ("escolhido", "[0, 1]"),
                         ("temporadas_anteriores", "1")):
        texto = re.sub(rf"(?m)^{chave} = .*$", f"{chave} = {valor}", texto)
    caminho.write_text(texto, encoding="utf-8")


def preparar(pasta, **opcoes):
    """(dados, raiz): a raiz é um repositório com tudo commitado."""
    dados, raiz = montar(pasta, **opcoes)
    reduzir(raiz)
    (raiz / "previsao").mkdir()
    for nome in ("unidades", "prever"):
        (raiz / f"previsao/{nome}.py").write_bytes(b"X = 1\n")
    (raiz / "LEIAME.md").write_bytes(b"documento\n")
    git(raiz, "init", "-q")
    git(raiz, "config", "core.autocrlf", "false")
    commitar(raiz, "inicial")
    return dados, raiz


def copiar(base, destino):
    """Cópia própria da pasta dados e do repositório já montados."""
    saida = []
    for pasta in base:
        saida.append(destino / pasta.name)
        shutil.copytree(pasta, saida[-1])
    return tuple(saida)


@pytest.fixture(scope="module")
def pronta(tmp_path_factory):
    return preparar(tmp_path_factory.mktemp("pronta"))


def lgbm(**outros):
    return Unidade(**{"modelo": "lightgbm", "tamanho_ou_k": "pequeno", "clima": False, "tratamento": "central",
                      "cenario": "central", "semente": 0, "temporada": TEMPORADA} | outros)


def arima(**outros):
    return lgbm(**{"modelo": "autoarima", "tamanho_ou_k": 0} | outros)


def rodar(u, dados, raiz):
    unidades.esquecer()
    return unidades.rodar_unidade(u, dados, raiz)


def sha_de(raiz):
    return protocolo.proveniencia_modelos(raiz)["sha256_vigiados"]


# --- unidade


def test_rodar_duas_vezes_nao_recalcula(pronta, tmp_path, monkeypatch):
    dados, raiz = copiar(pronta, tmp_path)
    u = lgbm()
    assert rodar(u, dados, raiz) is not None
    csv, registro = unidades.arquivos(u, dados)
    antes = csv.read_bytes(), registro.read_bytes()
    monkeypatch.setattr(unidades, "calcular", lambda *a, **k: pytest.fail("recalculou"))
    assert rodar(u, dados, raiz) is None
    assert (csv.read_bytes(), registro.read_bytes()) == antes

    feito = json.loads(registro.read_text(encoding="utf-8"))
    assert feito["proveniencia"]["sha256_vigiados"] == sha_de(raiz)
    assert feito["fontes"] and feito["reservas"] == [] and feito["segundos"] >= 0
    linhas = unidades.ler_unidade(u, dados)
    agenda = unidades.datas([TEMPORADA], [1, 2, 3, 4])
    assert len(linhas) == len(GEOS) * sum(map(len, agenda.values()))
    assert {l["referencia"] for l in linhas} == {"lightgbm"}
    assert all(l["quantis"] == sorted(l["quantis"]) and l["ponto"] == l["quantis"][4] for l in linhas)


@pytest.mark.parametrize("estrago", ["sem_json", "outro_csv", "outros_vigiados"])
def test_unidade_incompleta_ou_velha_e_refeita(pronta, tmp_path, estrago):
    dados, raiz = copiar(pronta, tmp_path)
    u = lgbm()
    rodar(u, dados, raiz)
    csv, registro = unidades.arquivos(u, dados)
    bons = csv.read_bytes()
    if estrago == "sem_json":
        registro.unlink()
    elif estrago == "outro_csv":
        csv.write_bytes(bons + b"\0")
    else:
        feito = json.loads(registro.read_text(encoding="utf-8"))
        feito["proveniencia"]["sha256_vigiados"] = "0" * 64
        registro.write_text(json.dumps(feito), encoding="utf-8")
    assert not unidades.vale(u, dados, sha_de(raiz))
    assert rodar(u, dados, raiz) is not None
    assert unidades.vale(u, dados, sha_de(raiz)) and csv.read_bytes() == bons


def test_so_o_codigo_vigiado_invalida(pronta, tmp_path):
    dados, raiz = copiar(pronta, tmp_path)
    u = lgbm()
    rodar(u, dados, raiz)
    sha = sha_de(raiz)

    (raiz / "LEIAME.md").write_bytes(b"outro documento\n")
    commitar(raiz, "docs")
    (raiz / "previsao/prever.py").write_bytes(b"X = 2\n")  # nem commitado precisa estar
    assert sha_de(raiz) == sha and unidades.vale(u, dados, sha_de(raiz))
    assert rodar(u, dados, raiz) is None

    (raiz / "previsao/unidades.py").write_bytes(b"X = 2\n")
    commitar(raiz, "codigo")
    assert not unidades.vale(u, dados, sha_de(raiz))


def test_regra_mudada_no_meio_da_unidade_nao_deixa_unidade(pronta, tmp_path, monkeypatch):
    dados, raiz = copiar(pronta, tmp_path)
    u, calcular = lgbm(), unidades.calcular

    def com_mudanca(*args, **opcoes):
        saida = calcular(*args, **opcoes)
        (raiz / "previsao/unidades.py").write_bytes(b"X = 3\n")
        return saida

    monkeypatch.setattr(unidades, "calcular", com_mudanca)
    with pytest.raises(unidades.Mudou):
        rodar(u, dados, raiz)
    assert not unidades.arquivos(u, dados)[1].exists()


def test_executar_para_quando_um_vigiado_fica_sujo(pronta, tmp_path, capsys):
    dados, raiz = copiar(pronta, tmp_path)
    registro = protocolo.proveniencia_modelos(raiz)
    lista = [lgbm(), lgbm(semente=1)]

    def sujo():
        (raiz / "modelos.toml").write_bytes((raiz / "modelos.toml").read_bytes() + b"# mudou\n")
        return protocolo.proveniencia_modelos(raiz)

    with pytest.raises(unidades.Mudou):
        unidades.executar(lista, dados, raiz, registro, processos=1, conferir=sujo)
    assert not unidades.arquivos(lista[1], dados)[1].exists()
    saida = capsys.readouterr().out
    assert re.fullmatch(rf"unidade 1 de 2: {re.escape(lista[0].chave)}, \d+ s\n", saida)


def test_executar_em_dois_processos(pronta, tmp_path, capsys):
    dados, raiz = copiar(pronta, tmp_path)
    registro = protocolo.proveniencia_modelos(raiz)
    lista = [lgbm(), lgbm(clima=True), lgbm()]
    unidades.executar(lista, dados, raiz, registro, processos=2)
    assert all(unidades.vale(u, dados, registro["sha256_vigiados"]) for u in lista)
    assert capsys.readouterr().out.count(" de 2: ") == 2


def test_autoarima_sai_com_o_nivel_recente_do_lightgbm_e_calibra(pronta, tmp_path):
    dados, raiz = copiar(pronta, tmp_path)
    for u in (lgbm(), arima(clima=True)):
        rodar(u, dados, raiz)
    niveis = [{(l["geocodigo"], l["h"], l["sabado_ref"]): l["nivel_recente"] for l in unidades.ler_unidade(u, dados)}
              for u in (lgbm(), arima(clima=True))]
    assert niveis[0] == niveis[1] and len(niveis[0]) > 0 and any(niveis[0].values())

    regras = protocolo.carregar_modelos(raiz)
    regras["calibracao"]["minimo"] = 5
    brutas = unidades.ler_unidade(arima(clima=True), dados)
    linhas, registros = unidades.calibrar_unidade(arima(clima=True), None, Arquivo(dados, raiz=raiz), dados, regras)
    chaves = ("referencia", "geocodigo", "h", "sabado_alvo")
    assert [[l[c] for c in chaves] for l in linhas] == [[l[c] for c in chaves] for l in brutas]
    assert {l["referencia"] for l in linhas} == {"autoarima"}
    assert any(a["quantis"] != b["quantis"] for a, b in zip(linhas, brutas))
    assert len(registros) == len(unidades.datas([TEMPORADA], [1, 2, 3, 4])) and any(registros[-1]["erros"].values())


def test_calcular_ate_uma_data_nao_grava(pronta):
    dados, raiz = pronta
    agenda = list(unidades.datas([TEMPORADA], [1, 2, 3, 4]))
    unidades.esquecer()
    saida = unidades.rodar_unidade(lgbm(), dados, raiz, ate=agenda[9])
    assert {l["sabado_ref"] for l in saida["linhas"]} == {t - unidades.TERCA for t in agenda[:10]}
    assert saida["ajustes"] == 2  # reajuste nas datas 0 e 8
    assert not (dados / "previsoes").exists()


def test_tratamento_normalizado():
    assert lgbm(tratamento="otimista") == lgbm(tratamento="central")
    assert lgbm(tratamento="otimista").chave == lgbm(tratamento="central").chave
    assert lgbm(tratamento="otimista", cenario="lenta") != lgbm(tratamento="central", cenario="lenta")
    assert lgbm(tratamento="central", cenario="revisado") == lgbm(tratamento="nao", cenario="revisado")


def test_doenca_no_arquivo(pronta):
    dados, raiz = pronta
    t = date(2025, 3, 4)
    padrao, dengue = Arquivo(dados, raiz=raiz), Arquivo(dados, raiz=raiz, doenca="dengue")
    assert dengue.serie(RIO, t) == padrao.serie(RIO, t) and dengue.fontes(t) == padrao.fontes(t)


def test_datas_iguais_as_de_avaliar():
    temporadas = [f"{a}-{(a + 1) % 100:02d}" for a in range(2020, 2026)]
    assert unidades.datas(temporadas, [1, 2, 3, 4]) == avaliar.datas(temporadas, [1, 2, 3, 4])


# --- lista vigiada


def alcancados(*inicio):
    """Módulos de previsao importados a partir desses, inclusive os de dentro de funções."""
    vistos, fila = set(), ["__init__", *inicio]
    while fila:
        nome = fila.pop()
        caminho = protocolo.RAIZ / f"previsao/{nome}.py"
        if nome in vistos:
            continue
        vistos.add(nome)
        if not caminho.exists():
            continue
        for no in ast.walk(ast.parse(caminho.read_text(encoding="utf-8"))):
            if isinstance(no, ast.ImportFrom) and no.module == "previsao":
                fila += [a.name for a in no.names]
            elif isinstance(no, ast.ImportFrom) and no.module.startswith("previsao."):
                fila.append(no.module.split(".")[1])
            elif isinstance(no, ast.Import):
                fila += [a.name.split(".")[1] for a in no.names if a.name.startswith("previsao.")]
    return vistos


def fora_da_lista(nomes, vigiados):
    return {n for n in nomes if f"previsao/{n}.py" not in vigiados}


def test_tudo_que_o_lote_importa_e_vigiado():
    nomes = alcancados("unidades", "experimento")
    assert {"unidades", "modelo_arima", "modelo_lgbm", "calibrar", "arquivo", "relatorio_dados", "regra"} <= nomes
    assert fora_da_lista(nomes, protocolo.VIGIADOS_MODELOS) == set()
    assert not {"avaliar", "prever"} & nomes
    sem = tuple(v for v in protocolo.VIGIADOS_MODELOS if v != "previsao/calibrar.py")
    assert fora_da_lista(nomes, sem) == {"calibrar"}


# --- disputa

DISPUTADA = "2023-24"
T_S = min(unidades.datas([DISPUTADA], [1, 2, 3, 4]))


def rodar_disputa(dados, raiz):
    modelos = protocolo.carregar_modelos(raiz)
    registro = protocolo.proveniencia_modelos(raiz)
    lista = experimento.unidades_de_disputa(modelos, [DISPUTADA])
    unidades.executar(lista, dados, raiz, registro, processos=4)
    return dados, raiz, modelos


@pytest.fixture(scope="module")
def limpa(tmp_path_factory):
    return rodar_disputa(*preparar(tmp_path_factory.mktemp("limpa")))


@pytest.fixture(scope="module")
def envenenada(tmp_path_factory):
    """Tudo o que é posterior a t_S vira um número absurdo, inclusive o total do histórico."""
    return rodar_disputa(*preparar(tmp_path_factory.mktemp("veneno"), envenenado=True, t=T_S))


def escolha(pasta):
    return experimento.disputar(*pasta, [DISPUTADA])


def pelo_total(referencias, geo, sabado_alvo, corte):
    """A disputa errada de propósito: o total final, sem corte."""
    return referencias.arquivo.total(geo, sabado_alvo - experimento.SEIS)


def test_nada_posterior_a_t_S_muda_a_escolha(limpa, envenenada):
    certa = escolha(limpa)
    assert escolha(envenenada) == certa
    entrada = certa[DISPUTADA]
    assert entrada["t_S"] == str(T_S) and entrada["temporadas_usadas"] == ["2022-23"]
    assert date.fromisoformat(entrada["corte_da_verdade"]) < T_S
    assert len(entrada["candidatos"]) == 8 and all(c["nota"] > 0 for c in entrada["candidatos"])
    assert entrada["escolhido"] in entrada["melhor"].values()
    # a temporada disputada tem alvos depois de t_S: sem eles o veneno não provaria nada
    linhas = unidades.ler_unidade(lgbm(temporada="2022-23"), limpa[0])
    assert max(l["sabado_alvo"] for l in linhas) > sabado_ref(T_S)


def test_disputa_pontuada_com_o_total_e_acusada(limpa, envenenada, monkeypatch):
    certa = escolha(limpa)
    monkeypatch.setattr(experimento, "_verdade", pelo_total)
    errada = escolha(limpa)
    assert errada != certa  # o total difere do que se via na idade 10
    assert escolha(envenenada) != errada


def test_verdade_so_ate_o_corte_e_sem_o_total(limpa, monkeypatch):
    dados, raiz, _ = limpa
    a = Arquivo(dados, raiz=raiz)
    referencias = Referencias(a)
    corte = sabado_ref(T_S) - experimento.IDADE
    assert experimento._verdade(referencias, RIO, corte + timedelta(weeks=1), corte) is None
    y = experimento._verdade(referencias, RIO, corte, corte)
    assert y == a.valor(RIO, corte - experimento.SEIS, T_S) < a.total(RIO, corte - experimento.SEIS)


def test_empate_vai_para_o_mais_simples():
    modelos = protocolo.carregar_modelos()

    def c(modelo, k, clima=False, tratamento="nao"):
        return {"modelo": modelo, "tamanho_ou_k": k, "clima": clima, "tratamento": tratamento}

    def melhor(*notas):
        return experimento._melhor(list(notas), modelos)

    simples = c("lightgbm", "pequeno")
    assert melhor((c("lightgbm", "pequeno", clima=True), 1.0), (simples, 1.0 + 1e-7)) == simples
    assert melhor((c("lightgbm", "pequeno", tratamento="central"), 1.0), (simples, 1.0)) == simples
    assert melhor((c("lightgbm", "grande"), 1.0), (simples, 1.0)) == simples
    assert melhor((c("autoarima", 2), 1.0), (c("autoarima", 0), 1.0)) == c("autoarima", 0)
    assert melhor((simples, 1.0), (c("autoarima", 0), 1.0)) == c("autoarima", 0)
    # a ordem é essa: sem clima vale mais que sem tratamento
    tratado = c("lightgbm", "pequeno", tratamento="central")
    assert melhor((c("lightgbm", "pequeno", clima=True), 1.0), (tratado, 1.0)) == tratado
    # diferença que não é empate fica com a menor nota
    assert melhor((c("lightgbm", "grande", True, "central"), 1.0), (simples, 1.00001))["tamanho_ou_k"] == "grande"


# --- o que o lote roda


def test_unidades_de_teste_e_sementes():
    regras, modelos = protocolo.carregar(), protocolo.carregar_modelos()
    melhor = {"lightgbm": {"modelo": "lightgbm", "tamanho_ou_k": "grande", "clima": True, "tratamento": "central"},
              "autoarima": {"modelo": "autoarima", "tamanho_ou_k": 2, "clima": False, "tratamento": "nao"}}
    lista = experimento.unidades_de_teste(regras, modelos, {"2024-25": {"melhor": melhor,
                                                                        "escolhido": melhor["lightgbm"]}})
    assert len(lista) == len(set(lista)) and {u.temporada for u in lista} == {"2023-24", "2024-25"}

    def sementes(**filtro):
        return {u.semente for u in lista if all(getattr(u, c) == v for c, v in filtro.items())}

    dez, tres = set(range(10)), {0, 1, 2}
    for cenario in ("central", "rapida", "lenta"):
        assert sementes(modelo="lightgbm", clima=True, tratamento="central", cenario=cenario) == dez
        assert sementes(modelo="lightgbm", clima=True, tratamento="nao", cenario=cenario) == tres
        assert sementes(modelo="autoarima", clima=False, tratamento="nao", cenario=cenario) == tres
        assert sementes(modelo="autoarima", clima=False, tratamento="central", cenario=cenario) == tres
    for modelo, clima, tratamento in (("lightgbm", False, "central"), ("autoarima", True, "nao")):
        trocado = [u for u in lista if (u.modelo, u.clima, u.tratamento) == (modelo, clima, tratamento)]
        assert {u.cenario for u in trocado} == {"central"} and {u.semente for u in trocado} == tres
    assert {u.cenario for u in lista if u.tratamento == "otimista"} == {"rapida", "lenta"}
    assert sementes(cenario="revisado") == {0}
    # por temporada: LightGBM 30 + 9 + 3 + 6 + 1 e AutoARIMA 9 + 9 + 3 + 6 + 1
    assert len(lista) == 2 * (49 + 28)


def falso_relatar(chamadas):
    def relatar(dados, raiz, proveniencia):
        chamadas.append(proveniencia["sha256_vigiados"])

    return relatar


def test_disputa_das_quatro_temporadas_vem_antes_do_teste(pronta, tmp_path, monkeypatch):
    dados, raiz = copiar(pronta, tmp_path)
    modelos = protocolo.carregar_modelos(raiz)
    disputadas = ["2023-24", "2024-25", "2025-26", "2026-27"]
    passos = []
    melhor = {m: {"modelo": m, "tamanho_ou_k": k, "clima": False, "tratamento": "nao"}
              for m, k in (("lightgbm", "pequeno"), ("autoarima", 0))}

    def disputar(dados, raiz, modelos, pedidas):
        passos.append(("disputa", pedidas))
        return {s: {"melhor": melhor, "escolhido": melhor["lightgbm"]} for s in pedidas}

    monkeypatch.setattr(experimento, "disputar", disputar)
    assert experimento.lote(dados, 1, raiz=raiz, executar=lambda lista, *a: passos.append(("executar", lista)),
                            relatar=falso_relatar([])) == 0
    assert [p for p, _ in passos] == ["executar", "disputa", "executar"] and passos[1][1] == disputadas
    primeiras = passos[0][1]
    assert primeiras == experimento.unidades_de_disputa(modelos, disputadas)
    assert {u.temporada for u in primeiras} == {f"{a}-{a - 1999}" for a in range(2022, 2026)}
    assert len(primeiras) == 8 * 4


def test_temporadas_de_disputa_das_regras_de_verdade():
    modelos = protocolo.carregar_modelos()
    disputadas = experimento.temporadas_disputadas(protocolo.carregar(), modelos)
    assert disputadas == ["2023-24", "2024-25", "2025-26", "2026-27"]
    assert experimento.temporadas_de_disputa(modelos, disputadas) == [f"{a}-{a - 1999}" for a in range(2020, 2026)]
    assert len(experimento.candidatos(modelos)) == 16
    assert len(experimento.unidades_de_disputa(modelos, disputadas)) == 16 * 6 * 3


# --- lote, piloto e doença


@pytest.fixture(scope="module")
def feito(tmp_path_factory):
    """Um lote inteiro, uma temporada disputada, com um relatório de mentira."""
    dados, raiz = preparar(tmp_path_factory.mktemp("feito"))
    chamadas = []
    with pytest.MonkeyPatch.context() as m:
        saida = io.StringIO()
        m.setattr(sys, "stdout", saida)
        codigo = experimento.lote(dados, 4, raiz=raiz, temporadas=[DISPUTADA], relatar=falso_relatar(chamadas))
    return dados, raiz, codigo, saida.getvalue(), chamadas


def test_lote_nao_mostra_nota_nem_previsao(feito):
    dados, raiz, codigo, saida, chamadas = feito
    assert codigo == 0 and len(chamadas) == 1
    assert saida and all(re.fullmatch(r"unidade \d+ de \d+: \S+, \d+ s", l) for l in saida.splitlines())
    assert "wis" not in saida.lower()

    selecao = json.loads((dados / "derivados/modelos/selecao.json").read_text(encoding="utf-8"))
    registro = protocolo.proveniencia_modelos(raiz)
    assert selecao["sha256_vigiados"] == registro["sha256_vigiados"] == chamadas[0]
    assert selecao["sha256_modelos"] == registro["sha256_modelos"] and selecao["commit"] == registro["commit_codigo"]
    for entrada in selecao["temporadas"].values():
        assert entrada["temporadas_usadas"] == ["2022-23"] and entrada["corte_da_verdade"] < entrada["t_S"]
    modelos = protocolo.carregar_modelos(raiz)
    lista = experimento.unidades_de_disputa(modelos, [DISPUTADA])
    lista += experimento.unidades_de_teste(protocolo.carregar(raiz), modelos, selecao["temporadas"])
    assert all(unidades.vale(u, dados, registro["sha256_vigiados"]) for u in lista)


def test_lote_retomado_nao_refaz(feito, tmp_path, monkeypatch, capsys):
    dados, raiz = copiar(feito[:2], tmp_path)
    selecao = dados / "derivados/modelos/selecao.json"
    antes = selecao.read_bytes()
    monkeypatch.setattr(unidades, "calcular", lambda *a, **k: pytest.fail("recalculou"))
    monkeypatch.setattr(experimento, "disputar", lambda *a: pytest.fail("disputou de novo"))
    assert experimento.lote(dados, 1, raiz=raiz, temporadas=[DISPUTADA], relatar=falso_relatar([])) == 0
    assert selecao.read_bytes() == antes and capsys.readouterr().out == ""


@pytest.mark.parametrize("modo", ["lote", "piloto"])
def test_doenca_sem_modelo_nem_abre_os_dados(pronta, tmp_path, monkeypatch, capsys, modo):
    monkeypatch.setattr(experimento, "Arquivo", lambda *a, **k: pytest.fail("abriu os dados"))
    monkeypatch.setattr(unidades, "Arquivo", lambda *a, **k: pytest.fail("abriu os dados"))
    dados = tmp_path / "nao-existe"
    assert getattr(experimento, modo)(dados, raiz=pronta[1], doenca="chikungunya") == 6
    assert capsys.readouterr().out == "não há modelo treinado para chikungunya\n" and not dados.exists()


def test_doenca_pela_linha_de_comando(tmp_path, capsys):
    assert experimento.principal(["lote", "--doenca", "chikungunya", "--dados", str(tmp_path / "x")]) == 6
    assert not (tmp_path / "x").exists()


def test_piloto_nao_grava_nada(pronta, tmp_path, capsys):
    dados, raiz = copiar(pronta, tmp_path)
    (raiz / "modelos.toml").write_bytes((raiz / "modelos.toml").read_bytes() + b"# sem commit\n")
    antes = sorted(dados.rglob("*"))
    assert experimento.piloto(dados, 1, raiz=raiz, temporadas=[DISPUTADA, "2026-27"],
                              agora=datetime(2027, 1, 1, 10)) == 0
    assert sorted(dados.rglob("*")) == antes
    saida = capsys.readouterr().out
    assert "wis" not in saida.lower() and "quanti" not in saida.lower()
    for trecho in ("LightGBM", "AutoARIMA", "soma", "mesma configuração", "diferente em cada uma",
                   "a cada 8 semanas", "a cada 13 semanas", "selecao.json", "2027-01-01"):
        assert trecho in saida
