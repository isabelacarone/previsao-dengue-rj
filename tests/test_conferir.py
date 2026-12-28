import zipfile
from collections import Counter
from datetime import date

from previsao import conferir_sinan as cs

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
