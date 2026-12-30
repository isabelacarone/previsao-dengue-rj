"""Unidade de trabalho do lote: um modelo, uma configuração, um cenário, uma semente e uma temporada.

Uma unidade tem as previsões de todas as datas cujo alvo cai na temporada, com os 9 quantis como saíram do
modelo. Ela é gravada em dados/previsoes/modelos/unidades, em <chave>.csv.gz e <chave>.json, o .json por
último. Vale se o .json existe, o sha256 do CSV confere e os arquivos vigiados dos modelos são os mesmos
(sha256_vigiados). O HEAD do repositório não entra nessa decisão: commit de documento não refaz nada.

É aqui, e só aqui, que a coluna modelo do arquivo vira a chave referencia das linhas em memória.
"""
import csv
import gzip
import hashlib
import io
import json
import os
import random
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path

# modelo_arima vem antes de modelo_lgbm: ele fixa 1 thread antes de o NumPy ser importado
from previsao import atributos, calibrar, modelo_arima, modelo_lgbm, protocolo
from previsao import populacao as pop_ibge
from previsao.arquivo import FONTE_CLIMA, FONTE_HISTORICO, Arquivo
from previsao.calendario import SEMANA, semanas_da_temporada

RAIZ = Path(__file__).resolve().parent.parent
SEIS = timedelta(days=6)  # do domingo ao sábado da semana
TERCA = timedelta(days=3)  # do sábado de referência à data da previsão
QUANTIS = [f"q{n}" for n in protocolo.NIVEIS]
MODELOS = ("lightgbm", "autoarima")
TROCA = {"nao": "central", "central": "nao"}
COLUNAS = ["modelo", "geocodigo", "temporada", "sabado_ref", "sabado_alvo", "h", "nivel_recente", *QUANTIS]

# entradas que a retomada confere. As cópias semanais ficam de fora: as datas do lote são anteriores a elas
ENTRADAS = {FONTE_HISTORICO: "histórico", FONTE_CLIMA: "clima", pop_ibge.FONTE: "população"}

# no máximo um contexto por processo: os atributos de um deles já ocupam centenas de MB com os 92 municípios
_CONTEXTO = {}


class Mudou(RuntimeError):
    """O código ou as regras mudaram durante a rodada."""


@dataclass(frozen=True)
class Unidade:
    modelo: str  # "lightgbm" ou "autoarima"
    tamanho_ou_k: str | int  # tamanho do LightGBM ou pares de Fourier do AutoARIMA
    clima: bool
    tratamento: str
    cenario: str
    semente: int
    temporada: str

    def __post_init__(self):
        # sem atraso não há o que tratar; no central, a curva certa é a que o tratamento já supõe
        if self.cenario == "revisado":
            object.__setattr__(self, "tratamento", "nao")
        elif self.cenario == "central" and self.tratamento == "otimista":
            object.__setattr__(self, "tratamento", "central")

    @property
    def chave(self) -> str:
        return (f"{self.modelo}-{self.tamanho_ou_k}-{'com' if self.clima else 'sem'}_clima-trat_{self.tratamento}"
                f"-{self.cenario}-s{self.semente}-{self.temporada}")


def temporada_antes(temporada: str, n: int = 1) -> str:
    ano = int(temporada[:4]) - n
    return f"{ano}-{(ano + 1) % 100:02d}"


def datas(temporadas, horizontes):
    """{t: {h: (temporada, sábado do alvo)}}, em ordem de data. A mesma conta de avaliar.datas."""
    saida = {}
    for temporada in temporadas:
        for domingo in semanas_da_temporada(temporada):
            for h in horizontes:
                sabado = domingo + SEIS
                saida.setdefault(sabado - h * SEMANA + TERCA, {})[h] = (temporada, sabado)
    return dict(sorted(saida.items()))


def unidades_de_teste(regras, modelos, escolhas) -> list[Unidade]:
    """escolhas é {S: {"melhor": {modelo: configuração}, "escolhido": configuração}} das temporadas de teste.

    Para cada S, a melhor configuração de cada modelo roda em S-1 (o aquecimento da calibração) e em S.
    """
    sementes, cenarios = modelos["sementes"], regras["atraso"]["cenarios"]
    principal_ = regras["atraso"]["principal"]
    saida = []
    for temporada, escolha in escolhas.items():
        for m in MODELOS:
            c = escolha["melhor"][m]
            proprias = sementes["escolhido" if escolha["escolhido"]["modelo"] == m else "comparacoes"]
            sem_tratamento_trocado = c | {"tratamento": TROCA[c["tratamento"]]}
            blocos = [(c, cenarios, proprias),
                      (sem_tratamento_trocado, cenarios, sementes["comparacoes"]),
                      (c | {"clima": not c["clima"]}, [principal_], sementes["comparacoes"]),
                      # o limite otimista (D-05) não disputa; no central ele é o próprio tratamento
                      (c | {"tratamento": "otimista"}, [x for x in cenarios if x != principal_],
                       sementes["comparacoes"]),
                      (c, ["revisado"], sementes["revisado"])]
            saida += [Unidade(**config, cenario=cenario, semente=semente, temporada=t)
                      for t in (temporada_antes(temporada), temporada)
                      for config, onde, quais in blocos for cenario in onde for semente in quais]
    return list(dict.fromkeys(saida))


@contextmanager
def _gz(caminho):
    """Texto compactado sem hora nem nome no cabeçalho, para a mesma entrada dar os mesmos bytes."""
    with open(caminho, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, compresslevel=6, mtime=0) as g, \
            io.TextIOWrapper(g, encoding="utf-8", newline="") as texto:
        yield texto


@contextmanager
def substituir(destino: Path):
    """Caminho temporário na pasta do destino; só vira o destino se o bloco terminar sem erro."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    descritor, temporario = tempfile.mkstemp(suffix=".tmp", dir=destino.parent)
    os.close(descritor)
    try:
        yield Path(temporario)
        os.replace(temporario, destino)
    finally:
        Path(temporario).unlink(missing_ok=True)


def gravar_json(destino: Path, conteudo):
    with substituir(destino) as temporario:
        temporario.write_text(json.dumps(conteudo, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")


def pasta_unidades(dados) -> Path:
    return Path(dados) / "previsoes/modelos/unidades"


def arquivos(u: Unidade, dados) -> tuple[Path, Path]:
    """(CSV, .json) da unidade."""
    pasta = pasta_unidades(dados)
    return pasta / f"{u.chave}.csv.gz", pasta / f"{u.chave}.json"


def vale(u: Unidade, dados, sha256_vigiados: str) -> bool:
    """Se a unidade está gravada inteira e foi feita com os arquivos vigiados de agora."""
    tabela, registro = arquivos(u, dados)
    try:
        feito = json.loads(registro.read_text(encoding="utf-8"))
        return (feito["sha256"] == hashlib.sha256(tabela.read_bytes()).hexdigest()
                and feito["proveniencia"]["sha256_vigiados"] == sha256_vigiados)
    except (FileNotFoundError, ValueError, KeyError):
        return False


def esquecer():
    """Solta os atributos e as leituras guardados no processo."""
    _CONTEXTO.clear()


def _do_contexto(u):
    """O que, na unidade, decide se os atributos já guardados no processo servem para ela."""
    return u.cenario, u.semente, u.tratamento, u.clima


def _contexto(u, dados, raiz, marca, copias):
    """(arquivo, atributos por data), reaproveitados enquanto nada disto muda."""
    chave = (str(dados), str(raiz), str(copias), marca, *_do_contexto(u))
    if _CONTEXTO.get("chave") != chave:
        esquecer()
        _CONTEXTO.update(chave=chave, arquivo=Arquivo(dados, copias, u.cenario, u.semente, raiz),
                         atributos={})
    return _CONTEXTO["arquivo"], _CONTEXTO["atributos"]


def calcular(u: Unidade, dados, raiz=RAIZ, ate=None, marca=None, copias=None) -> dict:
    """A unidade em memória: {linhas, reservas, fontes, segundos, segundos_ajuste, ajustes}. Nada é gravado.

    Com ate, só as datas de previsão até esse dia, no mesmo calendário de reajuste. marca separa o que o
    processo guarda entre versões do código. copias é a pasta das cópias semanais; sem ela, a de dados.
    """
    inicio, segundos_ajuste, ajustes = time.monotonic(), 0.0, 0
    regras = protocolo.carregar_modelos(raiz)
    a, cache = _contexto(u, dados, raiz, marca, copias)
    populacao = pop_ibge.carregar(raiz, dados)
    agenda = datas([u.temporada], a.protocolo["horizonte"]["horizontes"])
    config = {"fourier": u.tamanho_ou_k, "clima": u.clima, "tratamento": u.tratamento, "regras": regras}
    saida, reservas, formas, boosters = [], {}, {}, None

    def atributos_de(t, tratamento, clima):
        return atributos.linhas(a, t, a.municipios, populacao, regras, tratamento, clima)

    for i, (t, alvos) in enumerate(agenda.items()):
        if ate is not None and t > ate:
            break
        if u.modelo == "lightgbm":
            if t not in cache:
                cache[t] = atributos_de(t, u.tratamento, u.clima)
            do_dia = cache[t]
            if i % regras["reajuste"]["semanas"] == 0:
                treino = atributos.treino(a, t, a.municipios, populacao, regras, u.tratamento, u.clima, cache)
                antes = time.monotonic()
                boosters = modelo_lgbm.treinar([l["x"] for l in treino], [l["z"] for l in treino], regras,
                                               u.tamanho_ou_k)
                segundos_ajuste += time.monotonic() - antes
                ajustes += 1
            pedidas = [l for l in do_dia if l["h"] in alvos]
            quantis = modelo_lgbm.prever(boosters, [l["x"] for l in pedidas], [l["b"] for l in pedidas])
            linhas = [{"referencia": u.modelo, **{c: l[c] for c in ("geocodigo", "h", "sabado_ref", "sabado_alvo")},
                       "ponto": q[4], "quantis": q} for l, q in zip(pedidas, quantis, strict=True)]
        elif u.modelo == "autoarima":
            do_dia = atributos_de(t, u.tratamento, False)  # só pelo nível recente
            clima_de_t = a.clima(t) if u.clima else None
            if i == 0:  # a forma é escolhida uma vez por temporada (D-10)
                antes = time.monotonic()
                formas = {geo: modelo_arima.escolher_forma(a, geo, t, config, clima_de_t) for geo in a.municipios}
                segundos_ajuste += time.monotonic() - antes
                ajustes += 1
            linhas = []
            for geo in a.municipios:
                novas, usadas = modelo_arima.prever(formas[geo], a, geo, t, config, clima_de_t)
                linhas += [l for l in novas if l["h"] in alvos]
                for r in usadas:
                    reservas[geo, r["motivo"]] = reservas.get((geo, r["motivo"]), 0) + 1
        else:
            raise ValueError(f"modelo desconhecido: {u.modelo}")
        # o nível recente agrupa a calibração e é o mesmo nos dois modelos
        niveis = {(l["geocodigo"], l["sabado_ref"]): l["nivel_recente"] for l in do_dia}
        saida += [l | {"temporada": u.temporada, "nivel_recente": niveis[l["geocodigo"], l["sabado_ref"]]}
                  for l in linhas]
    return {"linhas": saida,
            "reservas": [{"geocodigo": geo, "motivo": m, "datas": n} for (geo, m), n in sorted(reservas.items())],
            "fontes": a.fontes(max(agenda)) | pop_ibge.fonte(raiz, dados), "segundos": time.monotonic() - inicio,
            "segundos_ajuste": segundos_ajuste, "ajustes": ajustes}


def _escrever(destino: Path, linhas):
    """A tabela de uma unidade, gravada inteira ou não gravada."""
    with substituir(destino) as temporario, _gz(temporario) as f:
        escritor = csv.writer(f, lineterminator="\n")
        escritor.writerow(COLUNAS)
        for l in linhas:
            escritor.writerow([l["referencia"], l["geocodigo"], l["temporada"], l["sabado_ref"], l["sabado_alvo"],
                               l["h"], l["nivel_recente"], *l["quantis"]])


def entradas(temporada: str, dados, raiz=RAIZ, a=None) -> dict:
    """{fonte/pasta: sha256 do manifesto} do histórico, do clima e da população que uma unidade leria agora."""
    a = a or Arquivo(dados, raiz=raiz)
    t = max(datas([temporada], a.protocolo["horizonte"]["horizontes"]))
    fontes = a.fontes(t) | pop_ibge.fonte(raiz, dados)
    return {chave: sha for chave, sha in fontes.items() if chave.split("/")[0] in ENTRADAS}


def entradas_mudadas(gravadas: dict, atuais: dict) -> list[str]:
    """O que difere, uma frase por entrada. gravadas são as fontes de uma saída; atuais, as de entradas."""
    def de(fontes, nome):
        quais = [f"{c.split('/', 1)[1]} (sha256 {s[:8]})" for c, s in sorted(fontes.items()) if c.split("/")[0] == nome]
        return ", ".join(quais) or "nenhuma"

    return [f"{rotulo}: gravado com {de(gravadas, nome)}, agora {de(atuais, nome)}"
            for nome, rotulo in ENTRADAS.items() if de(gravadas, nome) != de(atuais, nome)]


def unidades_com_outra_entrada(dados, raiz, sha256_vigiados) -> list[str]:
    """Frases sobre as unidades deste código feitas com outro histórico, clima ou população. Só lê manifestos."""
    a, atuais, quantas = None, {}, {}
    for caminho in sorted(pasta_unidades(dados).glob("*.json")):
        try:
            feito = json.loads(caminho.read_text(encoding="utf-8"))
            if feito["proveniencia"]["sha256_vigiados"] != sha256_vigiados:
                continue
            temporada, fontes = feito["unidade"]["temporada"], feito["fontes"]
        except (ValueError, KeyError, TypeError):
            continue  # registro ilegível: vale já recusa a unidade, e ela é refeita
        a = a or Arquivo(dados, raiz=raiz)
        if temporada not in atuais:
            atuais[temporada] = entradas(temporada, dados, raiz, a)
        for frase in entradas_mudadas(fontes, atuais[temporada]):
            quantas[frase] = quantas.get(frase, 0) + 1
    return [f"{frase}, em {n} unidade(s)" for frase, n in quantas.items()]


def recusa_de_entrada(frases) -> str:
    return ("a entrada mudou desde o que já está gravado. " + "; ".join(frases) + ". Para retomar, devolva a "
            "entrada anterior (tire a coleta nova de dados/brutos)")


def rodar_unidade(u: Unidade, dados, raiz=RAIZ, ate=None, registro=None, esperadas=None):
    """Calcula e grava a unidade; devolve os segundos, ou None se ela já valia.

    Com ate, devolve o resultado de calcular e não grava: unidade parcial não pode valer como inteira.
    registro é a proveniência da rodada; sem ele, é pedida aqui. esperadas é {temporada: entradas do começo da
    rodada}: unidade calculada com outra não é gravada.
    """
    if ate is not None:
        return calcular(u, dados, raiz, ate)
    registro = registro or protocolo.proveniencia_modelos(raiz)
    sha = registro["sha256_vigiados"]
    if vale(u, dados, sha):
        return None
    feito = calcular(u, dados, raiz, marca=sha)
    # as regras são lidas do disco a cada unidade: se mudaram no meio, o resultado não pode levar o sha antigo
    if protocolo._sha256_vigiados(raiz) != sha:
        raise Mudou(f"arquivo vigiado mudou durante {u.chave}; unidade não gravada")
    if esperadas and (frases := entradas_mudadas(feito["fontes"], esperadas[u.temporada])):
        raise Mudou(f"{recusa_de_entrada(frases)}; {u.chave} não foi gravada")
    tabela, do_registro = arquivos(u, dados)
    do_registro.unlink(missing_ok=True)
    _escrever(tabela, feito["linhas"])
    gravar_json(do_registro, {
        "unidade": asdict(u), "sha256": hashlib.sha256(tabela.read_bytes()).hexdigest(), "proveniencia": registro,
        "fontes": feito["fontes"], "segundos": round(feito["segundos"], 1), "reservas": feito["reservas"]})
    return feito["segundos"]


def ler_unidade(u: Unidade, dados) -> list[dict]:
    """Linhas da unidade, na ordem das datas, com a chave referencia."""
    with gzip.open(arquivos(u, dados)[0], "rt", encoding="utf-8", newline="") as f:
        saida = []
        for l in csv.DictReader(f):
            quantis = [float(l[c]) for c in QUANTIS]
            saida.append({"referencia": l["modelo"], "geocodigo": int(l["geocodigo"]), "temporada": l["temporada"],
                          "sabado_ref": date.fromisoformat(l["sabado_ref"]),
                          "sabado_alvo": date.fromisoformat(l["sabado_alvo"]), "h": int(l["h"]),
                          "nivel_recente": float(l["nivel_recente"]), "ponto": quantis[4], "quantis": quantis})
    return saida


def calibrar_unidade(u: Unidade, anterior: Unidade | None, a: Arquivo, dados, regras,
                     vistos=None) -> tuple[list, list]:
    """(linhas de u com os quantis calibrados, um registro de calibrar por data), na ordem de ler_unidade.

    Os erros vêm da própria unidade e de anterior, a mesma configuração na temporada anterior. a é qualquer
    Arquivo dos mesmos dados; o cenário e a semente usados são os da unidade. vistos é um dict que o chamador
    guarda entre unidades dos mesmos dados, para não refazer o observado de cada cenário e semente.
    """
    a = a.com(u.cenario, u.semente)
    atuais = ler_unidade(u, dados)
    passadas = (ler_unidade(anterior, dados) if anterior else []) + atuais
    por_data = {}
    for linha in atuais:
        por_data.setdefault(linha["sabado_ref"], []).append(linha)
    do_sorteio = None if vistos is None else vistos.setdefault((u.cenario, u.semente), {})
    preparadas = calibrar.Calibrador(passadas, a, regras, do_sorteio)
    saida, registros = [], []
    for sabado, linhas in por_data.items():
        novas, registro = preparadas.calibrar(linhas, sabado + TERCA)
        saida += novas
        registros.append(registro)
    return saida, registros


def _preparar_processos():
    # antes de criar os filhos: eles herdam o ambiente
    for variavel in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(variavel, "1")
    os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")


def executar(unidades: list, dados, raiz, registro, processos=6, conferir=None):
    """Roda as unidades que ainda não valem. Depois de cada uma, confere o código e as regras.

    As pendentes saem agrupadas por contexto, para cada processo refazer os atributos o menos possível. A ordem
    não muda o resultado de nenhuma.

    Levanta Mudou se sha256_vigiados mudou ou há arquivo vigiado sujo. O andamento só mostra a unidade e o
    tempo. conferir é trocável no teste.
    """
    conferir = conferir or (lambda: protocolo.proveniencia_modelos(raiz))
    sha = registro["sha256_vigiados"]
    if frases := unidades_com_outra_entrada(dados, raiz, sha):
        raise Mudou(recusa_de_entrada(frases))
    pendentes = sorted((u for u in dict.fromkeys(unidades) if not vale(u, dados, sha)), key=_do_contexto)
    a = Arquivo(dados, raiz=raiz) if pendentes else None
    esperadas = {s: entradas(s, dados, raiz, a) for s in sorted({u.temporada for u in pendentes})}

    def depois(i, u, segundos):
        print(f"unidade {i} de {len(pendentes)}: {u.chave}, {segundos or 0:.0f} s", flush=True)
        try:
            agora = conferir()
        except RuntimeError as e:
            raise Mudou(str(e)) from None
        if agora["sha256_vigiados"] != sha:
            raise Mudou("o código ou as regras mudaram durante a rodada")

    _preparar_processos()
    esquecer()
    try:
        if processos == 1:
            for i, u in enumerate(pendentes, 1):
                depois(i, u, rodar_unidade(u, dados, raiz, registro=registro, esperadas=esperadas))
        elif pendentes:
            executor = ProcessPoolExecutor(max_workers=min(processos, len(pendentes)))
            try:
                futuros = {executor.submit(rodar_unidade, u, dados, raiz, None, registro, esperadas): u
                           for u in pendentes}
                for i, futuro in enumerate(as_completed(futuros), 1):
                    depois(i, futuros[futuro], futuro.result())
            finally:
                executor.shutdown(cancel_futures=True)
    finally:
        esquecer()


def _tempos(u, dados, raiz):
    """(segundos, segundos em ajuste) de uma unidade calculada e jogada fora."""
    feito = calcular(u, dados, raiz)
    return feito["segundos"], feito["segundos_ajuste"]


def cronometrar(u: Unidade, dados, raiz=RAIZ, processos=6) -> tuple[float, float]:
    """(tempo de relógio de `processos` cópias da unidade em paralelo, fração do tempo gasta em ajuste).

    Nada é gravado nem devolvido das previsões.
    """
    _preparar_processos()
    esquecer()
    inicio = time.monotonic()
    if processos == 1:
        tempos = [_tempos(u, dados, raiz)]
    else:
        with ProcessPoolExecutor(max_workers=processos) as executor:
            tempos = [f.result() for f in [executor.submit(_tempos, u, dados, raiz) for _ in range(processos)]]
    relogio = time.monotonic() - inicio
    esquecer()
    return relogio, sum(a for _, a in tempos) / max(sum(s for s, _ in tempos), 1e-9)


def cronometrar_calibracao(temporada: str, dados, raiz=RAIZ) -> float:
    """Segundos de um calibrar_unidade da temporada, com a anterior, num processo.

    As previsões são inventadas: o piloto roda antes do congelamento, e calibrar as dos modelos calcularia erro
    deles (D-12). As duas tabelas vão para uma pasta temporária, fora de dados, e são apagadas. O observado é
    refeito do zero, sem o que a disputa e o relatório reaproveitam entre unidades.
    """
    regras = protocolo.carregar_modelos(raiz)
    a = Arquivo(dados, raiz=raiz)
    u, anterior = (Unidade("lightgbm", "pequeno", False, "central", regras["disputa"]["cenario"], 0, s)
                   for s in (temporada, temporada_antes(temporada)))
    sorteio, horizontes = random.Random(0), a.protocolo["horizonte"]["horizontes"]
    for geo in a.municipios:
        a.inicio(geo)  # a leitura do histórico é uma por rodada, e fica fora da conta
    with tempfile.TemporaryDirectory() as temporaria:
        for unidade in (anterior, u):
            _escrever(arquivos(unidade, temporaria)[0], (
                {"referencia": unidade.modelo, "geocodigo": geo, "temporada": unidade.temporada,
                 "sabado_ref": t - TERCA, "sabado_alvo": sabado, "h": h,
                 "nivel_recente": sorteio.choice([0.0, 5.0, 50.0]),
                 "quantis": sorted(round(sorteio.uniform(0, 100), 6) for _ in QUANTIS)}
                for t, alvos in datas([unidade.temporada], horizontes).items()
                for geo in a.municipios for h, (_, sabado) in alvos.items()))
        inicio = time.monotonic()
        calibrar_unidade(u, anterior, a, temporaria, regras)
        return time.monotonic() - inicio
