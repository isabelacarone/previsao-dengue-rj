"""Baixa os dados brutos da sonda. Uso: python baixar.py casos|clima
Cada execução cria uma pasta nova com a data do download; nada é sobrescrito."""
import hashlib, json, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
MUNICIPIOS = {"rio-de-janeiro": 3304557, "volta-redonda": 3306305, "natividade": 3303104}
INICIO, FIM = "2024-12-29", "2026-12-26"  # SE 202501 a 202651: 104 semanas completas

def chave():
    if not (RAIZ / ".env").exists():
        sys.exit("Crie o .env a partir do .env.example e preencha MOSQLIMATE_API_KEY")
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
        except (urllib.error.URLError, TimeoutError):
            if tentativa == 5:
                raise
        time.sleep(3 * (tentativa + 1))

def salvar(pasta, nome, url, corpo):
    with open(pasta / nome, "xb") as f:  # "x" falha se o arquivo já existir
        f.write(corpo)
    return {"arquivo": nome, "url": url, "bytes": len(corpo), "sha256": hashlib.sha256(corpo).hexdigest(),
            "baixado_em": datetime.now(timezone.utc).isoformat(timespec="seconds")}

def casos(pasta):
    def um(item):
        nome, geo, doenca = item
        q = dict(geocode=geo, disease=doenca, format="csv", ew_start=1, ew_end=53, ey_start=2025, ey_end=2026)
        url = "https://info.dengue.mat.br/api/alertcity?" + urllib.parse.urlencode(q)
        return salvar(pasta, f"{doenca}_{nome}_{geo}.csv", url, buscar(url))
    itens = [(n, g, d) for n, g in MUNICIPIOS.items() for d in ("dengue", "chikungunya")]
    with ThreadPoolExecutor(3) as ex:
        return list(ex.map(um, itens))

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

if __name__ == "__main__":
    if sys.argv[1:] not in (["casos"], ["clima"]):
        sys.exit("Uso: python baixar.py casos|clima")
    alvo = sys.argv[1]
    if alvo == "clima":
        chave()
    fonte = {"casos": "infodengue", "clima": "mosqlimate-era5"}[alvo]
    pasta = RAIZ / "dados" / "brutos" / fonte / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    pasta.mkdir(parents=True, exist_ok=False)
    itens = {"casos": casos, "clima": clima}[alvo](pasta)
    with open(pasta / "manifesto.json", "x", encoding="utf-8") as f:
        json.dump(itens, f, ensure_ascii=False, indent=1)
    print(pasta.relative_to(RAIZ), len(itens), "arquivos")
