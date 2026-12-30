"""Previsão semanal do modelo escolhido, no teste real. Uso: python -m previsao.prever_modelo [--dados DIR]
[--copias DIR] [--doenca NOME] [--ensaio]

Roda na terça, à parte da previsão das referências (python -m previsao.prever), e grava em
dados/previsoes/tempo-real-modelo um CSV e um .json, publicados uma vez como os de lá. Uma falha aqui não
toca nas referências. Não há como escolher a data, e semana sem previsão fica como lacuna.

O modelo é o escolhido da temporada de [previsao_real] em dados/derivados/modelos/selecao.json, no cenário e
na semente de [teste_real]. Os quantis são calibrados pelos erros das previsões passadas, que são
recalculadas em memória a cada execução, na temporada anterior e na atual. Só saem os alvos da temporada da
escolha.

--ensaio percorre o mesmo caminho numa pasta temporária, com a cópia mais recente, e apaga tudo. Não é
previsão. Fora da terça, ele prevê a terça do mesmo sábado de referência.

Códigos de saída: os de previsao.prever (0, 1, 3, 4 e 5), 6 não há modelo treinado para a doença e 7 não há
modelo congelado: falta selecao.json com a escolha da temporada, feita com as regras e o código de agora, ou
nenhum alvo da data é dessa temporada. Com 6 nada é gravado. Com 7 não há CSV, mas fora do ensaio o motivo vai
para tentativas.jsonl: na tarefa agendada ninguém vê o código de saída.

A escolha só vale para o código, as bibliotecas e as regras com que foi feita. Atualizar o clone que roda a
previsão pede uma selecao.json do mesmo código.
"""
import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from previsao import calibrar, protocolo
from previsao.arquivo import Arquivo, sabado_ref
from previsao.calendario import SEMANA, temporada
from previsao.prever import (
    COLUNAS,
    FORA_DO_DIA,
    GRAVADO,
    PROBLEMA,
    SEM_COMMIT,
    SEM_COPIA,
    _defeito_do_registro,
    _tentativa,
    ler_registro,
    publicar,
)
from previsao.referencias import SEIS, TERCA

RAIZ = Path(__file__).resolve().parent.parent
SEM_MODELO, NAO_CONGELADO = 6, 7


def _pasta_real(dados):
    return Path(dados) / "previsoes" / "tempo-real-modelo"


def _proveniencia(raiz):
    """A proveniência dos modelos. A das referências também tem de passar: ela cobre este arquivo e prever.py."""
    registro = protocolo.proveniencia_modelos(raiz)
    protocolo.proveniencia(raiz)
    return registro


def _escolhido(dados, registro, alvo):
    """(configuração escolhida da temporada alvo, sha256 da selecao.json), ou None se ela não vale agora."""
    try:
        conteudo = (Path(dados) / "derivados/modelos/selecao.json").read_bytes()
        feita = json.loads(conteudo)
        if any(feita[c] != registro[c] for c in ("sha256_modelos", "sha256_vigiados")):
            return None
        return feita["temporadas"][alvo]["escolhido"], hashlib.sha256(conteudo).hexdigest()
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return None


def rodar(dados=RAIZ / "dados", copias=None, doenca="dengue", agora=None, ensaio=False, raiz=RAIZ,
          proveniencia=None):
    """Grava a previsão de hoje e devolve o código de saída. agora, raiz e proveniencia são trocáveis no teste."""
    modelos = protocolo.carregar_modelos(raiz)
    if doenca not in modelos["doencas"]["treinadas"]:
        print(f"não há modelo treinado para {doenca}")
        return SEM_MODELO
    agora = agora or datetime.now()
    t = agora.date()
    protocolo_ = protocolo.carregar(raiz)
    regras = protocolo_["teste_real"]
    destino = _pasta_real(dados)
    if not ensaio:
        if t.weekday() != 1 or t < regras["primeira_terca"]:
            print(f"{t}: só há previsão às terças, a partir de {regras['primeira_terca']}; nada gravado")
            return FORA_DO_DIA
        existente = destino / f"{sabado_ref(t)}.csv"
        if existente.exists():
            if ler_registro(existente) is None:
                print(f"{existente.name}: {_defeito_do_registro(existente)}; nada muda")
                return PROBLEMA
            print(f"{existente.name} já foi gravado; nada muda")
            return GRAVADO
    try:
        registro = (proveniencia or (lambda: _proveniencia(raiz)))()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as e:
        motivo = f"{type(e).__name__}: {e}"
        if isinstance(e, subprocess.CalledProcessError) and e.stderr:
            motivo += f" {e.stderr.strip()}"
        print(motivo)
        if not ensaio:
            _tentativa(destino, agora, motivo)
        return SEM_COMMIT
    alvo = modelos["previsao_real"]["temporada"]
    escolha = _escolhido(dados, registro, alvo)
    motivo = None
    if escolha is None:
        motivo = f"não há modelo congelado para {alvo} com as regras e o código de agora"
    elif alvo not in {temporada(sabado_ref(t) + h * SEMANA - SEIS) for h in protocolo_["horizonte"]["horizontes"]}:
        motivo = f"{t}: nenhum alvo é de {alvo}, a temporada da escolha"
    if motivo:
        print(f"{motivo}; nada gravado")
        if not ensaio:
            _tentativa(destino, agora, motivo)
        return NAO_CONGELADO
    try:
        inicio = time.monotonic()
        a = Arquivo(dados, copias, regras["cenario"], regras["semente"], raiz, doenca)
        copia = a.copia(t)
        if copia is None or not (ensaio or copia.name.startswith(t.isoformat())):
            motivo = "sem cópia completa" + ("" if ensaio else " de hoje")
            print(f"{motivo}; nada gravado")
            if not ensaio:
                _tentativa(destino, agora, motivo)
            return SEM_COPIA
        if defeitos := a.defeitos_da_copia(copia, t):
            motivo = f"cópia {copia.name} com perda: {defeitos}"
            print(f"{motivo}; nada gravado")
            if not ensaio:
                _tentativa(destino, agora, motivo)
            return SEM_COPIA
        pedido = (a, t, escolha, registro, agora, dados, copias, raiz, modelos)
        if ensaio:
            previsoes = destino.parent
            previsoes.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="ensaio-", dir=previsoes) as temporaria:
                linhas = _gravar(Path(temporaria), *pedido)
            print(f"ensaio: {linhas} linhas em {time.monotonic() - inicio:.1f} s")
        else:
            destino.mkdir(parents=True, exist_ok=True)
            linhas = _gravar(destino, *pedido)
            print("já gravado por outra execução; nada muda" if linhas is None
                  else f"gravado: {linhas} linhas em {time.monotonic() - inicio:.1f} s")
        return GRAVADO
    except Exception as e:
        if not ensaio:
            _tentativa(destino, agora, f"{type(e).__name__}: {e}")
        raise


def _gravar(pasta, a, t, escolha, proveniencia, agora, dados, copias, raiz, modelos):
    """Calcula, calibra e publica. Devolve o número de linhas, ou None se o CSV já existia."""
    # importado aqui: traz os pacotes dos modelos, e uma falha deles tem de virar linha em tentativas.jsonl
    from previsao import unidades

    config, sha256_selecao = escolha
    alvo = modelos["previsao_real"]["temporada"]
    # a terça do sábado de referência: é o próprio t, menos no ensaio fora da terça
    dia = sabado_ref(t) + TERCA
    passadas, fontes = [], {}
    unidades.esquecer()
    try:
        for nome in (unidades.temporada_antes(alvo), alvo):
            u = unidades.Unidade(**config, cenario=a.cenario, semente=a.semente, temporada=nome)
            feito = unidades.calcular(u, dados, raiz, ate=dia, marca=proveniencia["sha256_vigiados"], copias=copias)
            passadas += feito["linhas"]
            fontes |= feito["fontes"]
    finally:
        unidades.esquecer()
    do_dia = [l for l in passadas if l["sabado_ref"] == sabado_ref(t)]
    if not do_dia:
        raise RuntimeError("nenhuma linha de previsão")
    previsoes, _ = calibrar.calibrar(passadas, do_dia, a, dia, modelos)

    texto = io.StringIO()
    escritor = csv.writer(texto, lineterminator="\n")
    escritor.writerow(COLUNAS)
    for p in previsoes:
        escritor.writerow([p["sabado_ref"], t, p["referencia"], p["geocodigo"], p["h"], p["sabado_alvo"],
                           p["quantis"][calibrar.MEDIANA], *p["quantis"]])
    conteudo = texto.getvalue().encode("utf-8")
    fontes |= a.fontes(t)  # depois da calibração, para incluir as cópias que ela leu
    registro = json.dumps({"proveniencia": proveniencia, "unidade": asdict(u), "selecao_sha256": sha256_selecao,
                           "reservas": feito["reservas"], "fontes": fontes,
                           "sha256": hashlib.sha256(conteudo).hexdigest(),
                           "gravado_em": agora.astimezone().isoformat(timespec="seconds")},
                          ensure_ascii=False, indent=1).encode("utf-8")
    if not publicar(pasta, pasta / f"{sabado_ref(t)}.csv", conteudo, registro):
        return None
    return len(previsoes)


def principal(argv=None):
    p = argparse.ArgumentParser(prog="python -m previsao.prever_modelo",
                                description="Previsão semanal do modelo escolhido.")
    p.add_argument("--dados", default=RAIZ / "dados", help="pasta dados")
    p.add_argument("--copias", help="pasta com as cópias semanais")
    p.add_argument("--doenca", default="dengue", help="doença; só há modelo treinado para as de modelos.toml")
    p.add_argument("--ensaio", action="store_true", help="percorre a gravação e apaga; não é previsão")
    args = p.parse_args(argv)
    return rodar(args.dados, args.copias, args.doenca, ensaio=args.ensaio)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(principal())
