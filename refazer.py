"""Refaz tudo, da base às tabelas de erro, num clone do projeto, e compara com o que já existe.

Uso: uv run --locked --group modelos python refazer.py rapido [--processos N] [--guardar DIR]
     uv run --locked --group modelos python refazer.py completo [--pasta DIR] [--processos N]
     [--ate base|referencias|modelos]

rapido percorre o mesmo caminho em minutos, com dados inventados de três municípios e regras reduzidas: roda tudo
num clone temporário, refaz a partir dele como o completo e compara as duas passadas. A pasta temporária é apagada
no fim; com --guardar, fica em DIR. Os números não dizem nada sobre a dengue.

completo parte dos dados já baixados em dados/brutos, com o sha256 de cada arquivo conferido, clona o HEAD para
--pasta (por padrão dados/refeito), copia para lá só as coletas usadas e roda as etapas no clone. O original
não é tocado e nada é apagado. Relançar o mesmo comando retoma da etapa que falta. Leva quase um dia.

O teste real não entra: previsão gravada na data não se refaz.

No fim, cada saída é dita igual, diferente ou sem original, sem mostrar valor.

Códigos de saída: 0 feito e sem diferença; 1 há diferença ou falta alguma coisa; 5 há mudança sem commit; uma
etapa que falha repassa o código dela.
"""
import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import duckdb

from previsao import clima, populacao, protocolo
from previsao.arquivo import FONTE_CLIMA, FONTE_HISTORICO

RAIZ = Path(__file__).resolve().parent
FEITO, FALTA, SEM_COMMIT = 0, 1, 5
INVENTADOS = "Dados inventados: os números deste modo não dizem nada sobre a dengue."
FOLGA = 5 * 1024**3  # margem de disco além das cópias, para as saídas; escolha, e não medida
# (grupo de --ate, módulo e argumentos); resultados só roda sem --ate
ETAPAS = (("base", ("previsao.relatorio_dados",)), ("base", ("previsao.base",)),
          ("referencias", ("previsao.avaliar", "passado")), ("modelos", ("previsao.experimento", "lote")),
          ("modelos", ("previsao.experimento", "conferir")), ("tabelas", ("resultados",)))
COM_PROCESSOS = (("previsao.avaliar", "passado"), ("previsao.experimento", "lote"))
GRUPOS = ("base", "referencias", "modelos", "tabelas")
# o que se compara em dados/. Os .json com commit e data ficam fora
SAIDAS = {
    "base": ("derivados/base/base.parquet",),
    "referencias": ("previsoes/retrospectiva/notas.csv.gz", "previsoes/retrospectiva/quantis.csv.gz",
                    "derivados/avaliacao/passado.csv"),
    "modelos": tuple(f"derivados/modelos/{n}" for n in (
        "selecao.json", "modelos.csv", "modelos.md", "notas-modelos.csv.gz", "quantis-modelos.csv.gz",
        "erros-usados.csv")),
    "tabelas": tuple(f"derivados/resultados/{n}" for n in (
        "principal.csv", "faixas.csv", "municipios.csv", "erro-por-horizonte.svg", "exemplo-capital.svg")),
}


def _sha256(caminho):
    with open(caminho, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _ler_json(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def coletas(raiz) -> dict:
    """{fonte/pasta: sha256 do manifesto que o original usou, ou None}.

    São as citadas nas saídas que existirem. Sem elas, o histórico de protocolo.toml e a coleta completa mais
    recente de clima e de população. Das saídas só se leem os nomes e os hashes das fontes.
    """
    dados = raiz / "dados"
    citadas = {f"{FONTE_HISTORICO}/{protocolo.carregar(raiz)['historico']}": None}
    for nome in ("derivados/avaliacao/passado.json", "derivados/modelos/modelos.json"):
        if (dados / nome).is_file():
            citadas |= _ler_json(dados / nome)["fontes"]
    if (dados / "derivados/base/base.json").is_file():
        base = _ler_json(dados / "derivados/base/base.json")
        for campo, fonte in (("casos", FONTE_HISTORICO), ("clima", FONTE_CLIMA), ("populacao", populacao.FONTE)):
            citadas.setdefault(f"{fonte}/{base[campo]}", None)
    for fonte in (FONTE_CLIMA, populacao.FONTE):
        if not any(chave.startswith(f"{fonte}/") for chave in citadas):
            citadas[f"{fonte}/{clima.pasta_completa(fonte, raiz).name}"] = None
    return citadas


def conferir_coleta(brutos, chave, sha_do_manifesto=None) -> list[str]:
    """Os nomes dos arquivos da coleta, com o manifesto, se cada um bate com o sha256 dele."""
    pasta = brutos / chave
    manifesto = pasta / "manifesto.json"
    if not manifesto.is_file():
        if chave.startswith(f"{FONTE_HISTORICO}/"):
            raise RuntimeError(f"falta o histórico dados/brutos/{chave}, citado em protocolo.toml. Quem baixou de "
                               "novo (python baixar.py historico) põe o nome da própria coleta em historico, no "
                               "protocolo.toml, e commita")
        raise RuntimeError(f"falta a coleta dados/brutos/{chave}")
    if sha_do_manifesto and _sha256(manifesto) != sha_do_manifesto:
        raise RuntimeError(f"dados/brutos/{chave}/manifesto.json não é o que o original usou")
    nomes = ["manifesto.json"]
    for item in _ler_json(manifesto):
        nome = item["arquivo"]
        # só arquivo comum da própria pasta: nada de caminho para fora nem de arquivo oculto
        if Path(nome).name != nome or nome.startswith("."):
            raise RuntimeError(f"dados/brutos/{chave}: nome de arquivo recusado no manifesto")
        if not (pasta / nome).is_file() or _sha256(pasta / nome) != item["sha256"]:
            raise RuntimeError(f"dados/brutos/{chave}/{nome}: conteúdo diferente do manifesto")
        nomes.append(nome)
    return nomes


def _ambiente():
    """Sem PYTHONPATH, para o clone importar o código dele, e sem GIT_*, para o Git olhar só para o clone."""
    ambiente = {k: v for k, v in os.environ.items() if k != "PYTHONPATH" and not k.startswith("GIT_")}
    return ambiente | {"PYTHONIOENCODING": "utf-8"}


def _executar(pasta, argumentos) -> int:
    sys.stdout.flush()
    return subprocess.run([sys.executable, "-m", *argumentos], cwd=pasta, env=_ambiente(), check=False).returncode


def _git(pasta, *args):
    subprocess.run(["git", *args], cwd=pasta, env=_ambiente(), check=True)


def _clonar(origem, destino):
    """Clone do HEAD de origem, sem origin, para nada poder ser enviado dele.

    --no-hardlinks: os objetos são cópias, e mexer no clone nunca alcança o repositório de origem.
    """
    fim_de_linha = subprocess.run(["git", "config", "--get", "core.autocrlf"], cwd=origem, capture_output=True,
                                  text=True, check=False).stdout.strip()
    opcoes = ["-c", f"core.autocrlf={fim_de_linha}"] if fim_de_linha else []
    _git(origem, "clone", "-q", "--no-hardlinks", *opcoes, str(origem), str(destino))
    _git(destino, "remote", "remove", "origin")


def _anotar(caminho, registro):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".tmp")
    temporario.write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temporario, caminho)


def _mesmo_codigo(raiz, commit):
    """Se, do commit do clone até o HEAD, só mudaram README.md e .planning/."""
    return subprocess.run(["git", "diff", "--quiet", commit, "HEAD", "--", ".", ":(exclude)README.md",
                           ":(exclude).planning"], cwd=raiz, capture_output=True, check=False).returncode == 0


def _exigir_fora_do_git(raiz, pasta):
    if pasta.is_relative_to(raiz) and not pasta.is_relative_to(raiz / "dados"):
        raise RuntimeError("dentro do projeto, a pasta de destino tem de ficar em dados/, que o Git ignora")


def _preparar(raiz, pasta):
    """Confere tudo, clona e copia as coletas. Devolve (caminho do registro, registro)."""
    _exigir_fora_do_git(raiz, pasta)
    onde = pasta / "dados/refazer.json"
    registro = _ler_json(onde) if onde.is_file() else None
    if registro is None and pasta.exists() and any(pasta.iterdir()):
        raise RuntimeError(f"{pasta} já tem conteúdo que não é de uma reprodução; escolha outra com --pasta")
    if registro and not _mesmo_codigo(raiz, registro["commit"]):
        raise RuntimeError(f"o código ou as regras mudaram desde o clone em {pasta}; escolha outra com --pasta")

    brutos = raiz / "dados/brutos"
    usadas = {chave: conferir_coleta(brutos, chave, sha) for chave, sha in coletas(raiz).items()}
    if registro and registro["coletas"]:
        for chave in registro["coletas"]:
            conferir_coleta(pasta / "dados/brutos", chave)
        return onde, registro

    precisa = FOLGA + sum((brutos / c / n).stat().st_size for c, nomes in usadas.items() for n in nomes)
    existente = next(p for p in (pasta, *pasta.parents) if p.exists())
    if (livre := shutil.disk_usage(existente).free) < precisa:
        raise RuntimeError(f"disco: há {livre / 1024**3:.1f} GB livres e a reprodução pede {precisa / 1024**3:.1f} GB")
    if registro is None:
        _clonar(raiz, pasta)
        registro = {"commit": protocolo._git(pasta, "rev-parse", "HEAD"), "coletas": [], "etapas": []}
        _anotar(onde, registro)
    for chave, nomes in usadas.items():
        destino = pasta / "dados/brutos" / chave
        destino.mkdir(parents=True, exist_ok=True)
        for nome in nomes:
            shutil.copyfile(brutos / chave / nome, destino / nome)
        conferir_coleta(pasta / "dados/brutos", chave, _sha256(brutos / chave / "manifesto.json"))
    registro["coletas"] = list(usadas)
    _anotar(onde, registro)
    return onde, registro


def _rodar(pasta, processos, ate, executar, feitas=(), anotar=lambda etapa: None) -> int:
    """Roda no clone as etapas que faltam, até o grupo ate. Para na primeira que falha, com o código dela."""
    ultimo = GRUPOS.index(ate or "tabelas")
    for grupo, argumentos in ETAPAS:
        nome = " ".join(argumentos)
        if GRUPOS.index(grupo) > ultimo or nome in feitas:
            continue
        extra = ("--processos", str(processos)) if processos and argumentos in COM_PROCESSOS else ()
        print(f"etapa: {nome}", flush=True)
        if codigo := executar(pasta, (*argumentos, *extra)):
            print(f"a etapa {nome} saiu com o código {codigo}; relance o mesmo comando para retomar daqui")
            return codigo
        anotar(nome)
    return FEITO


def _igual(nome, original, novo) -> bool:
    if nome.endswith(".parquet"):
        # pelo conteúdo, nos dois sentidos: a ordem de gravação pode mudar os bytes
        um, outro = "SELECT * FROM read_parquet($a)", "SELECT * FROM read_parquet($b)"
        try:
            with duckdb.connect() as con:
                return con.execute(f"SELECT count(*) FROM (({um} EXCEPT ALL {outro}) UNION ALL "
                                   f"({outro} EXCEPT ALL {um}))", {"a": str(original), "b": str(novo)}).fetchone()[0] == 0
        except duckdb.Error:  # colunas diferentes, por exemplo
            return False
    if nome.endswith("selecao.json"):
        a, b = (_ler_json(c) | {"commit": None} for c in (original, novo))
        return a == b
    return _sha256(original) == _sha256(novo)


def comparar(original, novo, nomes) -> dict:
    """{nome: "igual", "diferente", "sem original" ou "não gerado"} das saídas de duas pastas dados."""
    saida = {}
    for nome in nomes:
        if not (novo / nome).is_file():
            saida[nome] = "não gerado"
        elif not (original / nome).is_file():
            saida[nome] = "sem original"
        else:
            saida[nome] = "igual" if _igual(nome, original / nome, novo / nome) else "diferente"
    return saida


def completo(raiz=RAIZ, pasta=None, processos=None, ate=None, executar=None) -> int:
    """Refaz em pasta e compara com raiz/dados. executar é trocável no teste."""
    raiz = Path(raiz).resolve()
    pasta = Path(pasta or raiz / "dados/refeito").resolve()
    try:
        if sujo := protocolo._git(raiz, "status", "--porcelain", "--untracked-files=no"):
            print(f"há mudança não commitada:\n{sujo}")
            return SEM_COMMIT
        onde, registro = _preparar(raiz, pasta)
    except (RuntimeError, FileNotFoundError) as e:
        print(e)
        return FALTA

    def anotar(etapa):
        registro["etapas"].append(etapa)
        _anotar(onde, registro)

    if codigo := _rodar(pasta, processos, ate, executar or _executar, registro["etapas"], anotar):
        return codigo
    nomes = [n for grupo in GRUPOS[:GRUPOS.index(ate or "tabelas") + 1] for n in SAIDAS[grupo]]
    resultado = comparar(raiz / "dados", pasta / "dados", nomes)
    print(f"\nComparação com o original, em {pasta}:")
    for nome, veredito in resultado.items():
        print(f"  {veredito:<12} {nome}")
    return FALTA if {"diferente", "não gerado"} & set(resultado.values()) else FEITO


def _apagar(pasta):
    """Apaga uma pasta criada aqui. No Windows os objetos do Git são somente leitura."""
    def liberar(funcao, caminho, erro):
        os.chmod(caminho, stat.S_IWRITE)
        funcao(caminho)

    shutil.rmtree(pasta, onexc=liberar)


def rapido(processos=None, guardar=None, raiz=RAIZ, executar=None) -> int:
    """O caminho do completo, duas vezes, com dados inventados. executar é trocável no teste."""
    raiz = Path(raiz).resolve()
    if guardar:
        base = Path(guardar).resolve()
        try:
            _exigir_fora_do_git(raiz, base)
            if base.exists() and any(base.iterdir()):
                raise RuntimeError(f"{base} não está vazia; escolha outra com --guardar")
        except RuntimeError as e:
            print(e)
            return FALTA
    else:
        base = Path(tempfile.mkdtemp(prefix="refazer-"))
    print(INVENTADOS, flush=True)
    inicio = time.monotonic()
    try:
        origem = base / "origem"
        _clonar(raiz, origem)
        sys.path.insert(0, str(raiz / "tests"))  # só neste modo o programa usa o que é dos testes
        from sintetico import projeto_reduzido

        projeto_reduzido(origem, base / "montagem")
        # identidade de ensaio, e só no clone temporário
        _git(origem, "-c", "user.name=Ensaio", "-c", "user.email=ensaio@example.com", "-c", "commit.gpgsign=false",
             "commit", "-q", "--no-verify", "-am", "regras de ensaio")
        print("primeira passada", flush=True)
        codigo = _rodar(origem, processos, None, executar or _executar)
        if not codigo:
            print("segunda passada, comparada com a primeira", flush=True)
            codigo = completo(origem, base / "refeito", processos, executar=executar)
        return codigo
    finally:
        if not guardar:
            _apagar(base)  # só a pasta criada aqui
        print(f"tempo: {(time.monotonic() - inicio) / 60:.1f} min".replace(".", ","))
        print(INVENTADOS)


def principal(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python refazer.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    modos = p.add_subparsers(dest="modo", required=True)
    r = modos.add_parser("rapido", help="o mesmo caminho em minutos, com dados inventados")
    r.add_argument("--processos", type=int, help="unidades em paralelo")
    r.add_argument("--guardar", help="pasta vazia onde deixar as duas passadas")
    c = modos.add_parser("completo", help="dos dados já baixados às tabelas de erro; leva quase um dia")
    c.add_argument("--pasta", help="onde refazer (padrão: dados/refeito)")
    c.add_argument("--processos", type=int, help="unidades em paralelo")
    c.add_argument("--ate", choices=GRUPOS[:-1], help="para depois deste grupo de etapas")
    a = p.parse_args(argv)
    if a.modo == "rapido":
        return rapido(a.processos, a.guardar)
    return completo(RAIZ, a.pasta, a.processos, a.ate)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(principal())
