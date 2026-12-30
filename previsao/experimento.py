"""Rodadas e disputa dos modelos.

Uso: python -m previsao.experimento lote|piloto|conferir [--disputa] [--dados DIR] [--processos N]
[--doenca NOME]

lote roda, nesta ordem: as unidades da disputa; a disputa de cada temporada, que só usa o que se sabia na
primeira data de previsão dela; as unidades do teste; e o relatório. A escolha fica em
dados/derivados/modelos/selecao.json. Unidade pronta não é refeita, então relançar o mesmo comando retoma a
rodada. O andamento mostra unidade e tempo, e nunca erro nem valor previsto.

Só um lote roda por vez (dados/derivados/modelos/lote.lock, que o sistema solta quando o processo cai).

A trava de D-08 arma antes da primeira nota (primeiro-resultado.json). Armada, mudança em modelos.toml não
roda, e commit em arquivo vigiado só roda registrado em correcoes.toml; aí as saídas antigas vão para
anterior-<commit>/ antes de qualquer cálculo novo.

piloto mede o tempo de uma unidade de cada modelo, em memória, na temporada de disputa mais recente (a de
histórico mais longo), e o de uma calibração, sobre previsões inventadas; com isso projeta o tempo do lote.
Não pontua, não grava em dados e não exige commit.

conferir diz se todas as unidades e saídas existem e são do código de agora. Com --disputa, só se a escolha da
temporada da previsão real está pronta. Não mostra nota nem vencedor.

Códigos de saída: 0 feito, ou tudo no lugar; 1 (conferir) falta alguma coisa; 5 há código ou regra sem commit,
que mudou durante a rodada ou que a trava não deixa passar; 6 não há modelo treinado para a doença; 7 o lote
já está rodando.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tomllib
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from math import ceil
from pathlib import Path
from statistics import fmean

from previsao import metricas, protocolo, unidades
from previsao.arquivo import Arquivo, sabado_ref
from previsao.referencias import IDADE, SEIS, Referencias
from previsao.unidades import MODELOS, TROCA, Unidade, datas, temporada_antes, unidades_de_teste

RAIZ = Path(__file__).resolve().parent.parent
FEITO, FALTA, SEM_COMMIT, SEM_MODELO, RODANDO = 0, 1, 5, 6, 7
# o que o relatório grava em dados/derivados/modelos
SAIDAS = ("modelos.csv", "modelos.md", "modelos.json", "notas-modelos.csv.gz", "quantis-modelos.csv.gz",
          "erros-usados.csv")


class Recusa(RuntimeError):
    """O lote não pode rodar com o que está na pasta."""


class JaRodando(RuntimeError):
    """Outro processo segura a trava do lote."""


# --- o que roda


def temporadas_disputadas(regras, modelos) -> list[str]:
    """As temporadas que têm escolha própria: as de teste e a da previsão real."""
    return [*regras["temporadas"]["teste"], modelos["previsao_real"]["temporada"]]


def temporadas_de_disputa(modelos, disputadas) -> list[str]:
    """As temporadas em que os candidatos rodam: as anteriores a cada disputada."""
    n = modelos["disputa"]["temporadas_anteriores"]
    return sorted({temporada_antes(s, k) for s in disputadas for k in range(1, n + 1)})


def candidatos(modelos) -> list[dict]:
    """As configurações que disputam: tamanho ou Fourier, com e sem clima, com e sem tratamento."""
    opcoes = {"lightgbm": modelos["lightgbm"]["tamanhos"], "autoarima": modelos["arima"]["fourier"]}
    return [{"modelo": m, "tamanho_ou_k": k, "clima": clima, "tratamento": tratamento}
            for m in MODELOS for k in opcoes[m] for clima in (False, True) for tratamento in TROCA]


def unidades_de_disputa(modelos, disputadas) -> list[Unidade]:
    return [Unidade(**c, cenario=modelos["disputa"]["cenario"], semente=semente, temporada=temporada)
            for c in candidatos(modelos)
            for temporada in temporadas_de_disputa(modelos, disputadas)
            for semente in modelos["sementes"]["disputa"]]


# --- disputa


def _verdade(referencias, geo, sabado_alvo, corte):
    """O alvo como se via na idade 10, só até o corte. O total final não entra na disputa."""
    if sabado_alvo > corte:
        return None
    return referencias.observado(geo, sabado_alvo - SEIS)


def _melhor(notas, modelos):
    """A configuração de menor nota. Empate vai para a mais simples, na ordem de [disputa] desempate."""
    opcoes = {"lightgbm": sorted(modelos["lightgbm"]["tamanhos"],
                                 key=lambda n: modelos["lightgbm"]["tamanhos"][n]["num_leaves"]),
              "autoarima": sorted(modelos["arima"]["fourier"])}
    criterios = {"sem_clima": lambda c: c["clima"], "sem_tratamento": lambda c: c["tratamento"] != "nao",
                 "menor": lambda c: opcoes[c["modelo"]].index(c["tamanho_ou_k"]),
                 "autoarima": lambda c: c["modelo"] != "autoarima"}
    menor = min(nota for _, nota in notas)
    empatados = [c for c, nota in notas if nota - menor < modelos["disputa"]["empate"]]
    return min(empatados, key=lambda c: [criterios[n](c) for n in modelos["disputa"]["desempate"]])


def disputar(dados, raiz, modelos, disputadas) -> dict:
    """{S: {t_S, temporadas_usadas, corte_da_verdade, candidatos, melhor, escolhido}}, das unidades prontas.

    A nota de um candidato é o WIS em log calibrado, média por temporada (municípios, horizontes e sementes) e
    depois média simples das temporadas anteriores a S, com o que se sabia na primeira data de S.
    """
    a = Arquivo(dados, raiz=raiz)
    horizontes = a.protocolo["horizonte"]["horizontes"]
    cenario, sementes = modelos["disputa"]["cenario"], modelos["sementes"]["disputa"]
    disponiveis = temporadas_de_disputa(modelos, disputadas)
    referencias = {s: Referencias(a.com(cenario, s)) for s in sementes}
    calibradas, vistos = {}, {}

    def linhas_de(u):
        if u not in calibradas:
            antes = temporada_antes(u.temporada)
            anterior = Unidade(u.modelo, u.tamanho_ou_k, u.clima, u.tratamento, u.cenario, u.semente, antes)
            linhas, _ = unidades.calibrar_unidade(u, anterior if antes in disponiveis else None, a, dados, modelos,
                                                  vistos)
            calibradas[u] = [((l["geocodigo"], l["sabado_alvo"], l["h"]), l["quantis"]) for l in linhas]
        return calibradas[u]

    saida = {}
    for temporada in disputadas:
        t_S = min(datas([temporada], horizontes))
        corte = sabado_ref(t_S) - IDADE
        usadas = [temporada_antes(temporada, k)
                  for k in range(modelos["disputa"]["temporadas_anteriores"], 0, -1)]
        verdades, casos, notas = {}, {}, []
        for config in candidatos(modelos):
            medias = []
            for usada in usadas:
                pontos, chaves = [], set()
                for semente in sementes:
                    u = Unidade(**config, cenario=cenario, semente=semente, temporada=usada)
                    for (geo, sabado, h), q in linhas_de(u):
                        if (semente, geo, sabado) not in verdades:
                            verdades[semente, geo, sabado] = _verdade(referencias[semente], geo, sabado, corte)
                        if (y := verdades[semente, geo, sabado]) is not None:
                            pontos.append(metricas.wis_log(q, y))
                            chaves.add((semente, geo, sabado, h))
                if not pontos:
                    raise Recusa(f"disputa de {temporada}: nenhum caso em {usada}")
                if casos.setdefault(usada, chaves) != chaves:
                    raise Recusa(f"disputa de {temporada}: os candidatos não têm os mesmos casos em {usada}")
                medias.append(fmean(pontos))
            notas.append((config, fmean(medias)))
        melhor = {m: _melhor([n for n in notas if n[0]["modelo"] == m], modelos) for m in MODELOS}
        escolhido = _melhor([n for n in notas if n[0] == melhor[n[0]["modelo"]]], modelos)
        saida[temporada] = {"t_S": str(t_S), "temporadas_usadas": usadas, "corte_da_verdade": str(corte),
                            "candidatos": [c | {"nota": nota} for c, nota in notas],
                            "melhor": melhor, "escolhido": escolhido}
    return saida


# --- lote


def pasta_saidas(dados) -> Path:
    return Path(dados) / "derivados/modelos"


def _ler_json(caminho):
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None


def _selecao_pronta(dados, registro, disputadas):
    """A selecao.json gravada, se ela vale para o código, as regras e as temporadas de agora."""
    feita = _ler_json(pasta_saidas(dados) / "selecao.json")
    if (feita and all(feita[c] == registro[c] for c in ("sha256_vigiados", "sha256_modelos"))
            and set(disputadas) <= set(feita["temporadas"])):
        return feita
    return None


def _selecao_com_outra_entrada(feita, dados, raiz) -> list[str]:
    """Frases sobre o que mudou desde a escolha gravada."""
    a = Arquivo(dados, raiz=raiz)
    frases = [frase for temporada, fontes in feita.get("fontes", {}).items()
              for frase in unidades.entradas_mudadas(fontes, unidades.entradas(temporada, dados, raiz, a))]
    return [f"{frase}, em selecao.json" for frase in dict.fromkeys(frases)]


def _entradas_mudadas(dados, raiz, registro, disputadas) -> list[str]:
    """Unidades ou escolha deste código feitas com outro histórico, clima ou população."""
    frases = unidades.unidades_com_outra_entrada(dados, raiz, registro["sha256_vigiados"])
    if feita := _selecao_pronta(dados, registro, disputadas):
        frases += _selecao_com_outra_entrada(feita, dados, raiz)
    return frases


@contextmanager
def _um_por_vez(dados):
    """Um lote por vez. A trava é do sistema e cai com o processo; o arquivo que fica não bloqueia ninguém."""
    pasta = pasta_saidas(dados)
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / "lote.lock", "a") as f:
        try:
            import fcntl
        except ImportError:  # Windows
            import msvcrt

            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise JaRodando from None
            try:
                yield
            finally:
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise JaRodando from None
            yield


def _armar(dados, commit, sha256_modelos, sha256_vigiados):
    """Grava primeiro-resultado.json, se ainda não existir. Nunca sobrescreve."""
    caminho = pasta_saidas(dados) / "primeiro-resultado.json"
    if not caminho.exists():
        unidades.gravar_json(caminho, {"commit": commit, "sha256_modelos": sha256_modelos,
                                       "sha256_vigiados": sha256_vigiados, "data": str(date.today())})


def _conferir_trava(dados, raiz, registro):
    """A trava de D-08. Armada, só passa o que não mudou ou está registrado como correção."""
    primeiro = pasta_saidas(dados) / "primeiro-resultado.json"
    selecao = pasta_saidas(dados) / "selecao.json"
    if not primeiro.exists() and not selecao.exists():
        return
    fonte = primeiro if primeiro.exists() else selecao
    feito = _ler_json(fonte)
    try:
        commit, sha_modelos, sha_vigiados = (feito[c] for c in ("commit", "sha256_modelos", "sha256_vigiados"))
    except (KeyError, TypeError):
        raise Recusa(f"{fonte} ilegível: a trava não pode ser conferida") from None
    _armar(dados, commit, sha_modelos, sha_vigiados)

    if registro["sha256_modelos"] != sha_modelos:
        raise Recusa("modelos.toml mudou depois do primeiro resultado, que vale (D-08); mudança de regra é "
                     "versão nova, ver correcoes.toml")
    try:
        protocolo._git(raiz, "merge-base", "--is-ancestor", commit, "HEAD")
        novos = protocolo._git(raiz, "log", "--format=%H", f"{commit}..HEAD", "--",
                               *protocolo.VIGIADOS_MODELOS).split()
    except subprocess.CalledProcessError:
        raise Recusa(f"o commit do primeiro resultado, {commit}, não está no histórico deste HEAD") from None
    if (not protocolo._git(raiz, "log", "--format=%H", "--", "correcoes.toml")
            or protocolo._git(raiz, "status", "--porcelain", "--untracked-files=all", "--", "correcoes.toml")):
        raise Recusa("correcoes.toml precisa estar commitado e sem mudança local")
    with open(raiz / "correcoes.toml", "rb") as f:
        registrados = {c.get("commit") for c in tomllib.load(f).get("correcao", [])}
    if faltam := [c for c in novos if c not in registrados]:
        raise Recusa("commit em arquivo vigiado depois do primeiro resultado, sem registro em correcoes.toml "
                     f"(hash completo): {', '.join(faltam)}")
    _guardar_anteriores(dados, registro["sha256_vigiados"])


def _guardar_anteriores(dados, sha256_vigiados):
    """Se há saída de outro código, move todas para anterior-<commit delas>/. primeiro-resultado.json fica."""
    pasta, das_unidades = pasta_saidas(dados), unidades.pasta_unidades(dados)
    registros = [pasta / "selecao.json", pasta / "saidas.json", *sorted(das_unidades.glob("*.json"))]
    for caminho in registros:
        feito = _ler_json(caminho)
        origem = feito.get("proveniencia", feito) if feito else {}
        if origem and origem.get("sha256_vigiados") != sha256_vigiados:
            velho = origem.get("commit") or origem.get("commit_codigo")
            break
    else:
        return
    # os registros vão por último: se a mudança for interrompida, ainda há o que acusar as saídas velhas
    mover = [(pasta / n, n) for n in SAIDAS]
    mover += [(c, f"unidades/{c.name}") for c in sorted(das_unidades.glob("*"), key=lambda c: c.suffix == ".json")]
    mover += [(pasta / n, n) for n in ("selecao.json", "saidas.json")]
    mover = [(origem, nome) for origem, nome in mover if origem.is_file()]
    destino, vez = pasta / f"anterior-{velho}", 1
    while any((destino / nome).exists() for _, nome in mover):
        vez += 1
        destino = pasta / f"anterior-{velho}-{vez}"
    for origem, nome in mover:
        (destino / nome).parent.mkdir(parents=True, exist_ok=True)
        os.replace(origem, destino / nome)
    print(f"saídas do código anterior movidas para {destino}")


def _sha256(caminho):
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def _proveniencia(conferir):
    try:
        return conferir()
    except RuntimeError as e:
        raise Recusa(str(e)) from None


def lote(dados=RAIZ / "dados", processos=None, doenca="dengue", raiz=RAIZ, temporadas=None, proveniencia=None,
         relatar=None, executar=None):
    """Roda o lote e devolve o código de saída.

    temporadas são as disputadas. proveniencia, relatar e executar são trocáveis no teste.
    """
    modelos = protocolo.carregar_modelos(raiz)
    if (codigo := _sem_modelo(doenca, modelos)) is not None:
        return codigo
    try:
        # antes de qualquer outra coisa: nem a trava de D-08 nem a mudança de pasta podem correr em dois
        with _um_por_vez(dados):
            _lote(Path(dados), processos or _processos(), raiz, modelos, temporadas,
                  proveniencia or (lambda: protocolo.proveniencia_modelos(raiz)), relatar,
                  executar or unidades.executar)
    except JaRodando:
        print("o lote já está rodando")
        return RODANDO
    except (Recusa, unidades.Mudou) as e:
        print(e)
        return SEM_COMMIT
    return FEITO


def _sem_modelo(doenca, modelos):
    """Código 6 antes de abrir qualquer dado (D-15), ou None."""
    if doenca in modelos["doencas"]["treinadas"]:
        return None
    print(f"não há modelo treinado para {doenca}")
    return SEM_MODELO


def _processos():
    # deixa 2 núcleos livres e não passa de 6, para não pesar no computador
    return max(1, min(6, (os.cpu_count() or 1) - 2))


def _lote(dados, processos, raiz, modelos, temporadas, conferir, relatar, executar):
    registro = _proveniencia(conferir)
    if relatar is None:
        from previsao import relatorio_modelos

        # o relatório é o último passo: o que o faria falhar aparece antes de um dia de contas
        if frases := relatorio_modelos.falta_para_relatar(dados, raiz, registro):
            raise Recusa("; ".join(frases))
        relatar = relatorio_modelos.relatar
    _conferir_trava(dados, raiz, registro)
    regras = protocolo.carregar(raiz)
    disputadas = temporadas or temporadas_disputadas(regras, modelos)
    if frases := _entradas_mudadas(dados, raiz, registro, disputadas):
        raise Recusa(unidades.recusa_de_entrada(frases))

    def rodar(lista):
        executar(lista, dados, raiz, registro, processos)

    def sem_mudanca():
        if _proveniencia(conferir)["sha256_vigiados"] != registro["sha256_vigiados"]:
            raise Recusa("o código ou as regras mudaram durante a rodada")

    # a disputa das quatro temporadas primeiro: o modelo de 2026-27 existe antes das unidades do teste (D-11)
    rodar(unidades_de_disputa(modelos, disputadas))
    # a trava arma antes da primeira nota: a disputa já calcula erro em temporadas de teste
    _armar(dados, *(registro[c] for c in ("commit_codigo", "sha256_modelos", "sha256_vigiados")))
    selecao = _selecao_pronta(dados, registro, disputadas)
    if selecao is None:
        # o que a escolha leu, para a retomada recusar outra entrada
        a = Arquivo(dados, raiz=raiz)
        fontes = {s: unidades.entradas(s, dados, raiz, a)
                  for s in temporadas_de_disputa(modelos, disputadas)}
        escolhas = disputar(dados, raiz, modelos, disputadas)
        sem_mudanca()
        selecao = {"sha256_modelos": registro["sha256_modelos"], "sha256_vigiados": registro["sha256_vigiados"],
                   "commit": registro["commit_codigo"], "fontes": fontes, "temporadas": escolhas}
        unidades.gravar_json(pasta_saidas(dados) / "selecao.json", selecao)
    de_teste = [s for s in disputadas if s != modelos["previsao_real"]["temporada"]]
    rodar(unidades_de_teste(regras, modelos, {s: selecao["temporadas"][s] for s in de_teste}))
    saidas = pasta_saidas(dados) / "saidas.json"
    saidas.unlink(missing_ok=True)
    relatar(dados=dados, raiz=raiz, proveniencia=registro)
    sem_mudanca()
    unidades.gravar_json(saidas, {
        "sha256_vigiados": registro["sha256_vigiados"], "commit": registro["commit_codigo"],
        "arquivos": {n: _sha256(pasta_saidas(dados) / n) for n in ("selecao.json", *SAIDAS)}})


# --- conferir


def conferir(dados=RAIZ / "dados", disputa=False, doenca="dengue", raiz=RAIZ, temporadas=None, proveniencia=None):
    """0 se está tudo no lugar e é do código de agora, 1 se falta. Não mostra nota nem vencedor."""
    modelos = protocolo.carregar_modelos(raiz)
    if (codigo := _sem_modelo(doenca, modelos)) is not None:
        return codigo
    try:
        registro = _proveniencia(proveniencia or (lambda: protocolo.proveniencia_modelos(raiz)))
    except Recusa as e:
        print(e)
        return SEM_COMMIT
    dados, sha = Path(dados), registro["sha256_vigiados"]
    pasta = pasta_saidas(dados)
    if disputa:
        # com selecao.json a trava está armada
        temporada = modelos["previsao_real"]["temporada"]
        feita = _selecao_pronta(dados, registro, [temporada])
        frases = _selecao_com_outra_entrada(feita, dados, raiz) if feita else []
        for frase in frases:
            print(f"a entrada mudou. {frase}")
        pronta = feita is not None and not frases
        print(f"a escolha de {temporada} {'está' if pronta else 'não está'} pronta")
        return FEITO if pronta else FALTA

    regras = protocolo.carregar(raiz)
    disputadas = temporadas or temporadas_disputadas(regras, modelos)
    selecao = _selecao_pronta(dados, registro, disputadas)
    lista, problemas = unidades_de_disputa(modelos, disputadas), []
    if selecao is None:
        problemas.append("falta selecao.json deste código; as unidades do teste só se contam depois dela")
    else:
        de_teste = [s for s in disputadas if s != modelos["previsao_real"]["temporada"]]
        lista += unidades_de_teste(regras, modelos, {s: selecao["temporadas"][s] for s in de_teste})
    lista = list(dict.fromkeys(lista))
    if faltam := sum(not unidades.vale(u, dados, sha) for u in lista):
        problemas.append(f"faltam {faltam} de {len(lista)} unidades")
    problemas += [f"a entrada mudou. {frase}" for frase in _entradas_mudadas(dados, raiz, registro, disputadas)]
    feito = _ler_json(pasta / "saidas.json") or {}
    hashes = feito.get("arquivos", {}) if feito.get("sha256_vigiados") == sha else {}
    if ruins := [n for n in ("selecao.json", *SAIDAS)
                 if not (pasta / n).is_file() or hashes.get(n) != _sha256(pasta / n)]:
        problemas.append(f"faltam saídas ou elas não conferem: {', '.join(ruins)}")
    for problema in problemas:
        print(problema)
    if not problemas:
        print(f"{len(lista)} unidades e as saídas no lugar")
    return FALTA if problemas else FEITO


# --- piloto


def _horas(segundos):
    return f"{segundos / 3600:.1f}".replace(".", ",") + " h"


def piloto(dados=RAIZ / "dados", processos=None, doenca="dengue", raiz=RAIZ, temporadas=None, agora=None):
    """Mede uma unidade de cada modelo e uma calibração e projeta o tempo do lote. Não pontua nem grava.

    temporadas são as disputadas; agora é trocável no teste.
    """
    modelos = protocolo.carregar_modelos(raiz)
    if (codigo := _sem_modelo(doenca, modelos)) is not None:
        return codigo
    processos = processos or _processos()
    regras = protocolo.carregar(raiz)
    disputadas = temporadas or temporadas_disputadas(regras, modelos)
    # a mais recente: o treino e os atributos crescem com o histórico, e a mais antiga subestimaria o lote
    temporada = temporadas_de_disputa(modelos, disputadas)[-1]
    tamanhos = modelos["lightgbm"]["tamanhos"]
    tamanhos = sorted(tamanhos, key=lambda n: tamanhos[n]["num_leaves"])
    ks = sorted(modelos["arima"]["fourier"])

    # quanto cada processo leva, em média, por unidade entregue; o AutoARIMA não muda com o reajuste
    por_unidade, fracao = {}, 0.0
    for modelo, k in (("lightgbm", tamanhos[-1]), ("autoarima", ks[-1])):
        u = Unidade(modelo, k, True, "central", modelos["disputa"]["cenario"], 0, temporada)
        relogio, parte = unidades.cronometrar(u, dados, raiz, processos)
        por_unidade[modelo] = relogio / processos
        if modelo == "lightgbm":
            fracao = parte
        print(f"{modelo}: {processos} unidades em paralelo levaram {relogio:.0f} s", flush=True)

    n_datas = len(datas([temporada], regras["horizonte"]["horizontes"]))
    atual = modelos["reajuste"]["semanas"]

    def segundos(modelo, lista, semanas):
        fator = 1
        if modelo == "lightgbm":  # só a parte do ajuste acompanha o número de reajustes
            fator = 1 - fracao + fracao * ceil(n_datas / semanas) / ceil(n_datas / atual)
        return sum(u.modelo == modelo for u in lista) * por_unidade[modelo] * fator / processos

    disputa = unidades_de_disputa(modelos, disputadas)
    de_teste = [s for s in disputadas if s != modelos["previsao_real"]["temporada"]]
    # o relatório calibra as unidades de cada temporada de teste; a quantidade não depende de qual venceu
    qualquer = {m: {"modelo": m, "tamanho_ou_k": k[-1], "clima": True, "tratamento": "central"}
                for m, k in zip(MODELOS, (tamanhos, ks))}
    escolha = {"melhor": qualquer, "escolhido": qualquer[MODELOS[0]]}
    no_relatorio = sum(u.temporada == s for s in de_teste
                       for u in unidades_de_teste(regras, modelos, {s: escolha}))
    uma = unidades.cronometrar_calibracao(temporada, dados, raiz)
    calibracao_disputa, calibracao_relatorio = uma * len(disputa), uma * no_relatorio
    print(f"calibração da disputa: {len(disputa)} unidades, {_horas(calibracao_disputa)}")
    print(f"calibração do relatório: {no_relatorio} unidades, {_horas(calibracao_relatorio)}")
    casos = [("mesma configuração nas três temporadas", False), ("configuração diferente em cada uma", True)]
    for semanas in (8, 13):
        for rotulo, alternar in casos:
            for escolhido in MODELOS:
                escolhas = {}
                for i, s in enumerate(de_teste):
                    # no pior caso, temporadas vizinhas não compartilham unidade
                    fora = alternar and i % 2
                    melhor = {m: {"modelo": m, "tamanho_ou_k": k[0 if fora else -1], "clima": True,
                                  "tratamento": "central"} for m, k in zip(MODELOS, (tamanhos, ks))}
                    escolhas[s] = {"melhor": melhor, "escolhido": melhor[escolhido]}
                lista = list(dict.fromkeys(disputa + unidades_de_teste(regras, modelos, escolhas)))
                lgbm, arima = (segundos(m, lista, semanas) for m in MODELOS)
                soma = lgbm + arima + calibracao_disputa + calibracao_relatorio
                print(f"reajuste a cada {semanas} semanas, {rotulo}, escolhido {escolhido}: {len(lista)} unidades; "
                      f"LightGBM {_horas(lgbm)}, AutoARIMA {_horas(arima)}, soma com as calibrações {_horas(soma)}")
    for semanas in (8, 13):
        ate_a_escolha = sum(segundos(m, disputa, semanas) for m in MODELOS) + calibracao_disputa
        quando = (agora or datetime.now()) + timedelta(seconds=ate_a_escolha)
        print(f"selecao.json, com reajuste a cada {semanas} semanas: {_horas(ate_a_escolha)}, "
              f"por volta de {quando:%Y-%m-%d %H:%M}")
    return FEITO


def principal(argv=None):
    p = argparse.ArgumentParser(prog="python -m previsao.experimento", description="Rodadas e disputa dos modelos.")
    p.add_argument("modo", choices=["lote", "piloto", "conferir"])
    p.add_argument("--disputa", action="store_true", help="(conferir) só a escolha da previsão real")
    p.add_argument("--dados", default=RAIZ / "dados", help="pasta dados")
    p.add_argument("--processos", type=int, help="unidades em paralelo")
    p.add_argument("--doenca", default="dengue")
    args = p.parse_args(argv)
    if args.modo == "conferir":
        return conferir(args.dados, args.disputa, args.doenca)
    modo = {"lote": lote, "piloto": piloto}[args.modo]
    return modo(dados=args.dados, processos=args.processos, doenca=args.doenca)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(principal())
