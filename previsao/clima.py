"""Clima semanal por município e conferência do que cada semana significa. Uso: python -m previsao.clima

O endpoint semanal não informa o primeiro dia da semana nem quantos dias entraram em cada uma. Por isso:
- só vale a semana cujo sábado é pelo menos MARGEM anterior ao download (escolha do projeto); as posteriores
  ficam ausentes, porque o clima diário chega com atraso e a semana pode ter sido somada pela metade;
- uma semana incompleta no meio da série não aparece neste endpoint;
- conferir_semana() refaz as semanas de 3 municípios a partir do clima diário e compara.
"""
import hashlib
import json
import sys
import warnings
from datetime import date, timedelta
from pathlib import Path

from previsao.calendario import SEMANA, inicio_se1, semana_de

RAIZ = Path(__file__).resolve().parent.parent
MARGEM = timedelta(days=14)
CAMPOS = {"temp_min": "temp_min_avg", "temp_med": "temp_med_avg", "temp_max": "temp_max_avg",
          "precip_tot": "precip_tot_sum",
          "umid_min": "umid_min_avg", "umid_med": "umid_med_avg", "umid_max": "umid_max_avg"}
TOLERANCIA = {c: 0.1 if c == "precip_tot" else 0.01 for c in CAMPOS}  # mm; °C e %
AGREGADOS = {"média": lambda v: sum(v) / len(v), "soma": sum, "mínimo": min, "máximo": max}
SE_53 = (201453, 202053, 202553)


def ler_manifesto(pasta: Path) -> list | None:
    """Itens do manifesto, ou None, com aviso, se ele estiver ilegível: a pasta é tratada como incompleta."""
    try:
        return json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        warnings.warn(f"{pasta.parent.name}/{pasta.name}: manifesto ilegível; pasta fora", stacklevel=2)
        return None


def pasta_completa(fonte, raiz):
    for manifesto in sorted((raiz / "dados/brutos" / fonte).glob("*/manifesto.json"), reverse=True):
        if ler_manifesto(manifesto.parent) is not None:
            return manifesto.parent
    raise FileNotFoundError(f"nenhuma coleta completa em {fonte}")


def ler_itens(pasta):
    """Linhas de todos os arquivos do manifesto, com o sha256 conferido."""
    for item in json.loads((pasta / "manifesto.json").read_text(encoding="utf-8")):
        corpo = (pasta / item["arquivo"]).read_bytes()
        if hashlib.sha256(corpo).hexdigest() != item["sha256"]:
            raise ValueError(f"{item['arquivo']}: conteúdo diferente do manifesto")
        yield from json.loads(corpo)["items"]


def domingo_de(epiweek):
    """Domingo de uma SE no formato AAAASS. Falha se a semana não existir no calendário."""
    ano, se = divmod(int(epiweek), 100)
    dia = inicio_se1(ano) + (se - 1) * SEMANA
    if se < 1 or semana_de(dia) != (ano, se):
        raise ValueError(f"a semana {epiweek} não existe no calendário")
    return dia


def _dias_de_download(pasta: Path) -> list[date]:
    """O baixado_em de cada item do manifesto, ou o nome da pasta se não houver."""
    itens = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    carimbos = [i["baixado_em"] for i in itens if "baixado_em" in i] or [pasta.name]
    return [date.fromisoformat(c[:10]) for c in carimbos]


def versao(pasta):
    """Dia em que a coleta terminou, para escolher qual vale.

    Uma coleta retomada dias depois guarda o nome do dia em que começou.
    """
    return max(_dias_de_download(pasta))


def carregar(raiz=RAIZ):
    """{(geocodigo, data_iniSE): valores}. Semana sem linha ou recente demais não aparece."""
    return carregar_pasta(pasta_completa("mosqlimate-clima-semanal-92", raiz))


def carregar_pasta(pasta, ate=None):
    """Como carregar, para uma coleta escolhida. Com ate, o corte conta do dia mais antigo entre os dois.

    O corte sai da página baixada primeiro: numa coleta retomada, ela não sabia o que veio depois.
    """
    corte = min(*_dias_de_download(pasta), ate or date.max) - MARGEM
    linhas = {}
    for item in ler_itens(pasta):
        dia = domingo_de(item["epiweek"])
        if (item["geocodigo"], dia) in linhas:
            raise ValueError(f"semana repetida: {item['geocodigo']} {dia}")
        if dia + timedelta(days=6) <= corte:
            linhas[item["geocodigo"], dia] = {c: item[campo] for c, campo in CAMPOS.items()}
    return linhas


def carregar_diario(raiz=RAIZ):
    """{geocodigo: {dia: valores}} da sonda, com a SE da fonte conferida contra o calendário."""
    diario = {}
    for item in ler_itens(pasta_completa("mosqlimate-era5", raiz)):
        dia = date.fromisoformat(item["date"])
        ano, se = semana_de(dia)
        if int(item["epiweek"]) != ano * 100 + se:
            raise ValueError(f"{dia}: a fonte diz SE {item['epiweek']}, o calendário diz {ano * 100 + se}")
        diario.setdefault(item["geocodigo"], {})[dia] = {c: item[c] for c in CAMPOS}
    return diario


def janelas(semanal, diario, deslocamento):
    """[(valores semanais, os 7 dias)] das semanas que o clima diário cobre por inteiro."""
    pares = []
    for geo, dias in diario.items():
        for domingo, valores in semanal.get(geo, {}).items():
            sete = [dias.get(domingo + timedelta(days=deslocamento + i)) for i in range(7)]
            if None not in sete:
                pares.append((valores, sete))
    return pares


def conferir_semana(semanal, diario):
    """Para cada coluna, o agregado e o deslocamento do primeiro dia que melhor reproduzem o semanal."""
    por_geo = {}
    for (geo, domingo), valores in semanal.items():
        por_geo.setdefault(geo, {})[domingo] = valores
    pares = {d: janelas(por_geo, diario, d) for d in range(-3, 4)}
    resultado = []
    for coluna in CAMPOS:
        opcoes = [(max((abs(v[coluna] - agregar([d[coluna] for d in sete])) for v, sete in lista), default=float("inf")),
                   abs(desloc), desloc, nome, len(lista))
                  for desloc, lista in pares.items() for nome, agregar in AGREGADOS.items()]
        erro, _, desloc, nome, n = min(opcoes)
        resultado.append({"coluna": coluna, "agregado": nome, "deslocamento": desloc, "erro_maximo": erro,
                          "tolerancia": TOLERANCIA[coluna], "semanas": n,
                          "ok": desloc == 0 and erro <= TOLERANCIA[coluna]})
    return resultado


def problemas(semanal, diario, resultado):
    faltas = [f"{r['coluna']}: erro {r['erro_maximo']:.4f}, deslocamento {r['deslocamento']}"
              for r in resultado if not r["ok"]]
    for geo in sorted({g for g, _ in semanal}):
        faltas += [f"{geo}: falta a semana {se}" for se in SE_53 if (geo, domingo_de(se)) not in semanal]
    for geo, dias in sorted(diario.items()):
        if any(domingo_de(202553) + timedelta(days=i) not in dias for i in range(7)):
            faltas.append(f"{geo}: o clima diário não cobre a semana 202553, que ficou sem comparação")
    return faltas


def principal(raiz=RAIZ):
    semanal, diario = carregar(raiz), carregar_diario(raiz)
    resultado = conferir_semana(semanal, diario)
    faltas = problemas(semanal, diario, resultado)
    linhas = "\n".join(f"| {r['coluna']} | {r['agregado']} | {r['deslocamento']} | {r['erro_maximo']:.4f} | "
                       f"{r['tolerancia']} | {r['semanas']} |" for r in resultado)
    texto = f"""# Conferência do clima semanal

Comparação com o clima diário de {len(diario)} municípios ({", ".join(map(str, sorted(diario)))}), só em semanas com os 7 dias, incluída a SE 53 de 2025.
Deslocamento 0 quer dizer semana de domingo a sábado. A semana de clima só vale se terminou pelo menos {MARGEM.days} dias antes do download.

| Coluna | Agregado dos dias | Deslocamento | Erro máximo | Tolerância | Semanas |
|---|---|---|---|---|---|
{linhas}

Municípios: {len({g for g, _ in semanal})}. Semanas válidas: de {min(d for _, d in semanal)} a {max(d for _, d in semanal)}.

**{"Passou." if not faltas else "Não passou: " + "; ".join(faltas)}**
"""
    saida = raiz / "dados/derivados/clima"
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "verificacao.md").write_text(texto, encoding="utf-8")
    print(texto)
    return 1 if faltas else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(principal())
