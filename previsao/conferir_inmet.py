"""Compara o clima semanal da base com estações do INMET. Uso: python -m previsao.conferir_inmet

O ERA5-Land é a média de uma área e a estação é um ponto, então diferença não quer dizer erro. Nada é corrigido.
Escolhas do projeto: dia com pelo menos 20 horas; semana de chuva com 7 dias válidos, de temperatura e umidade com 5;
estação com pelo menos 80% das semanas de temperatura.
"""
import csv
import hashlib
import io
import json
import zipfile
from datetime import date, timedelta
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import duckdb

from previsao import clima
from previsao.calendario import grade
from previsao.relatorio_dados import tabela

RAIZ = Path(__file__).resolve().parent.parent
# centroides da malha municipal do IBGE: servicodados.ibge.gov.br/api/v3/malhas/municipios/<geocodigo>/metadados
MUNICIPIOS = {3304557: ("Rio de Janeiro", -22.9255, -43.458), 3306305: ("Volta Redonda", -22.4909, -44.0889),
              3303104: ("Natividade", -21.0416, -41.9313)}
DENTRO = {3304557: "RIO DE JANEIRO"}  # no Rio, prefere estação dentro do município
PRIMEIRO_DIA, ULTIMO_DIA = date(2024, 1, 1), date(2025, 12, 31)
HORAS_MINIMAS, COBERTURA_MINIMA = 20, 0.8
DIAS_MINIMOS = {"temp_min": 5, "temp_med": 5, "temp_max": 5, "umid_med": 5, "precip_tot": 7}
COLUNAS = {"precip_tot": "PRECIPITAÇÃO TOTAL", "temp_med": "TEMPERATURA DO AR - BULBO SECO",
           "temp_max": "TEMPERATURA MÁXIMA NA HORA ANT", "temp_min": "TEMPERATURA MÍNIMA NA HORA ANT",
           "umid_med": "UMIDADE RELATIVA DO AR"}
NO_DIA = {"precip_tot": sum, "temp_max": max, "temp_min": min,
          "temp_med": lambda v: sum(v) / len(v), "umid_med": lambda v: sum(v) / len(v)}


def haversine(lat1, lon1, lat2, lon2):
    """Distância em km."""
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    return 2 * 6371 * asin(sqrt(sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2))


def numero(texto):
    """None quando a leitura falta: vazio, Null, 9999 ou -9999."""
    texto = texto.strip().replace(",", ".")
    if texto.lower() in ("", "null"):
        return None
    valor = float(texto)
    return None if abs(valor) >= 9999 else valor


def ler_cabecalho(f):
    campos = {}
    for _ in range(8):
        nome, _, valor = f.readline().strip().partition(";")
        campos[nome.split(":")[0]] = valor.strip()
    return {"codigo": campos["CODIGO (WMO)"], "nome": campos["ESTACAO"], "uf": campos["UF"],
            "lat": numero(campos["LATITUDE"]), "lon": numero(campos["LONGITUDE"])}


def listar(zips):
    """{código: estação} do Sudeste, com o arquivo de cada ano."""
    estacoes = {}
    for z in zips:
        for nome in z.namelist():
            if "_SE_" in nome:
                with z.open(nome) as f:
                    e = ler_cabecalho(io.TextIOWrapper(f, "latin-1"))
                if e["lat"] is not None and e["lon"] is not None:
                    estacoes.setdefault(e["codigo"], e | {"arquivos": []})["arquivos"].append((z, nome))
    return estacoes


def ler_dias(arquivos):
    """{coluna: {dia UTC: valor}}, só com dias que têm horas suficientes."""
    horas = {c: {} for c in COLUNAS}
    for z, nome in arquivos:
        with z.open(nome) as bruto:
            f = io.TextIOWrapper(bruto, "latin-1", newline="")
            ler_cabecalho(f)
            leitor = csv.reader(f, delimiter=";")
            titulos = next(leitor)
            posicao = {c: next(i for i, t in enumerate(titulos) if t.startswith(p)) for c, p in COLUNAS.items()}
            for linha in leitor:
                dia = date.fromisoformat(linha[0].replace("/", "-"))
                for c, i in posicao.items():
                    if (v := numero(linha[i])) is not None:
                        horas[c].setdefault(dia, []).append(v)
    return {c: {d: NO_DIA[c](v) for d, v in dias.items() if len(v) >= HORAS_MINIMAS} for c, dias in horas.items()}


def por_semana(dias, semanas):
    """{coluna: {domingo: valor}}, como no Mosqlimate: média dos dias, e soma para a chuva."""
    saida = {}
    for c, minimo in DIAS_MINIMOS.items():
        saida[c] = {}
        for domingo in semanas:
            v = [dias[c][d] for i in range(7) if (d := domingo + timedelta(days=i)) in dias[c]]
            if len(v) >= minimo:
                saida[c][domingo] = sum(v) if c == "precip_tot" else sum(v) / len(v)
    return saida


def escolher(geo, estacoes, semanas):
    """(estação, distância, valores semanais, rejeitadas) da mais próxima com cobertura; estação None se não houver."""
    _, lat, lon = MUNICIPIOS[geo]
    dentro = DENTRO.get(geo)
    candidatas = sorted(((haversine(lat, lon, e["lat"], e["lon"]), c) for c, e in estacoes.items()),
                        key=lambda x: (dentro is not None and not estacoes[x[1]]["nome"].upper().startswith(dentro), x[0]))
    rejeitadas = []
    for distancia, codigo in candidatas:
        if distancia > 150:
            continue
        valores = por_semana(ler_dias(estacoes[codigo]["arquivos"]), semanas)
        cobertura = len(valores["temp_med"]) / len(semanas)
        if cobertura >= COBERTURA_MINIMA:
            return estacoes[codigo], distancia, valores, rejeitadas
        rejeitadas.append((estacoes[codigo]["nome"], distancia, cobertura))
    return None, None, None, rejeitadas


def metricas(base, estacao):
    """n, viés (base menos estação), erro absoluto médio e correlação nas semanas em comum."""
    pares = [(base[d], v) for d, v in estacao.items() if base.get(d) is not None]
    n = len(pares)
    if n < 2:
        return n, None, None, None
    mx, my = sum(x for x, _ in pares) / n, sum(y for _, y in pares) / n
    sxy = sum((x - mx) * (y - my) for x, y in pares)
    sxx, syy = sum((x - mx) ** 2 for x, _ in pares), sum((y - my) ** 2 for _, y in pares)
    return n, mx - my, sum(abs(x - y) for x, y in pares) / n, sxy / sqrt(sxx * syy) if sxx and syy else None


def gerar(raiz=RAIZ):
    pasta = clima.pasta_completa("inmet", raiz)
    itens = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    for item in itens:
        with open(pasta / item["arquivo"], "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != item["sha256"]:
                raise ValueError(f"{item['arquivo']}: conteúdo diferente do manifesto")
    # só semanas inteiras dentro dos dois anos baixados
    semanas = [d for d in grade(PRIMEIRO_DIA, ULTIMO_DIA) if d + timedelta(days=6) <= ULTIMO_DIA]
    arquivo = (raiz / "dados/derivados/base/base.parquet").as_posix()
    blocos, resumo = [], []
    zips = [zipfile.ZipFile(pasta / i["arquivo"]) for i in itens]
    try:
        estacoes = listar(zips)
        for geo, (nome, *_) in MUNICIPIOS.items():
            e, distancia, valores, rejeitadas = escolher(geo, estacoes, semanas)
            puladas = "; ".join(f"{n} ({d:.0f} km, {c:.1%} das semanas)" for n, d, c in rejeitadas) or "nenhuma"
            if e is None:
                resumo.append([nome, "não conferido", "", ""])
                blocos.append(f"## {nome}\n\nNão conferido: nenhuma estação com cobertura. Puladas: {puladas}.\n")
                continue
            resumo.append([nome, f"{e['nome']} ({e['codigo']}, {e['uf']})", f"{distancia:.0f} km",
                           f"{len(valores['temp_med']) / len(semanas):.0%}"])
            linhas = []
            for c in DIAS_MINIMOS:
                base = dict(duckdb.sql(f"SELECT data_iniSE, {c} FROM '{arquivo}' WHERE geocodigo = {geo}").fetchall())
                n, vies, erro, corr = metricas(base, valores[c])
                f = lambda v, s: "sem dado" if v is None else format(v, s)
                linhas.append([c, n, f(vies, "+.2f"), f(erro, ".2f"), f(corr, ".2f")])
            blocos.append(f"## {nome}\n\nEstações mais próximas puladas por falta de dados: {puladas}.\n\n" + tabela(
                ["Coluna", "Semanas", "Viés", "Erro médio", "Correlação"], linhas) + "\n")
    finally:
        for z in zips:
            z.close()
    texto = f"""# Clima da base contra o INMET

Semanas inteiras de 2024 e 2025. Viés é a base menos a estação. Temperatura em °C, umidade em %, chuva em mm por semana.

O ERA5-Land é a média de uma área e a estação é um ponto, então diferença não quer dizer erro. O dia da estação está em UTC; o Mosqlimate não informa o fuso.

{tabela(["Município", "Estação", "Distância do centro do município", "Semanas com temperatura"], resumo)}

{chr(10).join(blocos)}"""
    saida = raiz / "dados/derivados/conferencia"
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "inmet.md").write_text(texto, encoding="utf-8")
    return saida / "inmet.md"


if __name__ == "__main__":
    print(gerar().relative_to(RAIZ))
