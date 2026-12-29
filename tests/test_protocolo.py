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
