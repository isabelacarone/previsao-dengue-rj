"""refazer.py, com coletas inventadas e etapas falsas: nenhum teste roda o lote. Nada aqui é dado real."""
import hashlib
import json
import shutil
import stat

import duckdb
import pytest
from test_protocolo import commitar, git

import refazer
from previsao import protocolo

HISTORICO = protocolo.carregar()["historico"]
CLIMA, VELHO = "mosqlimate-clima-semanal-92/2026-12-28_000000", "mosqlimate-clima-semanal-92/2026-10-01_000000"
POPULACAO = "ibge-populacao/2026-12-28_000000"
ETAPAS = ["previsao.relatorio_dados", "previsao.base", "previsao.avaliar passado", "previsao.experimento lote",
          "previsao.experimento conferir", "resultados"]


def coleta(dados, chave, conteudo=b"1\n"):
    pasta = dados / "brutos" / chave
    pasta.mkdir(parents=True)
    (pasta / "a.csv").write_bytes(conteudo)
    item = {"arquivo": "a.csv", "sha256": hashlib.sha256(conteudo).hexdigest()}
    (pasta / "manifesto.json").write_text(json.dumps([item]), encoding="utf-8")
    return hashlib.sha256((pasta / "manifesto.json").read_bytes()).hexdigest()


@pytest.fixture
def raiz(tmp_path):
    pasta = tmp_path / "raiz"
    pasta.mkdir()
    shutil.copy(protocolo.RAIZ / "protocolo.toml", pasta)
    (pasta / ".gitignore").write_text("dados/\n", encoding="utf-8")
    (pasta / "README.md").write_text("documento\n", encoding="utf-8")
    (pasta / "codigo.py").write_text("X = 1\n", encoding="utf-8")
    git(pasta, "init", "-q")
    git(pasta, "config", "core.autocrlf", "false")
    commitar(pasta, "inicial")
    for chave in (f"infodengue-historico/{HISTORICO}", CLIMA, VELHO, POPULACAO):
        coleta(pasta / "dados", chave)
    return pasta


def base_parquet(caminho, valores):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect() as con:
        linhas = " UNION ALL ".join(f"SELECT {v} AS casos" for v in valores)
        con.execute(f"COPY ({linhas}) TO '{caminho.as_posix()}' (FORMAT parquet)")


def saidas(dados, valores=(1, 2), texto="tabela\n", commit="a"):
    """Todas as saídas que a comparação lê."""
    base_parquet(dados / "derivados/base/base.parquet", valores)
    for nome in (n for lista in refazer.SAIDAS.values() for n in lista):
        caminho = dados / nome
        caminho.parent.mkdir(parents=True, exist_ok=True)
        if nome.endswith("selecao.json"):
            caminho.write_text(json.dumps({"commit": commit, "escolha": 1}), encoding="utf-8")
        elif not nome.endswith(".parquet"):
            caminho.write_text(texto, encoding="utf-8")


def falso(feitas, codigos=None, **opcoes):
    """executar de mentira: anota a etapa, grava as saídas na pasta e devolve o código pedido."""
    def executar(pasta, argumentos):
        feitas.append(" ".join(argumentos).split(" --")[0])
        saidas(pasta / "dados", **opcoes)
        return (codigos or {}).get(feitas[-1], 0)
    return executar


def arvore(pasta, fora):
    return {c.relative_to(pasta).as_posix(): c.read_bytes() for c in pasta.rglob("*")
            if c.is_file() and fora not in c.parents and ".git" not in c.parts}


def test_roda_as_etapas_copia_so_o_citado_e_nao_toca_no_resto(raiz, capsys):
    saidas(raiz / "dados")
    (raiz / "dados/derivados/base/base.json").write_text(json.dumps(
        {"casos": HISTORICO, "clima": CLIMA.split("/")[1], "populacao": POPULACAO.split("/")[1]}), encoding="utf-8")
    pasta, feitas = raiz / "dados/refeito", []
    antes = arvore(raiz, pasta)
    assert refazer.completo(raiz, executar=falso(feitas, commit="outro")) == 0
    assert feitas == ETAPAS and arvore(raiz, pasta) == antes
    assert git(pasta, "remote") == "" and git(pasta, "status", "--porcelain") == ""
    assert git(pasta, "rev-parse", "HEAD") == git(raiz, "rev-parse", "HEAD")
    copiadas = {c.parent.relative_to(pasta / "dados/brutos").as_posix()
                for c in (pasta / "dados/brutos").rglob("manifesto.json")}
    assert copiadas == {f"infodengue-historico/{HISTORICO}", CLIMA, POPULACAO}
    saida = capsys.readouterr().out
    assert "diferente" not in saida and saida.count("igual") == sum(map(len, refazer.SAIDAS.values()))


def test_sem_derivados_pega_o_historico_do_protocolo_e_a_coleta_mais_recente(raiz):
    assert set(refazer.coletas(raiz)) == {f"infodengue-historico/{HISTORICO}", CLIMA, POPULACAO}


def test_coletas_citadas_nas_fontes(raiz):
    pasta = raiz / "dados/derivados/avaliacao"
    pasta.mkdir(parents=True)
    (pasta / "passado.json").write_text(json.dumps({"fontes": {VELHO: "abc"}}), encoding="utf-8")
    assert refazer.coletas(raiz) == {f"infodengue-historico/{HISTORICO}": None, VELHO: "abc", POPULACAO: None}
    # o manifesto tem de ser o que o original usou
    assert refazer.completo(raiz, executar=falso([])) == 1
    assert not (raiz / "dados/refeito").exists()


def test_byte_trocado_para_antes_de_clonar(raiz, capsys):
    (raiz / "dados/brutos" / CLIMA / "a.csv").write_bytes(b"2\n")
    feitas = []
    assert refazer.completo(raiz, executar=falso(feitas)) == 1
    assert f"{CLIMA}/a.csv" in capsys.readouterr().out
    assert feitas == [] and not (raiz / "dados/refeito").exists()


def test_sem_o_historico_do_protocolo_para_e_explica(raiz, capsys):
    shutil.rmtree(raiz / "dados/brutos/infodengue-historico")
    assert refazer.completo(raiz, executar=falso([])) == 1
    saida = capsys.readouterr().out
    assert HISTORICO in saida and "protocolo.toml" in saida and not (raiz / "dados/refeito").exists()


def test_mudanca_sem_commit_e_recusada(raiz, capsys):
    (raiz / "codigo.py").write_text("X = 2\n", encoding="utf-8")
    assert refazer.completo(raiz, executar=falso([])) == 5
    assert "codigo.py" in capsys.readouterr().out and not (raiz / "dados/refeito").exists()


def test_retoma_da_etapa_que_falta_e_recusa_codigo_novo(raiz, capsys):
    feitas = []
    assert refazer.completo(raiz, executar=falso(feitas, {"previsao.experimento lote": 7})) == 7
    assert feitas == ETAPAS[:4]
    (raiz / "README.md").write_text("outro\n", encoding="utf-8")
    (raiz / ".planning").mkdir()
    (raiz / ".planning/notas.md").write_text("n\n", encoding="utf-8")
    commitar(raiz, "docs")
    feitas.clear()
    assert refazer.completo(raiz, executar=falso(feitas)) == 0
    assert feitas == ETAPAS[3:]

    (raiz / "codigo.py").write_text("X = 2\n", encoding="utf-8")
    commitar(raiz, "codigo")
    feitas.clear()
    assert refazer.completo(raiz, executar=falso(feitas)) == 1
    assert feitas == [] and "--pasta" in capsys.readouterr().out
    assert refazer.completo(raiz, raiz / "dados/outra", executar=falso(feitas)) == 0 and feitas == ETAPAS


def test_ate_para_na_etapa_pedida_e_depois_continua(raiz, capsys):
    saidas(raiz / "dados")
    feitas = []
    assert refazer.completo(raiz, ate="base", executar=falso(feitas)) == 0
    assert feitas == ETAPAS[:2] and capsys.readouterr().out.count("igual") == 1
    feitas.clear()
    assert refazer.completo(raiz, executar=falso(feitas)) == 0
    assert feitas == ETAPAS[2:]


@pytest.mark.parametrize("onde", ["destino_com_outra_coisa", "dentro_do_projeto"])
def test_destino_que_nao_serve(raiz, tmp_path, onde):
    pasta = tmp_path / "cheia" if onde == "destino_com_outra_coisa" else raiz / "reproducao"
    if onde == "destino_com_outra_coisa":
        pasta.mkdir()
        (pasta / "meu.txt").write_text("fica", encoding="utf-8")
    assert refazer.completo(raiz, pasta, executar=falso([])) == 1
    assert (pasta / "meu.txt").exists() if pasta.exists() else onde == "dentro_do_projeto"


def test_compara_igual_diferente_e_sem_original_sem_mostrar_valor(raiz, capsys):
    saidas(raiz / "dados", valores=(123456, 2), texto="0,987\n")
    (raiz / "dados/derivados/modelos/modelos.md").unlink()
    assert refazer.completo(raiz, executar=falso([], valores=(2, 123456), texto="0,654\n", commit="b")) == 1
    saida = capsys.readouterr().out
    linhas = {l.split()[-1]: l.rsplit(maxsplit=1)[0].strip() for l in saida.splitlines() if "derivados/" in l}
    assert linhas["derivados/base/base.parquet"] == "igual"  # a ordem das linhas não conta
    assert linhas["derivados/modelos/selecao.json"] == "igual"  # nem o commit
    assert linhas["derivados/modelos/modelos.csv"] == "diferente"
    assert linhas["derivados/modelos/modelos.md"] == "sem original"
    assert not any(v in saida for v in ("123456", "0,987", "0,654"))


def test_base_diferente_nos_dois_sentidos(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    base_parquet(a / "derivados/base/base.parquet", (1, 2))
    base_parquet(b / "derivados/base/base.parquet", (1, 2, 2))
    nome = "derivados/base/base.parquet"
    assert refazer.comparar(a, b, [nome]) == refazer.comparar(b, a, [nome]) == {nome: "diferente"}
    assert refazer.comparar(a, tmp_path / "vazia", [nome]) == {nome: "não gerado"}


def test_apaga_arquivo_somente_leitura(tmp_path):
    pasta = tmp_path / "temporaria/.git/objects"
    pasta.mkdir(parents=True)
    (pasta / "o").write_bytes(b"x")
    (pasta / "o").chmod(stat.S_IREAD)
    refazer._apagar(tmp_path / "temporaria")
    assert not (tmp_path / "temporaria").exists()


@pytest.mark.parametrize("codigo", [0, 7])
def test_rapido_usa_pasta_temporaria_e_a_apaga_sem_tocar_no_projeto(tmp_path, monkeypatch, capsys, codigo):
    monkeypatch.setattr(refazer.tempfile, "mkdtemp", lambda prefix: str(tmp_path / "temporaria"))
    monkeypatch.setattr(refazer, "FOLGA", 0)
    head = git(refazer.RAIZ, "rev-parse", "HEAD")
    feitas, autores = [], set()

    def executar(pasta, argumentos):
        autores.add(git(pasta, "log", "-1", "--format=%an"))
        return falso(feitas, {"previsao.base": codigo})(pasta, argumentos)

    assert refazer.rapido(executar=executar) == codigo
    assert feitas == (ETAPAS * 2 if codigo == 0 else ETAPAS[:2]) and autores == {"Ensaio"}
    assert not (tmp_path / "temporaria").exists() and git(refazer.RAIZ, "rev-parse", "HEAD") == head
    saida = capsys.readouterr().out
    assert saida.startswith(refazer.INVENTADOS) and saida.rstrip().endswith(refazer.INVENTADOS)


def test_guardar_nao_usa_pasta_com_conteudo(tmp_path):
    (tmp_path / "meu.txt").write_text("fica", encoding="utf-8")
    assert refazer.rapido(guardar=tmp_path, executar=falso([])) == 1
    assert [c.name for c in tmp_path.iterdir()] == ["meu.txt"]
