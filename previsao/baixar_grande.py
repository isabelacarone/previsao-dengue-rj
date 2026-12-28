"""Baixa arquivos grandes em blocos, com manifesto. Uso: python -m previsao.baixar_grande sinan|inmet"""
import hashlib
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTES = {
    "sinan": [f"https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/csv/DENGBR{a}.csv.zip"
              for a in (24, 25, 26)],
    "inmet": [f"https://portal.inmet.gov.br/uploads/dadoshistoricos/{a}.zip" for a in (2024, 2025)],
}


def baixar(url, pasta, tentativas=4):
    nome = url.rsplit("/", 1)[1]
    temporario = pasta / (nome + ".tmp")
    for tentativa in range(tentativas):
        try:
            pedido = urllib.request.Request(url, headers={"User-Agent": "sonda-dados/1.0"})
            sha, total = hashlib.sha256(), 0
            with urllib.request.urlopen(pedido, timeout=60) as r, open(temporario, "wb") as f:
                esperado, versao = r.headers.get("Content-Length"), r.headers.get("Last-Modified")
                while bloco := r.read(1 << 20):
                    f.write(bloco)
                    sha.update(bloco)
                    total += len(bloco)
            if esperado and int(esperado) != total:
                raise OSError(f"{nome}: vieram {total} de {esperado} bytes")
            break
        except OSError:
            if tentativa == tentativas - 1:
                raise
            time.sleep(10 * (tentativa + 1))
    os.replace(temporario, pasta / nome)
    print(nome, total, flush=True)
    return {"arquivo": nome, "url": url, "bytes": total, "sha256": sha.hexdigest(), "modificado_na_fonte": versao,
            "baixado_em": datetime.now(timezone.utc).isoformat(timespec="seconds")}


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in FONTES:
        sys.exit(__doc__)
    destino = RAIZ / "dados/brutos" / sys.argv[1] / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    destino.mkdir(parents=True)
    itens = [baixar(url, destino) for url in FONTES[sys.argv[1]]]
    (destino / "manifesto.json").write_text(json.dumps(itens, ensure_ascii=False, indent=1), encoding="utf-8")
