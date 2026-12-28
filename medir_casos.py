"""Mede semanas faltantes e zeradas no download de casos mais recente."""
import csv, statistics as st
from datetime import date, timedelta
from pathlib import Path
RAIZ = Path(__file__).resolve().parent
# só downloads completos têm manifesto
pasta = sorted((RAIZ / "dados/brutos/infodengue").glob("*/manifesto.json"))[-1].parent
esperadas = [date(2024, 12, 29) + timedelta(7 * i) for i in range(104)]
print(pasta.name, "| esperadas:", len(esperadas), esperadas[0], "a", esperadas[-1])
for arq in sorted(pasta.glob("*.csv")):
    linhas = list(csv.DictReader(open(arq, encoding="utf-8")))
    d = {date.fromisoformat(l["data_iniSE"]): l for l in linhas}
    falta = [x for x in esperadas if x not in d]
    s = [d[x] for x in esperadas if x in d]
    c = [int(float(l["casos"])) for l in s]
    z = [x == 0 for x in c]
    seq = m = 0
    for b in z:
        seq = seq + 1 if b else 0; m = max(m, seq)
    print(f"\n{arq.stem} pop={s[0]['pop']} linhas={len(linhas)} duplicadas={len(linhas)-len(d)} fora_do_periodo={len([x for x in d if x not in esperadas])}")
    print(f"  presentes={len(s)} faltam={len(falta)} {[str(x) for x in falta]}")
    print(f"  zeradas={sum(z)} ({100*sum(z)/len(z):.1f}%) maior_sequencia={m} soma={sum(c)} mediana={st.median(c)} max={max(c)} semanas>=5: {sum(x>=5 for x in c)}")
    for ano in (2025, 2026):
        cc = [int(float(l["casos"])) for l in s if l["SE"].startswith(str(ano))]
        print(f"  {ano}: semanas={len(cc)} zeradas={sum(x==0 for x in cc)} soma={sum(cc)}")
    print("  vazios:", {k: n for k in ("casos", "casos_est", "tempmed", "umidmed") if (n := sum(l[k] in ("", "nan", "None") for l in s))})
    print("  ultimas 6 (SE casos est versao):", [(l["SE"], l["casos"], l["casos_est"], l["versao_modelo"]) for l in s[-6:]])
