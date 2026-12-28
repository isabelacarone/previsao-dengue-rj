"""Mede dias faltantes, vazios e valores fora da faixa no download de clima mais recente."""
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
RAIZ = Path(__file__).resolve().parent
# só downloads completos têm manifesto
pasta = sorted((RAIZ / "dados/brutos/mosqlimate-era5").glob("*/manifesto.json"))[-1].parent
dias = [date(2024, 12, 29) + timedelta(i) for i in range(728)]
series = defaultdict(list)
for arq in sorted(pasta.glob("clima_*.json")):
    series[arq.stem.rsplit("_p", 1)[0]] += json.loads(arq.read_text(encoding="utf-8"))["items"]
print(pasta.name, "| dias esperados:", len(dias), dias[0], "a", dias[-1])
for nome, itens in series.items():
    d = {date.fromisoformat(i["date"][:10]): i for i in itens}
    falta = [x for x in dias if x not in d]
    print(f"\n{nome}: linhas={len(itens)} duplicadas={len(itens)-len(d)} faltam={len(falta)} {[str(x) for x in falta[:15]]}")
    if not d: continue
    print("  ultimo dia:", max(d), "| semanas completas:", sum(all(dias[7*s+k] in d for k in range(7)) for s in range(104)), "de 104")
    campos = [k for k in itens[0] if k not in ("date", "geocodigo", "geocode")]
    print("  vazios:", {k: n for k in campos if (n := sum(i[k] is None for i in itens))})
    for k in campos:
        v = [i[k] for i in itens if isinstance(i[k], (int, float))]
        if v: print(f"  {k}: min={min(v):.2f} media={sum(v)/len(v):.2f} max={max(v):.2f}")
