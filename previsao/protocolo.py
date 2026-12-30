"""Regras congeladas em protocolo.toml e registro de origem das saídas."""
import hashlib
import platform
import subprocess
import tomllib
from importlib import metadata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
NIVEIS = (0.025, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.975)
VIGIADOS = ("previsao", "protocolo.toml", "baixar.py", "municipios_rj.csv")
# Lista própria dos modelos, arquivo por arquivo: mudança neles não trava as referências (D-11), e avaliar.py
# e prever.py ficam de fora porque o lote não os importa. A ordem entra no sha256_vigiados.
VIGIADOS_MODELOS = (
    *(f"previsao/{m}.py" for m in (
        "__init__", "arquivo", "atraso", "atributos", "calendario", "calibrar", "clima", "experimento", "metricas",
        "modelo_arima", "modelo_lgbm", "populacao", "protocolo", "referencias", "regra", "relatorio_dados",
        "relatorio_modelos", "unidades")),
    "modelos.toml", "protocolo.toml", "pyproject.toml", "uv.lock", "municipios_rj.csv", "populacao_publicacoes.csv",
)


def carregar(raiz=RAIZ):
    with open(raiz / "protocolo.toml", "rb") as f:
        return tomllib.load(f)


# chaves de modelos.toml que descrevem o código em vez de parametrizá-lo: só este valor está implementado
IMPLEMENTADO = {("versao",): 1, ("tratamento", "curva"): "central", ("disputa", "metrica"): "wis_log calibrado"}


def carregar_modelos(raiz=RAIZ):
    with open(raiz / "modelos.toml", "rb") as f:
        regras = tomllib.load(f)
    for chave, implementado in IMPLEMENTADO.items():
        valor = regras
        for parte in chave:
            valor = valor.get(parte) if isinstance(valor, dict) else None
        if valor != implementado:
            raise RuntimeError(f"modelos.toml: {'.'.join(chave)} = {valor!r} não está implementado; o código só "
                               f"faz {implementado!r}")
    return regras


def _git(raiz, *args):
    return subprocess.run(["git", *args], cwd=raiz, capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout.rstrip()


def _exigir_limpo(raiz, vigiados):
    sujo = _git(raiz, "status", "--porcelain", "--untracked-files=all", "--", *vigiados)
    if sujo:
        raise RuntimeError(f"há mudança não commitada:\n{sujo}")


def _bytes(caminho):
    """Conteúdo com o fim de linha normalizado, para o sha256 ser o mesmo no Windows e no Linux."""
    return caminho.read_bytes().replace(b"\r\n", b"\n")


def _commits(raiz, caminho):
    return _git(raiz, "log", "--format=%H", "--", caminho).split()


def _origem(raiz):
    return {
        "commit_codigo": _git(raiz, "rev-parse", "HEAD"),
        "commits_protocolo": _commits(raiz, "protocolo.toml"),
        "sha256_protocolo": hashlib.sha256(_bytes(raiz / "protocolo.toml")).hexdigest(),
        "python": platform.python_version(),
    }


def proveniencia(raiz=RAIZ):
    """De qual commit e protocolo vem a saída. Recusa rodar com mudança não commitada no que é vigiado."""
    _exigir_limpo(raiz, VIGIADOS)
    return _origem(raiz)


def _sha256_vigiados(raiz):
    """sha256 sobre caminho e conteúdo dos arquivos de VIGIADOS_MODELOS. O que ainda não existe é pulado."""
    resumo = hashlib.sha256()
    for nome in VIGIADOS_MODELOS:
        if (raiz / nome).is_file():
            conteudo = _bytes(raiz / nome)
            resumo.update(f"{nome}\0{len(conteudo)}\0".encode() + conteudo)
    return resumo.hexdigest()


def _bibliotecas(esperadas):
    """{nome: versão instalada}, que tem de ser a de modelos.toml."""
    instaladas = {}
    for nome, versao in esperadas.items():
        try:
            instaladas[nome] = metadata.version(nome)
        except metadata.PackageNotFoundError:
            raise RuntimeError(f"{nome} não está instalado; use uv run --group modelos") from None
        if instaladas[nome] != versao:
            raise RuntimeError(f"{nome} {instaladas[nome]} instalado, modelos.toml pede {versao}")
    return instaladas


def proveniencia_modelos(raiz=RAIZ):
    """Como proveniencia, para os modelos: vigia VIGIADOS_MODELOS e exige modelos.toml commitado."""
    _exigir_limpo(raiz, VIGIADOS_MODELOS)
    commits = _commits(raiz, "modelos.toml")
    if not commits:
        raise RuntimeError("modelos.toml ainda não foi commitado")
    return _origem(raiz) | {
        "commits_modelos": commits,
        "sha256_modelos": hashlib.sha256(_bytes(raiz / "modelos.toml")).hexdigest(),
        "sha256_vigiados": _sha256_vigiados(raiz),
        "bibliotecas": _bibliotecas(carregar_modelos(raiz)["bibliotecas"]),
    }
