"""Nota das referências. Uso: python -m previsao.avaliar passado|tempo-real [--dados DIR] [--copias DIR]
[--cenarios ...] [--sementes ...] [--processos N] [--previsoes DIR]

passado pontua as temporadas de teste com atraso simulado, nos três cenários e nas sementes do protocolo,
mais uma rodada com os dados revisados. As semanas são escolhidas pelo alvo: para cada semana da temporada
e cada horizonte h, a data da previsão é a terça seguinte ao sábado_alvo - h semanas. A verdade é o total
do histórico. Só entra o (município, alvo, h) em que as três referências têm previsão.

tempo-real dá nota às previsões gravadas por previsao.prever, sem escrever na pasta delas. Uma semana só
tem nota contra a primeira cópia completa em que o alvo já tem as semanas do protocolo; a cópia usada fica
gravada com a nota. Semana sem previsão aparece como lacuna.

Rodada passado sem todos os cenários e sementes do protocolo é parcial: vai para pastas com o fim
"-parcial", diz isso no cabeçalho e não toca nas tabelas oficiais.

Os resultados ficam em dados/, fora do Git. Cada rodada (cenário e semente) é independente, e rodar em
vários processos dá os mesmos bytes que em um.

Códigos de saída: 0 gravado; 1 (tempo-real) há previsão que não confere com o registro e ficou sem nota, ou há
previsões gravadas e nenhuma cópia completa na pasta de cópias;
5 (passado) há código sem commit ou ele mudou durante a rodada.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean

from previsao import metricas, protocolo
from previsao.arquivo import Arquivo
from previsao.calendario import SEMANA, semanas_da_temporada
from previsao.prever import lacunas, ler_registro
from previsao.referencias import NOMES, Referencias
from previsao.relatorio_dados import tabela

RAIZ = Path(__file__).resolve().parent.parent
GRAVADO, PROBLEMA, SEM_COMMIT = 0, 1, 5
SEIS = timedelta(days=6)  # do domingo ao sábado da semana
TERCA = timedelta(days=3)  # do sábado de referência à data da previsão
QUANTIS = [f"q{n}" for n in protocolo.NIVEIS]
COLUNAS_NOTAS = ["referencia", "cenario", "semente", "geocodigo", "temporada", "sabado_alvo", "h",
                 "wis", "wis_log", "cobre50", "cobre90"]
COLUNAS_QUANTIS = [*COLUNAS_NOTAS[:7], "sabado_ref", "ponto", *QUANTIS]
METRICAS = ("wis_log", "wis", "rel_log", "rel", "cobre50", "cobre90")
COLUNAS_PASSADO = ["referencia", "h", "temporada", "cenario", "capital", "sementes", "n",
                   *(f"{m}{s}" for m in METRICAS for s in ("", "_min", "_max"))]
ROTULOS = {"rapida": "rápida", "revisado": "revisado (otimista)"}


def datas(temporadas, horizontes):
    """{t: {h: (temporada, sábado do alvo)}}, em ordem de data."""
    saida = {}
    for temporada in temporadas:
        for domingo in semanas_da_temporada(temporada):
            for h in horizontes:
                sabado = domingo + SEIS
                saida.setdefault(sabado - h * SEMANA + TERCA, {})[h] = (temporada, sabado)
    return dict(sorted(saida.items()))


@contextmanager
def _gz(caminho):
    """Texto compactado sem hora nem nome no cabeçalho, para a mesma entrada dar os mesmos bytes."""
    with open(caminho, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, compresslevel=6, mtime=0) as g, \
            io.TextIOWrapper(g, encoding="utf-8", newline="") as texto:
        yield texto


def _escritor(f):
    return csv.writer(f, lineterminator="\n")


def _rodada(indice, pasta, dados, copias, raiz, cenario, semente, municipios, temporadas):
    """Um cenário e uma semente. Grava as linhas em pasta e devolve as somas por recorte."""
    inicio = time.monotonic()
    a = Arquivo(dados, copias, cenario, semente, raiz)
    capital = a.protocolo["metricas"]["capital"]
    municipios = municipios or a.municipios
    referencias = Referencias(a)
    agenda = datas(temporadas, a.protocolo["horizonte"]["horizontes"])
    somas, ausentes, incompletos = {}, set(), 0
    # quantis completos só da semente 0
    with _gz(Path(pasta) / f"notas-{indice}.gz") as fn, _gz(Path(pasta) / f"quantis-{indice}.gz") as fq:
        notas, quantis = _escritor(fn), _escritor(fq)
        for i, (t, alvos) in enumerate(agenda.items(), 1):
            previsoes = {}
            for p in referencias.prever(t, municipios, tuple(sorted(alvos))):
                previsoes.setdefault((p["geocodigo"], p["h"]), []).append(p)
                if semente == 0:
                    temporada = alvos[p["h"]][0]
                    quantis.writerow([p["referencia"], cenario, semente, p["geocodigo"], temporada, p["sabado_alvo"],
                                      p["h"], p["sabado_ref"], p["ponto"], *p["quantis"]])
            for geo in municipios:
                for h, (temporada, sabado) in sorted(alvos.items()):
                    y = a.total(geo, sabado - SEIS)
                    if y is None:
                        ausentes.add((geo, sabado))
                        continue
                    grupo = previsoes.get((geo, h), [])
                    if len(grupo) < len(NOMES):
                        incompletos += 1
                        continue
                    for p in grupo:
                        q = p["quantis"]
                        nota = (metricas.wis_log(q, y), metricas.wis(q, y),
                                int(metricas.cobre(q, y, 0.50)), int(metricas.cobre(q, y, 0.90)))
                        notas.writerow([p["referencia"], cenario, semente, geo, temporada, sabado, h,
                                        round(nota[1], 6), round(nota[0], 6), nota[2], nota[3]])
                        soma = somas.setdefault((p["referencia"], h, temporada, geo == capital), [0] * 5)
                        for k, v in enumerate((1, *nota)):
                            soma[k] += v
            if i % 40 == 0:
                print(f"  {cenario}, semente {semente}: data {i} de {len(agenda)}", flush=True)
    return {"somas": somas, "ausentes": ausentes, "incompletos": incompletos, "fontes": a.fontes(max(agenda)),
            "segundos": time.monotonic() - inicio}


def _executar(tarefas, processos):
    """Resultados na ordem das tarefas, com uma linha de andamento por rodada."""
    def andamento(feitas, tarefa, resultado):
        print(f"rodada {feitas} de {len(tarefas)}: {tarefa[5]}, semente {tarefa[6]}, "
              f"{resultado['segundos']:.0f} s", flush=True)

    resultados = [None] * len(tarefas)
    if processos == 1:
        for i, tarefa in enumerate(tarefas):
            resultados[i] = _rodada(*tarefa)
            andamento(i + 1, tarefa, resultados[i])
        return resultados
    executor = ProcessPoolExecutor(max_workers=min(processos, len(tarefas)))
    try:
        futuros = {executor.submit(_rodada, *tarefa): i for i, tarefa in enumerate(tarefas)}
        for feitas, futuro in enumerate(as_completed(futuros), 1):
            i = futuros[futuro]
            resultados[i] = futuro.result()
            andamento(feitas, tarefas[i], resultados[i])
    finally:
        executor.shutdown(cancel_futures=True)
    return resultados


def _juntar(destino, colunas, partes):
    """Cabeçalho e partes, um membro gzip atrás do outro, na ordem das rodadas."""
    with _gz(destino) as f:
        _escritor(f).writerow(colunas)
    with open(destino, "ab") as saida:
        for parte in partes:
            with open(parte, "rb") as f:
                shutil.copyfileobj(f, saida)


def _resumir(rodadas, resultados, temporadas, horizontes, cenarios):
    """Uma linha por referência, horizonte, temporada, cenário e com ou sem a capital."""
    linhas = []
    for capital in ("com", "sem"):
        for temporada in temporadas:
            for h in horizontes:
                for cenario in cenarios:
                    # por semente: {referência: [n, wis_log, wis, cobre50, cobre90]}
                    sementes = []
                    for (c, _), resultado in zip(rodadas, resultados):
                        if c != cenario:
                            continue
                        por_ref = {}
                        for ref in NOMES:
                            partes = [resultado["somas"].get((ref, h, temporada, e_capital)) for e_capital in
                                      ((False, True) if capital == "com" else (False,))]
                            if any(partes):
                                por_ref[ref] = [sum(v) for v in zip(*filter(None, partes))]
                        if por_ref:
                            sementes.append(por_ref)
                    linhas += [_linha(ref, h, temporada, cenario, capital, sementes) for ref in NOMES if sementes]
    return linhas


def _linha(ref, h, temporada, cenario, capital, sementes):
    """Média das sementes, com o mínimo e o máximo. O WIS relativo soma as sementes antes de dividir."""
    n = [s[ref][0] for s in sementes]
    linha = {"referencia": ref, "h": h, "temporada": temporada, "cenario": cenario, "capital": capital,
             "sementes": len(sementes), "n": round(fmean(n), 2)}
    for metrica, k in (("wis_log", 1), ("wis", 2), ("cobre50", 3), ("cobre90", 4)):
        valores = [s[ref][k] / s[ref][0] for s in sementes]
        linha |= _faixa(metrica, fmean(valores), valores)
    for metrica, k in (("rel_log", 1), ("rel", 2)):
        junto = metricas.relativo(sum(s[ref][k] for s in sementes), sum(s["ultima_semana"][k] for s in sementes))
        cada = [v for s in sementes if (v := metricas.relativo(s[ref][k], s["ultima_semana"][k])) is not None]
        linha |= _faixa(metrica, junto, cada)
    return linha


def _faixa(metrica, centro, valores):
    arredondar = lambda v: "" if v is None else round(v, 6)
    return {metrica: arredondar(centro), f"{metrica}_min": arredondar(min(valores, default=None)),
            f"{metrica}_max": arredondar(max(valores, default=None))}


def numero(v, casas):
    """Número com vírgula decimal, ou "sem valor"."""
    return "sem valor" if v in ("", None) else f"{v:.{casas}f}".replace(".", ",")


FORMATOS = {"wis_log": ("WIS em log(casos + 1), escala principal", 1, 3), "wis": ("WIS em casos", 1, 1),
            "rel_log": ("WIS relativo em log", 1, 2), "rel": ("WIS relativo em casos", 1, 2),
            "cobre50": ("Cobertura do intervalo de 50% (%)", 100, 1),
            "cobre90": ("Cobertura do intervalo de 90% (%)", 100, 1)}


def _celula(linha, metrica, destaque):
    if linha is None:
        return "sem previsão"
    if metrica == "n":
        return numero(linha["n"], 0)
    _, fator, casas = FORMATOS[metrica]
    v, baixo, alto = (linha[f"{metrica}{s}"] for s in ("", "_min", "_max"))
    texto = numero(v if v == "" else v * fator, casas)
    if destaque:
        texto = f"**{texto}**"
    if linha["sementes"] > 1 and baixo != "":
        texto += f" ({numero(baixo * fator, casas)} a {numero(alto * fator, casas)})"
    return texto


def _markdown(linhas, temporadas, horizontes, cenarios, principal, commits_protocolo, parcial=None):
    titulo, aviso = "# Passado com atraso simulado", ""
    if parcial:
        titulo += " (rodada parcial)"
        aviso = f"\n**Rodada parcial**, com {parcial}. Não é a tabela oficial.\n"
    if len(commits_protocolo) > 1:
        aviso += (f"\n**Atenção:** `protocolo.toml` tem mais de um commit ({len(commits_protocolo)}). "
                 "Alguma regra pode ter mudado depois de uma nota já vista.\n")
    partes = [f"""{titulo}

Notas das três referências nas temporadas {", ".join(temporadas)}. O que cada data podia ver é simulado: uma parte dos casos das semanas recentes ainda não tinha chegado. Nenhuma destas previsões foi gravada na época.
{aviso}
- As curvas de atraso são premissa, não medida. A central dá o número principal, em negrito. A rápida e a lenta vêm sempre ao lado.
- A coluna revisado usa os dados como estão hoje, sem atraso nenhum. O resultado é otimista e ela não conta como cenário.
- A verdade é o total do histórico. O alvo mais recente pode estar incompleto.
- h é o horizonte em semanas, e h = 1 é a semana em andamento.
- WIS: quanto menor, melhor. A escala principal é log(casos + 1). A escala em casos pesa mais os municípios com muitos casos.
- WIS relativo: a soma do WIS da referência dividida pela soma do WIS de `ultima_semana`, nos mesmos municípios e semanas. Abaixo de 1, ela se saiu melhor que repetir a última semana.
- Cobertura: em quantas previsões o valor observado caiu dentro do intervalo. O esperado fica perto de 50% e de 90%.
- Entre parênteses, o menor e o maior valor entre as sementes do sorteio do atraso.
- Previsões: quantas foram pontuadas por referência. Só entra a semana de um município em que as três têm previsão.
"""]
    por_chave = {(l["capital"], l["temporada"], l["h"], l["referencia"], l["cenario"]): l for l in linhas}
    cabecalho = ["temporada", "h", "referência", *(ROTULOS.get(c, c) for c in cenarios)]
    titulos = {m: f[0] for m, f in FORMATOS.items()} | {"n": "Previsões pontuadas"}
    for capital in ("com", "sem"):
        partes.append(f"## Municípios {capital} a capital\n")
        for metrica in (*METRICAS, "n"):
            corpo = [[temporada, h, ref, *(_celula(por_chave.get((capital, temporada, h, ref, c)), metrica,
                                                   c == principal and metrica != "n") for c in cenarios)]
                     for temporada in temporadas for h in horizontes for ref in NOMES]
            partes.append(f"### {titulos[metrica]}, {capital} a capital\n\n{tabela(cabecalho, corpo)}\n")
    return "\n".join(partes)


def _mudou(raiz, antes, depois):
    """Se o código ou o protocolo mudou entre os dois registros. Commit só de documento não conta."""
    if antes | {"commit_codigo": None} != depois | {"commit_codigo": None}:
        return True
    if antes["commit_codigo"] == depois["commit_codigo"]:
        return False
    comando = ["git", "diff", "--quiet", antes["commit_codigo"], depois["commit_codigo"], "--", *protocolo.VIGIADOS]
    return subprocess.run(comando, cwd=raiz, capture_output=True, check=False).returncode != 0


def passado(dados=RAIZ / "dados", copias=None, cenarios=None, sementes=None, processos=None, saida=None,
            municipios=None, temporadas=None, raiz=RAIZ, proveniencia=None):
    """Pontua o passado e devolve o código de saída. Os resultados vão para saida (por padrão, dados).

    municipios, temporadas e proveniencia são trocáveis no teste.
    """
    conferir = proveniencia or (lambda: protocolo.proveniencia(raiz))
    try:
        registro = conferir()
    except RuntimeError as e:
        print(e)
        return SEM_COMMIT
    regras = protocolo.carregar(raiz)
    atraso, principal_ = regras["atraso"], regras["atraso"]["principal"]
    cenarios = cenarios or [*atraso["cenarios"], "revisado"]
    # o principal primeiro e o revisado por último
    cenarios = sorted(dict.fromkeys(cenarios), key=lambda c: (c == "revisado", c != principal_))
    sementes = sorted(set(atraso["sementes"] if sementes is None else sementes))
    temporadas = temporadas or regras["temporadas"]["teste"]
    horizontes = regras["horizonte"]["horizontes"]
    rodadas = [(c, s) for c in cenarios for s in ([0] if c == "revisado" else sementes)]
    # deixa 2 núcleos livres e não passa de 6, para não pesar no computador
    processos = processos or max(1, min(6, (os.cpu_count() or 1) - 2))

    parcial = None
    if set(cenarios) != {*atraso["cenarios"], "revisado"} or set(sementes) != set(atraso["sementes"]):
        parcial = f"cenários {', '.join(cenarios)} e sementes {', '.join(map(str, sementes))}"
    saida = Path(saida or dados)
    sufixo = "-parcial" if parcial else ""
    linhas_dir, tabelas_dir = saida / f"previsoes/retrospectiva{sufixo}", saida / f"derivados/avaliacao{sufixo}"
    linhas_dir.mkdir(parents=True, exist_ok=True)
    tabelas_dir.mkdir(parents=True, exist_ok=True)
    inicio = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="rodada-", dir=linhas_dir) as tmp:
        tmp = Path(tmp)
        tarefas = [(i, tmp, dados, copias, raiz, c, s, municipios, temporadas) for i, (c, s) in enumerate(rodadas)]
        resultados = _executar(tarefas, processos)
        try:
            mudou = _mudou(raiz, registro, conferir())
        except RuntimeError as e:
            print(e)
            mudou = True
        if mudou:
            print("o código ou o protocolo mudou durante a rodada; nada gravado")
            return SEM_COMMIT

        _juntar(tmp / "notas.csv.gz", COLUNAS_NOTAS, [tmp / f"notas-{i}.gz" for i in range(len(rodadas))])
        _juntar(tmp / "quantis.csv.gz", COLUNAS_QUANTIS, [tmp / f"quantis-{i}.gz" for i in range(len(rodadas))])
        linhas = _resumir(rodadas, resultados, temporadas, horizontes, cenarios)
        with open(tmp / "passado.csv", "w", encoding="utf-8", newline="") as f:
            escritor = csv.DictWriter(f, fieldnames=COLUNAS_PASSADO, lineterminator="\n")
            escritor.writeheader()
            escritor.writerows(linhas)
        texto = _markdown(linhas, temporadas, horizontes, cenarios, principal_, registro["commits_protocolo"],
                          parcial)
        (tmp / "passado.md").write_text(texto, encoding="utf-8", newline="\n")
        ausentes = sorted(set().union(*(r["ausentes"] for r in resultados)))
        (tmp / "passado.json").write_text(json.dumps({
            "proveniencia": registro,
            "fontes": dict(sorted({k: v for r in resultados for k, v in r["fontes"].items()}.items())),
            "rodadas": rodadas,
            "temporadas": temporadas,
            "alvos_ausentes": [[geo, str(sabado)] for geo, sabado in ausentes],
            # somado nas rodadas: (município, alvo, h) com verdade e sem as três previsões
            "sem_as_tres_referencias": sum(r["incompletos"] for r in resultados),
        }, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")

        for nome in ("notas.csv.gz", "quantis.csv.gz"):
            os.replace(tmp / nome, linhas_dir / nome)
        for nome in ("passado.csv", "passado.md", "passado.json"):
            os.replace(tmp / nome, tabelas_dir / nome)
    print(f"gravado em {tabelas_dir} e {linhas_dir}, {time.monotonic() - inicio:.0f} s")
    return GRAVADO


COLUNAS_REAL = ["sabado_ref", "as_of", "referencia", "geocodigo", "h", "sabado_alvo",
                "wis", "wis_log", "cobre50", "cobre90", "copia_da_verdade"]


def _ler_previsoes(pasta):
    """Linhas dos CSV que conferem com o .json ao lado, o número de CSV e os que não conferem."""
    linhas, arquivos, problemas = [], sorted(Path(pasta).glob("*.csv")), []
    for arquivo in arquivos:
        conteudo, dito = arquivo.read_bytes(), ler_registro(arquivo)
        if dito is None or dito["sha256"] != hashlib.sha256(conteudo).hexdigest():
            problemas.append(arquivo.name)
            continue
        linhas += csv.DictReader(io.StringIO(conteudo.decode("utf-8")))
    return linhas, len(arquivos), problemas


def tempo_real(dados=RAIZ / "dados", copias=None, previsoes=None, hoje=None, raiz=RAIZ):
    """Dá nota às previsões gravadas que já têm idade e devolve o código de saída. hoje é trocável no teste."""
    dados, hoje = Path(dados), hoje or date.today()
    previsoes = Path(previsoes) if previsoes else dados / "previsoes/tempo-real"
    a = Arquivo(dados, copias, raiz=raiz)
    regras, capital = a.protocolo["teste_real"], a.protocolo["metricas"]["capital"]
    idade = regras["semanas_para_nota"] * SEMANA
    linhas, gravadas, problemas = _ler_previsoes(previsoes)

    grupos = {}
    for p in linhas:
        chave = (date.fromisoformat(p["sabado_alvo"]), int(p["geocodigo"]), int(p["h"]))
        grupos.setdefault(chave, []).append(p)
    # a primeira cópia cujo sábado de referência está pelo menos essa idade depois do alvo
    verdades = {sabado: a.primeira_copia(sabado + idade + timedelta(days=1), hoje) for sabado, _, _ in grupos}
    notas, somas, ausentes, incompletos = [], {}, set(), 0
    for (sabado, geo, h), grupo in sorted(grupos.items()):
        copia = verdades[sabado]
        if copia is None:
            continue
        y = a.valor_na_copia(copia, geo, sabado - SEIS)
        if y is None:
            ausentes.add((geo, sabado))
            continue
        por_ref = {p["referencia"]: p for p in grupo}
        if set(por_ref) != set(NOMES):
            incompletos += 1
            continue
        for nome in NOMES:
            p = por_ref[nome]
            q = [float(p[c]) for c in QUANTIS]
            nota = (metricas.wis_log(q, y), metricas.wis(q, y),
                    int(metricas.cobre(q, y, 0.50)), int(metricas.cobre(q, y, 0.90)))
            notas.append([p["sabado_ref"], p["as_of"], nome, geo, h, sabado, round(nota[1], 6), round(nota[0], 6),
                          nota[2], nota[3], copia.name])
            soma = somas.setdefault((nome, h, geo == capital), [0] * 5)
            for k, v in enumerate((1, *nota)):
                soma[k] += v

    saida = dados / "derivados/avaliacao"
    saida.mkdir(parents=True, exist_ok=True)
    with open(saida / "tempo-real.csv", "w", encoding="utf-8", newline="") as f:
        escritor = _escritor(f)
        escritor.writerow(COLUNAS_REAL)
        escritor.writerows(notas)
    avaliadas = sum(v is not None for v in verdades.values())
    faltam = lacunas(previsoes, hoje, regras["primeira_terca"])
    completas = a.copias_completas()
    partes = [f"""# Teste real

Notas das previsões gravadas a cada terça, com os dados que havia no dia. Uma semana só recebe nota {regras["semanas_para_nota"]} semanas depois, contra a primeira cópia semanal com essa idade. O passado com atraso simulado sai em outro relatório, e os dois não se somam.

Situação em {hoje}:

- Cópias semanais completas encontradas: {len(completas)}
- Cópia mais recente: {completas[-1].name if completas else "nenhuma"}
- Previsões gravadas: {gravadas}
- Semanas-alvo previstas: {len(verdades)}
- Semanas-alvo avaliadas: {avaliadas}
- Semanas-alvo pendentes: {len(verdades) - avaliadas}
- Alvos ausentes na cópia da verdade, sem nota: {len(ausentes)}
- Casos sem as três referências, sem nota: {incompletos}
- Terças sem previsão, que não são refeitas: {", ".join(map(str, faltam)) or "nenhuma"}
"""]
    if problemas:
        partes.append("Arquivos sem nota porque o CSV não confere com o registro ao lado: "
                      f"{', '.join(problemas)}.\n")
    if not notas:
        partes.append("Nenhuma semana tem nota ainda.\n")
    else:
        cabecalho = ["referência", "h", "previsões", "WIS em log", "WIS em casos", "relativo em log",
                     "relativo em casos", "cobertura 50% (%)", "cobertura 90% (%)"]
        for rotulo, capitais in (("com a capital", (False, True)), ("sem a capital", (False,))):
            juntas = {}
            for (nome, h, e_capital), soma in somas.items():
                if e_capital in capitais:
                    juntas[nome, h] = [x + y for x, y in zip(juntas.get((nome, h), [0] * 5), soma)]
            corpo = []
            for h in a.protocolo["horizonte"]["horizontes"]:
                for nome in NOMES:
                    if (nome, h) not in juntas:
                        continue
                    n, wl, w, c50, c90 = juntas[nome, h]
                    ultima = juntas["ultima_semana", h]
                    corpo.append([nome, h, n, numero(wl / n, 3), numero(w / n, 1),
                                  numero(metricas.relativo(wl, ultima[1]), 2),
                                  numero(metricas.relativo(w, ultima[2]), 2),
                                  numero(100 * c50 / n, 1), numero(100 * c90 / n, 1)])
            partes.append(f"## Municípios {rotulo}\n\n{tabela(cabecalho, corpo) if corpo else 'Sem nota.'}\n")
    (saida / "tempo-real.md").write_text("\n".join(partes), encoding="utf-8", newline="\n")
    print(f"gravado em {saida}: {gravadas} previsões, {avaliadas} semanas-alvo avaliadas")
    for nome in problemas:
        print(f"{nome}: não confere com o registro")
    if gravadas and not completas:
        # sem isto, um --copias errado deixaria toda semana pendente para sempre
        print(f"nenhuma cópia semanal completa em {a.copias}; há previsões gravadas, confira --copias")
        return PROBLEMA
    return PROBLEMA if problemas else GRAVADO


def principal(argv=None):
    p = argparse.ArgumentParser(prog="python -m previsao.avaliar", description="Nota das referências.")
    p.add_argument("modo", choices=["passado", "tempo-real"])
    p.add_argument("--dados", default=RAIZ / "dados", help="pasta dados")
    p.add_argument("--copias", help="pasta com as cópias semanais")
    p.add_argument("--cenarios", nargs="+", help="cenários do protocolo e revisado; sem isto, todos")
    p.add_argument("--sementes", nargs="+", type=int, help="sementes; sem isto, as do protocolo")
    p.add_argument("--processos", type=int, help="rodadas em paralelo")
    p.add_argument("--previsoes", help="pasta com os CSV gravados (do servidor ou do backup)")
    args = p.parse_args(argv)
    if args.modo == "tempo-real":
        return tempo_real(args.dados, args.copias, args.previsoes)
    return passado(args.dados, args.copias, args.cenarios, args.sementes, args.processos)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(principal())
