"""Baixa o clima semanal dos 92 municípios do RJ pelo Mosqlimate, desde 2010, e retoma de onde parou.

Uso: python baixar_clima.py [--max-minutos N]
     python baixar_clima.py conferir <pasta>

Cada semana ganha uma pasta datada nova, com o período inteiro; as anteriores não são alteradas.
Uma coleta interrompida é retomada antes. Depois de retomar uma antiga, rode mais uma vez para obter a da semana.

A coleta que não passa na conferência do fechamento é rejeitada: os arquivos ficam, plano.json vira
plano.rejeitado.json e a execução seguinte abre uma pasta nova. Não passa a que tem contagem que não bate,
município sem nenhuma linha ou com menos semanas que na coleta completa anterior, no período comum às duas.
Falha de rede e tempo esgotado não rejeitam: a coleta é retomada.

Códigos de saída: 0 completo, 3 tempo esgotado (rode de novo), 4 janela da cópia semanal, 5 outra coleta rodando,
6 coleta rejeitada (a próxima execução começa outra).
Usa só a biblioteca padrão, para rodar no servidor sem instalar nada."""
import argparse, csv, hashlib, json, os, sys, time, urllib.parse
from datetime import date, datetime, timedelta
from pathlib import Path

from baixar import RAIZ, buscar, chave, publicar, salvar

URL = "https://api.mosqlimate.org/api/datastore/climate/weekly/?"
PRIMEIROS = (3304557, 3306305, 3303104)  # os 3 que têm clima diário para conferir
TEMPO_ESGOTADO, NA_JANELA, OCUPADO, REJEITADA = 3, 4, 5, 6


def inicio_se1(ano):
    j = date(ano, 1, 4)
    return j - timedelta(days=(j.weekday() + 1) % 7)


def epiweek(dia):
    ano = dia.year + 1
    while inicio_se1(ano) > dia:
        ano -= 1
    return ano * 100 + (dia - inicio_se1(ano)).days // 7 + 1


def semanas(inicio, fim):
    """Todas as SE de inicio a fim, no formato AAAASS."""
    dia, saida = inicio_se1(inicio // 100) + timedelta(weeks=inicio % 100 - 1), []
    while epiweek(dia) <= fim:
        saida.append(epiweek(dia))
        dia += timedelta(days=7)
    return saida


def em_janela(agora):
    """Terça, das 11h30 às 12h30, no horário do servidor: a cópia semanal roda às 12h."""
    return agora.weekday() == 1 and (11, 30) <= (agora.hour, agora.minute) <= (12, 30)


def travar(raiz):
    """Trava solta pelo sistema quando o processo termina, mesmo que morto. Só no Linux."""
    import fcntl
    arquivo = open(raiz / "coleta.lock", "w")
    try:
        fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        arquivo.close()
        return None
    return arquivo


def ler_manifesto(pasta):
    """Itens do manifesto, ou None se ele faltar ou estiver ilegível: a coleta não terminou."""
    try:
        return json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def abrir_pasta(destino, agora):
    """(pasta, plano) da coleta a retomar ou de uma nova; plano None se a desta semana já terminou."""
    pastas = sorted(p.parent for p in destino.glob("*/plano.json"))
    for pasta in pastas:
        if ler_manifesto(pasta) is None:
            return pasta, json.loads((pasta / "plano.json").read_text(encoding="utf-8"))
    semana_anterior = epiweek(agora.date() - timedelta(days=7))
    if pastas and json.loads((pastas[-1] / "plano.json").read_text(encoding="utf-8"))["end"] >= semana_anterior:
        return pastas[-1], None
    with open(RAIZ / "municipios_rj.csv", encoding="utf-8") as f:
        municipios = [[l["slug"], int(l["geocodigo"])] for l in csv.DictReader(f)]
    municipios.sort(key=lambda m: PRIMEIROS.index(m[1]) if m[1] in PRIMEIROS else len(PRIMEIROS))
    plano = {"start": 201001, "end": semana_anterior, "per_page": 300,
             "precip_fixed": True, "municipios": municipios}
    pasta = destino / agora.strftime("%Y-%m-%d_%H%M%S")
    pasta.mkdir(parents=True)
    temporario = pasta / "plano.tmp"
    temporario.write_text(json.dumps(plano, indent=1), encoding="utf-8")
    os.replace(temporario, pasta / "plano.json")
    return pasta, plano


def ler_parcial(pasta):
    """Páginas registradas. Uma última linha cortada por queda é ignorada, e a página é baixada de novo."""
    arquivo, feitas = pasta / "parcial.jsonl", {}
    if arquivo.exists():
        for linha in arquivo.read_text(encoding="utf-8").splitlines():
            try:
                item = json.loads(linha)
            except json.JSONDecodeError:
                continue
            if (pasta / item["arquivo"]).exists():
                feitas[item["arquivo"]] = item
    return feitas


def baixar_pagina(pasta, plano, slug, geo, pagina, cabecalho):
    nome = f"clima_{slug}_{geo}_p{pagina:02d}.json"
    url = URL + urllib.parse.urlencode({
        "start": plano["start"], "end": plano["end"], "geocode": geo, "page": pagina,
        "per_page": plano["per_page"], "precip_fixed": str(plano["precip_fixed"]).lower()})
    corpo = buscar(url, cabecalho)
    dados = json.loads(corpo)
    if not isinstance(dados.get("items"), list) or "total_pages" not in dados.get("pagination", {}):
        raise ValueError(f"resposta inesperada em {nome}")
    temporario = nome + ".tmp"
    (pasta / temporario).unlink(missing_ok=True)
    item = salvar(pasta, temporario, url, corpo) | {"arquivo": nome}
    os.replace(pasta / temporario, pasta / nome)
    with open(pasta / "parcial.jsonl", "a", encoding="utf-8") as f:
        f.write("\n" + json.dumps(item, ensure_ascii=False))
    return item


def semanas_anteriores(pasta, plano):
    """({geocodigo: semanas}, período comum) da coleta completa anterior a esta, ou ({}, vazio)."""
    for outra in sorted((p.parent for p in pasta.parent.glob("*/plano.json")), reverse=True):
        itens = ler_manifesto(outra) if outra.name < pasta.name else None
        if itens is None:
            continue
        antes = json.loads((outra / "plano.json").read_text(encoding="utf-8"))
        vistas = {}
        for item in itens:
            for i in json.loads((outra / item["arquivo"]).read_bytes())["items"]:
                vistas.setdefault(int(i["geocodigo"]), set()).add(int(i["epiweek"]))
        return vistas, set(semanas(max(plano["start"], antes["start"]), min(plano["end"], antes["end"])))
    return {}, set()


def fechar(pasta, plano, feitas, anteriores):
    """Confere as linhas de cada município e só então grava o manifesto. anteriores vem de semanas_anteriores."""
    esperadas, faltas, itens = semanas(plano["start"], plano["end"]), {}, []
    antes, comum = anteriores
    for slug, geo in plano["municipios"]:
        vistas, total = [], None
        for nome in sorted(n for n in feitas if n.startswith(f"clima_{slug}_{geo}_p")):
            dados = json.loads((pasta / nome).read_bytes())
            total = dados["pagination"]["total_items"]
            if any(int(i["geocodigo"]) != geo for i in dados["items"]):
                raise ValueError(f"{nome}: linha de outro município")
            vistas += [int(i["epiweek"]) for i in dados["items"]]
            itens.append(feitas[nome])
        if len(vistas) != total or len(set(vistas)) != len(vistas):
            raise ValueError(f"{slug}: {len(vistas)} linhas, {len(set(vistas))} semanas, total informado {total}")
        if not vistas:
            raise ValueError(f"{slug} ({geo}): nenhuma linha")
        tinha, tem = len(antes.get(geo, set()) & comum), len(set(vistas) & comum)
        if tem < tinha:
            raise ValueError(f"{slug} ({geo}): {tem} semanas no período comum, e a coleta anterior tinha {tinha}")
        faltas[str(geo)] = sorted(set(esperadas) - set(vistas))
    (pasta / "faltas.json").write_text(json.dumps(faltas, indent=1), encoding="utf-8")
    publicar(pasta / "manifesto.json", json.dumps(itens, ensure_ascii=False, indent=1))


def coletar(max_minutos=None, agora=None, relogio=time.monotonic):
    agora = agora or datetime.now()
    if em_janela(agora):
        print("janela da cópia semanal; rode depois das 12h30")
        return NA_JANELA
    destino = RAIZ / "dados" / "brutos" / "mosqlimate-clima-semanal-92"
    destino.mkdir(parents=True, exist_ok=True)
    trava = travar(destino)
    if trava is None:
        print("outra coleta está rodando")
        return OCUPADO
    try:
        limite = None if max_minutos is None else relogio() + 60 * max_minutos
        pasta, plano = abrir_pasta(destino, agora)
        if plano is None:
            print("completo:", pasta.name)
            return 0
        cabecalho, feitas = {"X-UID-Key": chave()}, ler_parcial(pasta)
        for slug, geo in plano["municipios"]:
            pagina = total = 1
            while pagina <= total:
                nome = f"clima_{slug}_{geo}_p{pagina:02d}.json"
                if nome not in feitas:
                    if limite is not None and relogio() >= limite:
                        print("tempo esgotado; páginas prontas:", len(feitas))
                        return TEMPO_ESGOTADO
                    feitas[nome] = baixar_pagina(pasta, plano, slug, geo, pagina, cabecalho)
                    novo = True
                else:
                    novo = False
                total = json.loads((pasta / nome).read_bytes())["pagination"]["total_pages"]
                if novo:
                    print(slug, pagina, "de", total, flush=True)
                pagina += 1
        anteriores = semanas_anteriores(pasta, plano)  # fora do try: defeito na antiga não rejeita a nova
        try:
            fechar(pasta, plano, feitas, anteriores)
        except (ValueError, KeyError, TypeError) as e:
            os.replace(pasta / "plano.json", pasta / "plano.rejeitado.json")
            print(f"coleta rejeitada: {pasta.name}: {type(e).__name__}: {e}")
            return REJEITADA
        print("completo:", pasta.name, len(feitas), "páginas")
        return 0
    finally:
        trava.close()


def conferir(pasta):
    """Levanta ValueError se algum arquivo não bater com o manifesto."""
    itens = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    for item in itens:
        if hashlib.sha256((pasta / item["arquivo"]).read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"{item['arquivo']}: conteúdo diferente do manifesto")
    return len(itens)


if __name__ == "__main__":
    if sys.argv[1:2] == ["conferir"] and len(sys.argv) == 3:
        print(conferir(Path(sys.argv[2])), "arquivos conferidos")
    else:
        p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        p.add_argument("--max-minutos", type=float)
        sys.exit(coletar(p.parse_args().max_minutos))
