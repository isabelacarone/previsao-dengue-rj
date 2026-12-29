"""Regras congeladas em protocolo.toml e registro de origem das saídas."""
import hashlib
import platform
import subprocess
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
NIVEIS = (0.025, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.975)
VIGIADOS = ("previsao", "protocolo.toml", "baixar.py", "municipios_rj.csv")


def carregar(raiz=RAIZ):
    with open(raiz / "protocolo.toml", "rb") as f:
        return tomllib.load(f)


def _git(raiz, *args):
    return subprocess.run(["git", *args], cwd=raiz, capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout.rstrip()


def proveniencia(raiz=RAIZ):
    """De qual commit e protocolo vem a saída. Recusa rodar com mudança não commitada no que é vigiado."""
    sujo = _git(raiz, "status", "--porcelain", "--untracked-files=all", "--", *VIGIADOS)
    if sujo:
        raise RuntimeError(f"há mudança não commitada:\n{sujo}")
    conteudo = (raiz / "protocolo.toml").read_bytes().replace(b"\r\n", b"\n")
    return {
        "commit_codigo": _git(raiz, "rev-parse", "HEAD"),
        "commits_protocolo": _git(raiz, "log", "--format=%H", "--", "protocolo.toml").split(),
        "sha256_protocolo": hashlib.sha256(conteudo).hexdigest(),
        "python": platform.python_version(),
    }
