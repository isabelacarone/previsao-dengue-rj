"""Compara os casos da base com as notificações do SINAN. Uso: python -m previsao.conferir_sinan

O InfoDengue não diz por qual data nem por qual município conta. O relatório testa as combinações e aponta a mais
próxima. Só contagens semanais saem daqui: os registros individuais ficam em dados/brutos/sinan. Nada é corrigido.
"""
import csv
import hashlib
import json
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import duckdb

from previsao import clima, relatorio_dados
from previsao.calendario import SEMANA, grade, inicio_se1, semana_de

RAIZ = Path(__file__).resolve().parent.parent
MUNICIPIOS = {3304557: "Rio de Janeiro", 3306305: "Volta Redonda", 3303104: "Natividade"}
ANOS = (2024, 2025)
DATAS = {"DT_NOTIFIC": "notificação", "DT_SIN_PRI": "primeiros sintomas"}
LUGARES = {"ID_MUNICIP": "município que notificou", "ID_MN_RESI": "município de residência"}
DESCARTADO = "5"


def contar(arquivo):
    """(contagens, classificações, linhas ilegíveis) dos 3 municípios em um ZIP, lido em fluxo.

    contagens: {(campo de data, campo de município, geocodigo, domingo, descartado): n}
    """
    curtos = {str(g)[:6]: g for g in MUNICIPIOS}
    marcas = [c.encode() for c in curtos]
    contagens, classes, ilegiveis = Counter(), Counter(), 0
    with zipfile.ZipFile(arquivo) as z, z.open(z.namelist()[0]) as f:
        campos = next(csv.reader([f.readline().decode("latin-1")]))
        for bruta in f:
            if not any(m in bruta for m in marcas):  # descarta quase todo o país sem interpretar a linha
                continue
            valores = next(csv.reader([bruta.decode("latin-1")]))
            if len(valores) != len(campos):
                ilegiveis += 1
                continue
            linha = dict(zip(campos, valores))
            if not any(linha[lugar][:6] in curtos for lugar in LUGARES):
                continue
            classe = linha["CLASSI_FIN"].strip().removesuffix(".0")
            classes[classe or "vazio"] += 1
            for campo_data in DATAS:
                try:
                    dia = date.fromisoformat(linha[campo_data][:10])
                except ValueError:
                    continue
                ano, se = semana_de(dia)
                if ano in ANOS:
                    domingo = inicio_se1(ano) + (se - 1) * SEMANA
                    for lugar in LUGARES:
                        if geo := curtos.get(linha[lugar][:6]):
                            contagens[campo_data, lugar, geo, domingo, classe == DESCARTADO] += 1
    return contagens, classes, ilegiveis


def comparar(contagens, referencia, geo, semanas):
    """Diferença total e erro absoluto médio semanal de cada combinação, da mais próxima à mais distante."""
    saida = []
    for campo_data in DATAS:
        for lugar in LUGARES:
            for com_descartados in (True, False):
                sinan = [contagens[campo_data, lugar, geo, d, False]
                         + (contagens[campo_data, lugar, geo, d, True] if com_descartados else 0) for d in semanas]
                difs = [s - referencia[d] for s, d in zip(sinan, semanas)]
                saida.append({"data": campo_data, "lugar": lugar, "descartados": com_descartados, "sinan": sum(sinan),
                              "diferenca": sum(difs), "erro_medio": sum(map(abs, difs)) / len(difs)})
    return sorted(saida, key=lambda r: r["erro_medio"])


def gerar(raiz=RAIZ, processos=3):
    pasta = clima.pasta_completa("sinan", raiz)
    itens = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    for item in itens:
        with open(pasta / item["arquivo"], "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != item["sha256"]:
                raise ValueError(f"{item['arquivo']}: conteúdo diferente do manifesto")
    arquivos = [pasta / i["arquivo"] for i in itens]
    if processos > 1:
        with ProcessPoolExecutor(processos) as ex:
            partes = list(ex.map(contar, arquivos))
    else:
        partes = [contar(a) for a in arquivos]
    contagens = sum((p[0] for p in partes), Counter())
    classes = sum((p[1] for p in partes), Counter())
    ilegiveis = sum(p[2] for p in partes)

    base = (raiz / "dados/derivados/base/base.parquet").as_posix()
    casos = {(g, d): c for g, d, c in duckdb.sql(f"SELECT geocodigo, data_iniSE, casos FROM '{base}'").fetchall()
             if g in MUNICIPIOS}
    historico = relatorio_dados.pasta_mais_recente(raiz)
    series = relatorio_dados.ler_historico(historico)

    blocos, vencedoras = [], []
    for geo, nome in MUNICIPIOS.items():
        for ano in ANOS:
            semanas = grade(inicio_se1(ano), inicio_se1(ano + 1) - SEMANA)
            for coluna, ref in (("casos", {d: casos[geo, d] or 0 for d in semanas}),
                                ("casprov", {d: series[geo][d][1] or 0 for d in semanas})):
                ordem = comparar(contagens, ref, geo, semanas)
                vencedoras.append((nome, ano, coluna, sum(ref.values()), ordem[0]))
                blocos.append(f"### {nome}, {ano}, `{coluna}` (soma {sum(ref.values())})\n\n" + relatorio_dados.tabela(
                    ["Data", "Município", "Descartados", "SINAN", "Diferença", "Erro médio por semana"],
                    [[DATAS[r["data"]], LUGARES[r["lugar"]], "com" if r["descartados"] else "sem", r["sinan"],
                      f"{r['diferenca']:+d}", f"{r['erro_medio']:.2f}"] for r in ordem]))
    resumo = relatorio_dados.tabela(
        ["Município", "Ano", "Coluna", "InfoDengue", "SINAN", "Diferença", "Erro médio por semana", "Combinação mais próxima"],
        [[n, a, f"`{c}`", soma, r["sinan"], f"{r['diferenca']:+d}", f"{r['erro_medio']:.2f}",
          f"{DATAS[r['data']]}, {LUGARES[r['lugar']]}, {'com' if r['descartados'] else 'sem'} descartados"]
         for n, a, c, soma, r in vencedoras])
    aviso = ("Nenhum registro veio com ele: os arquivos públicos não trazem os descartados, então só dá para conferir "
             "`casprov`. A diferença em `casos` é esperada." if not classes[DESCARTADO] else "")
    texto = f"""# Casos da base contra o SINAN

- SINAN: arquivos {", ".join(i["arquivo"] for i in itens)}, modificados na fonte em {itens[0].get("modificado_na_fonte")}
- InfoDengue: coleta de {historico.name[:10]}
- `casos` são os notificados; `casprov`, os prováveis, sem os descartados.
- Diferença é SINAN menos InfoDengue, na soma do ano epidemiológico.
- O arquivo de 2023 não foi baixado, então a primeira semana de 2024 pode sair menor no SINAN.

## Combinação mais próxima

{resumo}

## Classificação final (`CLASSI_FIN`) nos 3 municípios

{relatorio_dados.tabela(["Código", "Registros"], sorted(classes.items()))}

O código {DESCARTADO} é o de descartado. {aviso} Linhas ilegíveis: {ilegiveis}.

## Todas as combinações

{chr(10).join(b + chr(10) for b in blocos)}"""
    saida = raiz / "dados/derivados/conferencia"
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "sinan.md").write_text(texto, encoding="utf-8")
    return saida / "sinan.md"


if __name__ == "__main__":
    print(gerar().relative_to(RAIZ))
