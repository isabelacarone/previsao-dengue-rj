"""Previsão semanal do teste real. Uso: python -m previsao.prever [--dados DIR] [--copias DIR] [--ensaio | --conferir]

Roda na terça, com a cópia semanal baixada no próprio dia, e grava em dados/previsoes/tempo-real um CSV e,
ao lado, um .json com o código, as fontes e o sha256. O arquivo é publicado uma vez: não é sobrescrito nem
refeito depois (D-14). Não há como escolher a data.

--ensaio percorre o mesmo caminho numa pasta temporária, com a cópia mais recente, e apaga tudo. Não é previsão.
--conferir confere o sha256 do que foi gravado e lista as terças sem previsão. Não mostra valores previstos.

Códigos de saída: 0 gravado (ou já estava), 1 problema no que está gravado, 3 sem cópia completa,
4 não é terça do teste real, 5 há código sem commit.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import sys
import tempfile
import time
from datetime import date, datetime
from pathlib import Path

from previsao import protocolo
from previsao.arquivo import Arquivo, sabado_ref
from previsao.calendario import SEMANA
from previsao.referencias import Referencias

RAIZ = Path(__file__).resolve().parent.parent
COLUNAS = ["sabado_ref", "as_of", "referencia", "geocodigo", "h", "sabado_alvo", "ponto",
           *(f"q{n}" for n in protocolo.NIVEIS)]
GRAVADO, PROBLEMA, SEM_COPIA, FORA_DO_DIA, SEM_COMMIT = 0, 1, 3, 4, 5


def _pasta_real(dados):
    return Path(dados) / "previsoes" / "tempo-real"


def rodar(dados=RAIZ / "dados", copias=None, agora=None, ensaio=False, proveniencia=None):
    """Grava a previsão de hoje e devolve o código de saída. agora e proveniencia são trocáveis no teste."""
    agora = agora or datetime.now()
    t = agora.date()
    regras = protocolo.carregar()["teste_real"]
    destino = _pasta_real(dados)
    if not ensaio:
        if t.weekday() != 1 or t < regras["primeira_terca"]:
            print(f"{t}: só há previsão às terças, a partir de {regras['primeira_terca']}; nada gravado")
            return FORA_DO_DIA
        existente = destino / f"{sabado_ref(t)}.csv"
        if existente.exists():
            if existente.with_suffix(".json").exists():
                print(f"{existente.name} já foi gravado; nada muda")
                return GRAVADO
            print(f"{existente.name}: CSV sem .json; nada muda")
            return PROBLEMA
    try:
        registro = (proveniencia or protocolo.proveniencia)()
    except RuntimeError as e:
        print(e)
        return SEM_COMMIT
    try:
        inicio = time.monotonic()
        a = Arquivo(dados, copias, regras["cenario"], regras["semente"])
        copia = a.copia(t)
        if copia is None or not (ensaio or copia.name.startswith(t.isoformat())):
            motivo = "sem cópia completa" + ("" if ensaio else " de hoje")
            print(f"{motivo}; nada gravado")
            if not ensaio:
                _tentativa(destino, agora, motivo)
            return SEM_COPIA
        if ensaio:
            previsoes = destino.parent
            previsoes.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="ensaio-", dir=previsoes) as temporaria:
                linhas = _gravar(a, t, Path(temporaria), registro, agora)
            print(f"ensaio: {linhas} linhas em {time.monotonic() - inicio:.1f} s")
        else:
            destino.mkdir(parents=True, exist_ok=True)
            linhas = _gravar(a, t, destino, registro, agora)
            print("já gravado por outra execução; nada muda" if linhas is None else f"gravado: {linhas} linhas")
        return GRAVADO
    except Exception as e:
        if not ensaio:
            _tentativa(destino, agora, f"{type(e).__name__}: {e}")
        raise


def _tentativa(destino, agora, motivo):
    destino.mkdir(parents=True, exist_ok=True)
    with open(destino / "tentativas.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"data": agora.isoformat(timespec="seconds"), "motivo": motivo}, ensure_ascii=False) + "\n")


def _gravar(a, t, pasta, registro, agora):
    """Publica o CSV e o .json na pasta. Devolve o número de linhas, ou None se o CSV já existia."""
    previsoes = Referencias(a).prever(t, a.municipios)
    if not previsoes:
        raise RuntimeError("nenhuma linha de previsão")
    texto = io.StringIO()
    escritor = csv.writer(texto, lineterminator="\n")
    escritor.writerow(COLUNAS)
    for p in previsoes:
        escritor.writerow([p["sabado_ref"], t, p["referencia"], p["geocodigo"], p["h"], p["sabado_alvo"],
                           p["ponto"], *p["quantis"]])
    conteudo = texto.getvalue().encode("utf-8")
    fontes = a.fontes(t)  # depois das previsões, para incluir as cópias antigas que elas leram
    destino = pasta / f"{sabado_ref(t)}.csv"
    descritor, temporario = tempfile.mkstemp(suffix=".tmp", dir=pasta)
    try:
        with os.fdopen(descritor, "wb") as f:
            f.write(conteudo)
        try:
            os.link(temporario, destino)  # falha se o destino existir, ao contrário de renomear
        except FileExistsError:
            return None
    finally:
        os.unlink(temporario)
    with open(destino.with_suffix(".json"), "x", encoding="utf-8") as f:
        json.dump({"proveniencia": registro, "fontes": fontes, "sha256": hashlib.sha256(conteudo).hexdigest(),
                   "gravado_em": agora.astimezone().isoformat(timespec="seconds")}, f, ensure_ascii=False, indent=1)
    return len(previsoes)


def lacunas(previsoes, hoje, primeira_terca):
    """Terças, da primeira até ontem, sem CSV na pasta. Não depende de ter havido tentativa."""
    faltam, t = [], primeira_terca
    while t < hoje:
        if not (Path(previsoes) / f"{sabado_ref(t)}.csv").exists():
            faltam.append(t)
        t += SEMANA
    return faltam


def conferir(dados=RAIZ / "dados", hoje=None):
    pasta, codigo = _pasta_real(dados), GRAVADO
    for arquivo in sorted(pasta.glob("*.csv")):
        registro = arquivo.with_suffix(".json")
        if not registro.exists():
            print(f"{arquivo.name}: CSV sem .json")
            codigo = PROBLEMA
            continue
        dito = json.loads(registro.read_text(encoding="utf-8"))
        confere = hashlib.sha256(arquivo.read_bytes()).hexdigest() == dito["sha256"]
        print(f"{arquivo.name}: sha256 {'confere' if confere else 'DIFERE'}, gravado em {dito['gravado_em']}")
        codigo = codigo if confere else PROBLEMA
    primeira = protocolo.carregar()["teste_real"]["primeira_terca"]
    faltam = lacunas(pasta, hoje or date.today(), primeira)
    print("terças sem previsão:", ", ".join(map(str, faltam)) or "nenhuma")
    return codigo


def principal(argv=None):
    p = argparse.ArgumentParser(prog="python -m previsao.prever", description="Previsão semanal do teste real.")
    p.add_argument("--dados", default=RAIZ / "dados", help="pasta dados")
    p.add_argument("--copias", help="pasta com as cópias semanais")
    modo = p.add_mutually_exclusive_group()
    modo.add_argument("--ensaio", action="store_true", help="percorre a gravação e apaga; não é previsão")
    modo.add_argument("--conferir", action="store_true", help="confere o que foi gravado")
    args = p.parse_args(argv)
    if args.conferir:
        return conferir(args.dados)
    return rodar(args.dados, args.copias, ensaio=args.ensaio)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(principal())
