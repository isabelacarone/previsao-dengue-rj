import platform
import subprocess

import pytest

from previsao import protocolo, regra


def git(raiz, *args):
    opcoes = ["-c", "user.name=Teste", "-c", "user.email=teste@example.com", "-c", "commit.gpgsign=false",
              "-c", "core.autocrlf=false"]
    return subprocess.run(["git", *opcoes, *args], cwd=raiz, capture_output=True, text=True, check=True).stdout.strip()


def commitar(raiz, mensagem):
    git(raiz, "add", "-A")
    git(raiz, "commit", "-m", mensagem)


def repositorio(raiz, fim_de_linha=b"\n"):
    (raiz / "previsao").mkdir(parents=True)
    (raiz / "previsao/modulo.py").write_bytes(b"X = 1\n")
    (raiz / "baixar.py").write_bytes(b"Y = 1\n")
    (raiz / "municipios_rj.csv").write_bytes(b"slug,geocodigo\n")
    (raiz / "protocolo.toml").write_bytes(fim_de_linha.join([b"versao = 1", b'alvo = "casos"', b""]))
    git(raiz, "init", "-q")
    commitar(raiz, "inicial")
    return raiz


def test_carregar_e_niveis():
    p = protocolo.carregar()
    assert p["versao"] == 1 and p["alvo"] == "casos"
    assert protocolo.NIVEIS == (0.025, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.975)
    assert p["referencias"]["niveis"] == list(protocolo.NIVEIS)


def test_temporadas_iguais_as_da_regra():
    p = protocolo.carregar()
    assert tuple(p["temporadas"]["teste"]) == regra.TEMPORADAS_TESTE
    assert tuple(p["faixas"]["zeros_temporadas"]) == regra.TEMPORADAS_TREINO


def test_curvas_de_atraso_bem_formadas():
    atraso = protocolo.carregar()["atraso"]
    for cenario in atraso["cenarios"]:
        curva = atraso[cenario]
        assert len(curva["idades"]) == len(curva["vistos"])
        assert curva["idades"] == sorted(set(curva["idades"]))
        assert curva["vistos"] == sorted(curva["vistos"]) and curva["vistos"][-1] == 1.0


def test_proveniencia_com_tudo_commitado(tmp_path):
    raiz = repositorio(tmp_path)
    (raiz / "fora.txt").write_text("fora dos caminhos vigiados")
    origem = protocolo.proveniencia(raiz)
    assert origem["commit_codigo"] == git(raiz, "rev-parse", "HEAD")
    assert origem["commits_protocolo"] == [origem["commit_codigo"]]
    assert len(origem["sha256_protocolo"]) == 64
    assert origem["python"] == platform.python_version()


@pytest.mark.parametrize("caminho", ["previsao/modulo.py", "previsao/novo.py", "previsao/sub/novo.py",
                                     "protocolo.toml", "baixar.py", "municipios_rj.csv"])
def test_arvore_suja_e_recusada(tmp_path, caminho):
    raiz = repositorio(tmp_path)
    arquivo = raiz / caminho
    arquivo.parent.mkdir(exist_ok=True)
    arquivo.write_bytes(b"Z = 2\n")
    with pytest.raises(RuntimeError, match=caminho):
        protocolo.proveniencia(raiz)


def test_mudanca_no_indice_e_recusada(tmp_path):
    raiz = repositorio(tmp_path)
    (raiz / "baixar.py").write_bytes(b"Y = 2\n")
    git(raiz, "add", "baixar.py")
    with pytest.raises(RuntimeError, match="baixar.py"):
        protocolo.proveniencia(raiz)


def test_sha256_ignora_o_fim_de_linha(tmp_path):
    lf = repositorio(tmp_path / "lf", b"\n")
    crlf = repositorio(tmp_path / "crlf", b"\r\n")
    assert (protocolo.proveniencia(lf)["sha256_protocolo"]
            == protocolo.proveniencia(crlf)["sha256_protocolo"])


def test_todos_os_commits_do_protocolo(tmp_path):
    raiz = repositorio(tmp_path)
    primeiro = git(raiz, "rev-parse", "HEAD")
    (raiz / "protocolo.toml").write_bytes(b"versao = 2\n")
    commitar(raiz, "muda o protocolo")
    segundo = git(raiz, "rev-parse", "HEAD")
    (raiz / "previsao/modulo.py").write_bytes(b"X = 2\n")
    commitar(raiz, "muda o código")
    origem = protocolo.proveniencia(raiz)
    assert origem["commits_protocolo"] == [segundo, primeiro]
    assert origem["commit_codigo"] == git(raiz, "rev-parse", "HEAD") != segundo


VERSOES = {"lightgbm": "4.7.0", "statsforecast": "2.1.1", "pandas": "2.3.3", "numpy": "2.5.5"}


@pytest.fixture
def versoes(monkeypatch):
    """Versões fingidas: a proveniência é testada sem depender do grupo modelos."""
    instaladas = dict(VERSOES)
    monkeypatch.setattr(protocolo.metadata, "version", instaladas.__getitem__)
    return instaladas


def repositorio_modelos(raiz, fim_de_linha=b"\n", com_regras=True):
    repositorio(raiz, fim_de_linha)
    (raiz / "previsao/atributos.py").write_bytes(fim_de_linha.join([b"A = 1", b""]))
    (raiz / "previsao/prever.py").write_bytes(b"P = 1\n")
    (raiz / "uv.lock").write_bytes(b"version = 1\n")
    if com_regras:
        linhas = [b"versao = 1", b"[bibliotecas]", *(f'{n} = "{v}"'.encode() for n, v in VERSOES.items()),
                  b"[tratamento]", b'curva = "central"', b"[disputa]", b'metrica = "wis_log calibrado"', b""]
        (raiz / "modelos.toml").write_bytes(fim_de_linha.join(linhas))
    commitar(raiz, "modelos")
    return raiz


def test_vigiados_das_referencias_nao_mudam():
    assert protocolo.VIGIADOS == ("previsao", "protocolo.toml", "baixar.py", "municipios_rj.csv")


def test_regras_dos_modelos():
    regras = protocolo.carregar_modelos()
    assert regras["versao"] == 1 and regras["doencas"]["treinadas"] == ["dengue"]
    assert regras["bibliotecas"] == VERSOES
    assert regras["veredito"]["por"] == "modelo"
    assert set(regras["sementes"]["escolhido"]) == set(protocolo.carregar()["atraso"]["sementes"])


@pytest.mark.parametrize(("antes", "depois", "chave"), [
    ("\nversao = 1", "\nversao = 2", "versao"),
    ('curva = "central"', 'curva = "lenta"', "tratamento.curva"),
    ('metrica = "wis_log calibrado"', 'metrica = "wis"', "disputa.metrica"),
    ('metrica = "wis_log calibrado"', "", "disputa.metrica"),
])
def test_valor_que_o_codigo_nao_implementa_e_recusado(tmp_path, antes, depois, chave):
    texto = (protocolo.RAIZ / "modelos.toml").read_text(encoding="utf-8")
    assert texto.count(antes) == 1
    (tmp_path / "modelos.toml").write_text(texto.replace(antes, depois), encoding="utf-8")
    with pytest.raises(RuntimeError, match=chave.replace(".", r"\.")):
        protocolo.carregar_modelos(tmp_path)


@pytest.mark.parametrize("caminho", ["modelos.toml", "uv.lock"])
def test_referencias_aceitam_arquivo_de_modelo_sujo(tmp_path, caminho):
    raiz = repositorio_modelos(tmp_path)
    (raiz / caminho).write_bytes(b"versao = 9\n")
    assert protocolo.proveniencia(raiz)["commit_codigo"] == git(raiz, "rev-parse", "HEAD")


def test_proveniencia_modelos_com_tudo_commitado(tmp_path, versoes):
    raiz = repositorio_modelos(tmp_path)
    origem = protocolo.proveniencia_modelos(raiz)
    assert origem["commit_codigo"] == git(raiz, "rev-parse", "HEAD")
    assert origem["commits_modelos"] == [origem["commit_codigo"]]
    assert len(origem["sha256_modelos"]) == len(origem["sha256_vigiados"]) == 64
    assert origem["bibliotecas"] == VERSOES
    assert protocolo.proveniencia(raiz).items() <= origem.items()


def test_proveniencia_modelos_recusa_regras_ausentes(tmp_path, versoes):
    with pytest.raises(RuntimeError, match="ainda não foi commitado"):
        protocolo.proveniencia_modelos(repositorio_modelos(tmp_path, com_regras=False))


def test_proveniencia_modelos_recusa_regras_sem_commit(tmp_path, versoes):
    raiz = repositorio_modelos(tmp_path, com_regras=False)
    (raiz / "modelos.toml").write_bytes(b"versao = 1\n")
    with pytest.raises(RuntimeError, match="modelos.toml"):
        protocolo.proveniencia_modelos(raiz)


@pytest.mark.parametrize("caminho", ["modelos.toml", "previsao/atributos.py", "uv.lock"])
def test_proveniencia_modelos_recusa_arquivo_modificado(tmp_path, versoes, caminho):
    raiz = repositorio_modelos(tmp_path)
    (raiz / caminho).write_bytes(b"versao = 9\n")
    with pytest.raises(RuntimeError, match=caminho):
        protocolo.proveniencia_modelos(raiz)


def test_proveniencia_modelos_aceita_o_que_o_lote_nao_importa(tmp_path, versoes):
    raiz = repositorio_modelos(tmp_path)
    (raiz / "previsao/prever.py").write_bytes(b"P = 2\n")
    assert protocolo.proveniencia_modelos(raiz)["commits_modelos"]


def test_proveniencia_modelos_recusa_outra_versao_instalada(tmp_path, versoes):
    raiz = repositorio_modelos(tmp_path)
    versoes["lightgbm"] = "4.6.0"
    with pytest.raises(RuntimeError, match="4.6.0"):
        protocolo.proveniencia_modelos(raiz)


def test_sha256_vigiados_so_muda_com_arquivo_da_lista(tmp_path, versoes):
    raiz = repositorio_modelos(tmp_path)
    antes = protocolo.proveniencia_modelos(raiz)["sha256_vigiados"]
    (raiz / "leia.md").write_bytes(b"documento\n")
    commitar(raiz, "documento")
    assert protocolo.proveniencia_modelos(raiz)["sha256_vigiados"] == antes
    (raiz / "previsao/atributos.py").write_bytes(b"A = 2\n")
    commitar(raiz, "codigo")
    assert protocolo.proveniencia_modelos(raiz)["sha256_vigiados"] != antes


def test_sha256_vigiados_ignora_o_fim_de_linha(tmp_path, versoes):
    lf = protocolo.proveniencia_modelos(repositorio_modelos(tmp_path / "lf", b"\n"))
    crlf = protocolo.proveniencia_modelos(repositorio_modelos(tmp_path / "crlf", b"\r\n"))
    assert lf["sha256_vigiados"] == crlf["sha256_vigiados"]
    assert lf["sha256_modelos"] == crlf["sha256_modelos"]
