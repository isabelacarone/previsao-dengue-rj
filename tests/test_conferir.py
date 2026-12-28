import zipfile
from collections import Counter
from datetime import date, timedelta

from previsao import conferir_inmet as ci
from previsao import conferir_sinan as cs
from previsao.calendario import grade

RIO, VR = 3304557, 3306305
CABECALHO = "TP_NOT,DT_NOTIFIC,ID_MUNICIP,DT_SIN_PRI,ID_MN_RESI,CLASSI_FIN\n"


def test_contar(tmp_path):
    arquivo = tmp_path / "DENGBR24.csv.zip"
    linhas = ["2,2024-01-10,330455,2024-01-05,330630,10",   # notificado no Rio, mora em Volta Redonda
              "2,2024-01-10,330455,2024-01-08,330455,5",    # descartado
              "2,2024-01-10,330455,,330455,",               # sem data de sintomas nem classificação
              "2,2024-01-10,355030,2024-01-08,355030,10",   # São Paulo
              "2,2024-01-10,330455,2024-01-08,330455"]      # coluna faltando
    with zipfile.ZipFile(arquivo, "w") as z:
        z.writestr("DENGBR24.csv", CABECALHO + "\n".join(linhas) + "\n")
    contagens, classes, ilegiveis = cs.contar(arquivo)
    se2, se1 = date(2024, 1, 7), date(2023, 12, 31)
    assert contagens == {
        ("DT_NOTIFIC", "ID_MUNICIP", RIO, se2, False): 2, ("DT_NOTIFIC", "ID_MUNICIP", RIO, se2, True): 1,
        ("DT_NOTIFIC", "ID_MN_RESI", VR, se2, False): 1,
        ("DT_NOTIFIC", "ID_MN_RESI", RIO, se2, False): 1, ("DT_NOTIFIC", "ID_MN_RESI", RIO, se2, True): 1,
        ("DT_SIN_PRI", "ID_MUNICIP", RIO, se1, False): 1, ("DT_SIN_PRI", "ID_MN_RESI", VR, se1, False): 1,
        ("DT_SIN_PRI", "ID_MUNICIP", RIO, se2, True): 1, ("DT_SIN_PRI", "ID_MN_RESI", RIO, se2, True): 1}
    assert classes == {"10": 1, "5": 1, "vazio": 1} and ilegiveis == 1


def test_mais_proxima_e_a_de_menor_erro_semanal():
    a, b = date(2024, 1, 7), date(2024, 1, 14)
    contagens = Counter({("DT_NOTIFIC", "ID_MUNICIP", RIO, a, False): 10, ("DT_NOTIFIC", "ID_MUNICIP", RIO, b, False): 0,
                         ("DT_SIN_PRI", "ID_MN_RESI", RIO, a, False): 4, ("DT_SIN_PRI", "ID_MN_RESI", RIO, b, False): 5,
                         ("DT_SIN_PRI", "ID_MN_RESI", RIO, b, True): 1})
    ordem = cs.comparar(contagens, {a: 4, b: 6}, RIO, [a, b])
    # a primeira soma 10, igual à referência, mas erra as semanas; vence quem acerta semana a semana
    assert (ordem[0]["data"], ordem[0]["lugar"], ordem[0]["descartados"]) == ("DT_SIN_PRI", "ID_MN_RESI", True)
    assert ordem[0]["erro_medio"] == 0 and len(ordem) == 8


# --- INMET ---

TITULOS = ("Data;Hora UTC;PRECIPITAÇÃO TOTAL, HORÁRIO (mm);TEMPERATURA DO AR - BULBO SECO, HORARIA (°C);"
           "TEMPERATURA MÁXIMA NA HORA ANT. (AUT) (°C);TEMPERATURA MÍNIMA NA HORA ANT. (AUT) (°C);"
           "UMIDADE RELATIVA DO AR, HORARIA (%);")


def csv_inmet(codigo, lat, lon, dias, horas=24, nome="TESTE"):
    linhas = ["REGIAO:;SE", "UF:;RJ", f"ESTACAO:;{nome}", f"CODIGO (WMO):;{codigo}", f"LATITUDE:;{lat}",
              f"LONGITUDE:;{lon}", "ALTITUDE:;1", "DATA DE FUNDACAO:;01/01/00", TITULOS]
    for d in dias:
        linhas += [f"{d:%Y/%m/%d};{h:02d}00 UTC;,5;20,0;{25 if h == 15 else 21};{15 if h == 5 else 19};80;"
                   if h < horas else f"{d:%Y/%m/%d};{h:02d}00 UTC;-9999;;Null;9999;;" for h in range(24)]
    return ("\n".join(linhas) + "\n").encode("latin-1")


def zip_inmet(caminho, estacoes):
    with zipfile.ZipFile(caminho, "w") as z:
        for i, corpo in enumerate(estacoes):
            z.writestr(f"INMET_SE_RJ_{i}.CSV", corpo)
    return zipfile.ZipFile(caminho)


def test_numero():
    assert ci.numero("-22,5") == -22.5 and ci.numero(",5") == 0.5
    assert [ci.numero(t) for t in ("", " ", "Null", "9999", "-9999", "-9999,0")] == [None] * 6


def test_dia_e_semana(tmp_path):
    domingo = date(2024, 1, 7)
    semana = [domingo + timedelta(days=i) for i in range(7)]
    z = zip_inmet(tmp_path / "a.zip", [csv_inmet("A1", "-22,9", "-43,4", semana)])
    dias = ci.ler_dias([(z, z.namelist()[0])])
    assert (dias["precip_tot"][domingo], dias["temp_max"][domingo], dias["temp_min"][domingo]) == (12, 25, 15)
    v = ci.por_semana(dias, [domingo])
    assert v["precip_tot"] == {domingo: 84} and v["temp_med"] == {domingo: 20}
    # 6 dias: a chuva deixa de valer e a temperatura continua; com 4, nenhuma vale
    for coluna in dias.values():
        coluna.pop(semana[0])
    v = ci.por_semana(dias, [domingo])
    assert v["precip_tot"] == {} and v["temp_med"] == {domingo: 20}
    for coluna in dias.values():
        coluna.pop(semana[1]), coluna.pop(semana[2])
    assert ci.por_semana(dias, [domingo])["temp_med"] == {}
    curto = zip_inmet(tmp_path / "b.zip", [csv_inmet("A1", "-22,9", "-43,4", semana, horas=19)])
    assert ci.ler_dias([(curto, curto.namelist()[0])])["temp_med"] == {}


def test_estacao_mais_proxima_com_dados(tmp_path):
    semanas = grade(date(2024, 1, 7), date(2024, 3, 10))
    todos = [d + timedelta(days=i) for d in semanas for i in range(7)]
    z = zip_inmet(tmp_path / "a.zip", [
        csv_inmet("LONGE", "-21,6", "-41,9", todos), csv_inmet("PERTO", "-21,1", "-41,9", todos),
        csv_inmet("VAZIA", "-21,04", "-41,93", todos[:30])])
    e, distancia, _, rejeitadas = ci.escolher(3303104, ci.listar([z]), semanas)
    assert e["codigo"] == "PERTO" and 5 < distancia < 10 and len(rejeitadas) == 1


def test_no_rio_prefere_estacao_do_municipio(tmp_path):
    semanas = [date(2024, 1, 7)]
    dias = [semanas[0] + timedelta(days=i) for i in range(7)]
    z = zip_inmet(tmp_path / "a.zip", [csv_inmet("VIZINHA", "-22,92", "-43,45", dias, nome="NITEROI"),
                                       csv_inmet("DENTRO", "-22,99", "-43,19", dias, nome="RIO DE JANEIRO - X")])
    assert ci.escolher(RIO, ci.listar([z]), semanas)[0]["codigo"] == "DENTRO"


def test_metricas():
    a, b, c = (date(2024, 1, d) for d in (7, 14, 21))
    n, vies, erro, corr = ci.metricas({a: 1, b: 4, c: None}, {a: 2, b: 3, c: 9})
    assert (n, vies, erro) == (2, 0, 1) and abs(corr - 1) < 1e-9
