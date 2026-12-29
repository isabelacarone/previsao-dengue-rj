"""Baixa os dados brutos da sonda. Uso: python baixar.py casos|clima|semanal|historico|populacao
"semanal" guarda a versão de hoje dos casos nos 92 municípios do RJ, porque a API não devolve versões antigas.
"historico" guarda dengue desde 2010 nos 92 municípios; quem não tiver resposta válida vai para falhas.json.
"populacao" guarda as estimativas e os Censos do IBGE para os municípios do RJ.
Cada execução cria uma pasta nova com a data do download; nada é sobrescrito."""
import csv, hashlib, http.client, json, os, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
MUNICIPIOS = {"rio-de-janeiro": 3304557, "volta-redonda": 3306305, "natividade": 3303104}
INICIO, FIM = "2024-12-29", "2026-12-26"  # SE 202501 a 202651: 104 semanas completas

def chave():
    if not (RAIZ / ".env").exists():
        sys.exit("Crie um arquivo .env com a linha MOSQLIMATE_API_KEY=sua-chave")
    for linha in (RAIZ / ".env").read_text(encoding="utf-8-sig").splitlines():
        nome, _, valor = linha.partition("=")
        if nome.strip() == "MOSQLIMATE_API_KEY" and valor.strip():
            return valor.strip().strip("\"'")
    sys.exit("MOSQLIMATE_API_KEY está vazia no .env")

INTERVALO = 0.25  # no máximo 4 pedidos/s
ESPERA_429 = 62  # o Mosqlimate bloqueou após ~10 pedidos; espera a janela abrir de novo
_trava = threading.Lock()

def esperar_vez():
    with _trava:
        time.sleep(INTERVALO)

def buscar(url, headers=None):
    for tentativa in range(6):
        esperar_vez()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "sonda-dados/1.0", **(headers or {})})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429 or tentativa == 5:
                raise
            if e.code == 429:
                time.sleep(ESPERA_429)
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead):
            if tentativa == 5:
                raise
        time.sleep(3 * (tentativa + 1))

def salvar(pasta, nome, url, corpo):
    with open(pasta / nome, "xb") as f:  # "x" falha se o arquivo já existir
        f.write(corpo)
    return {"arquivo": nome, "url": url, "bytes": len(corpo), "sha256": hashlib.sha256(corpo).hexdigest(),
            "baixado_em": datetime.now(timezone.utc).isoformat(timespec="seconds")}

def publicar(caminho, texto):
    """Grava por arquivo temporário, para o destino só aparecer inteiro, mesmo com queda de energia."""
    temporario = caminho.with_suffix(".tmp")
    try:
        with open(temporario, "w", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporario, caminho)
    finally:
        temporario.unlink(missing_ok=True)

def casos(pasta, ano_ini=2025, ano_fim=2026, municipios=MUNICIPIOS, paralelos=3, doencas=("dengue", "chikungunya")):
    def um(item):
        nome, geo, doenca = item
        q = dict(geocode=geo, disease=doenca, format="csv", ew_start=1, ew_end=53, ey_start=ano_ini, ey_end=ano_fim)
        url = "https://info.dengue.mat.br/api/alertcity?" + urllib.parse.urlencode(q)
        corpo = buscar(url)
        # a API responde 200 mesmo com erro; sem esta checagem a cópia ruim passaria por boa
        if not corpo.startswith(b"data_iniSE") or corpo.count(b"\n") < 2:
            raise ValueError(f"resposta inesperada de {url}: {corpo[:200]!r}")
        return salvar(pasta, f"{doenca}_{nome}_{geo}.csv", url, corpo)
    itens = [(n, g, d) for n, g in municipios.items() for d in doencas]
    with ThreadPoolExecutor(paralelos) as ex:
        return list(ex.map(um, itens))

def semanal(pasta):
    ano = datetime.now().year  # as revisões passam de 52 semanas, então cobre os 2 anos anteriores
    with open(RAIZ / "municipios_rj.csv", encoding="utf-8") as f:
        municipios = {l["slug"]: int(l["geocodigo"]) for l in csv.DictReader(f)}
    return casos(pasta, ano - 2, ano, municipios, paralelos=1)  # um pedido por vez, para não pesar na API

def historico(pasta):
    ano = datetime.now().year
    with open(RAIZ / "municipios_rj.csv", encoding="utf-8") as f:
        municipios = {l["slug"]: int(l["geocodigo"]) for l in csv.DictReader(f)}
    itens, falhas = [], []
    for nome, geo in municipios.items():
        try:
            itens += casos(pasta, 2010, ano, {nome: geo}, paralelos=1, doencas=("dengue",))
        except ValueError as e:  # resposta inválida; erro de rede interrompe tudo e deixa a pasta sem manifesto
            falhas.append({"geocodigo": geo, "motivo": str(e)})
    with open(pasta / "falhas.json", "x", encoding="utf-8") as f:
        json.dump(falhas, f, ensure_ascii=False, indent=1)
    return itens

def clima(pasta):
    cab = {"X-UID-Key": chave()}
    def um(item):
        nome, geo = item
        saida, pagina, total = [], 1, 1
        while pagina <= total:
            q = dict(start=INICIO, end=FIM, geocode=geo, page=pagina, per_page=100)
            url = "https://api.mosqlimate.org/api/datastore/climate/?" + urllib.parse.urlencode(q)
            corpo = buscar(url, cab)
            total = json.loads(corpo)["pagination"]["total_pages"]
            saida.append(salvar(pasta, f"clima_{nome}_{geo}_p{pagina:02d}.json", url, corpo))
            pagina += 1
        return saida
    with ThreadPoolExecutor(1) as ex:
        return [r for lista in ex.map(um, MUNICIPIOS.items()) for r in lista]

def populacao(pasta):
    # estimativas não existem para 2010, 2022 e 2023; 2009 cobre as semanas até sair o Censo 2010
    tabelas = {"estimativas": (6579, f"2009|2011-2021|2024-{datetime.now().year}", 9324, ""),
               "censo2010": (202, "2010", 93, "&classificacao=" + urllib.parse.quote("2[0]|1[0]")),
               "censo2022": (4714, "2022", 93, "")}
    itens = []
    for nome, (agregado, periodos, variavel, extra) in tabelas.items():
        url = (f"https://servicodados.ibge.gov.br/api/v3/agregados/{agregado}/periodos/{urllib.parse.quote(periodos)}"
               f"/variaveis/{variavel}?localidades={urllib.parse.quote('N6[N3[33]]')}{extra}")
        corpo = buscar(url)
        if len(json.loads(corpo)[0]["resultados"][0]["series"]) != 92:
            raise ValueError(f"{nome}: esperava 92 municípios")
        itens.append(salvar(pasta, f"{nome}.json", url, corpo))
    return itens

FONTES = {"casos": (casos, "infodengue"), "clima": (clima, "mosqlimate-era5"),
          "semanal": (semanal, "infodengue-semanal"), "historico": (historico, "infodengue-historico"),
          "populacao": (populacao, "ibge-populacao")}

def executar(alvo):
    if alvo == "clima":
        chave()
    baixa, fonte = FONTES[alvo]
    pasta = RAIZ / "dados" / "brutos" / fonte / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    pasta.mkdir(parents=True, exist_ok=False)
    itens = baixa(pasta)
    publicar(pasta / "manifesto.json", json.dumps(itens, ensure_ascii=False, indent=1))
    print(pasta.relative_to(RAIZ), len(itens), "arquivos")

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in FONTES:
        sys.exit("Uso: python baixar.py casos|clima|semanal|historico|populacao")
    executar(sys.argv[1])
