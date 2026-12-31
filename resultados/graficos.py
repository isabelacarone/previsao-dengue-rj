"""Os dois gráficos (D-05), em SVG escrito à mão: um gráfico novo não justifica um pacote novo.

O que o exemplo mostra foi fixado no plano 04-02, antes de o resultado ser visto, e não há opção para trocar.
"""
import csv
import gzip
from math import ceil, floor, log10
from pathlib import Path
from xml.sax.saxutils import escape

from previsao import metricas, protocolo, unidades
from previsao.arquivo import Arquivo
from previsao.calendario import semanas_da_temporada
from previsao.referencias import NOMES, SEIS
from previsao.relatorio_modelos import ROTULOS_MODELO
from resultados import tabelas

EXEMPLO_TEMPORADA = "2023-24"
EXEMPLO_H = 4  # a previsão mais distante: o exemplo não deve parecer melhor do que o conjunto
EXEMPLO_CENARIO = "central"
EXEMPLO_SEMENTE = 0

MODELO = "modelo"
# série: (rótulo, cor, tracejado, marcador, espessura). Traço e marcador bastam para distinguir sem a cor
SERIES = {MODELO: ("modelo escolhido", "#000000", "", "circulo", 2.5),
          NOMES[0]: (tabelas.ROTULOS_REFERENCIA[NOMES[0]], "#0072b2", "8 4", "quadrado", 1.5),
          NOMES[1]: (tabelas.ROTULOS_REFERENCIA[NOMES[1]], "#d55e00", "2 3", "triangulo", 1.5),
          NOMES[2]: (tabelas.ROTULOS_REFERENCIA[NOMES[2]], "#009e73", "10 3 2 3", "losango", 1.5)}
MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


def _texto(x, y, conteudo, tamanho=12, ancora="start", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{tamanho}" text-anchor="{ancora}"{extra}>'
            f"{escape(str(conteudo))}</text>")


def _reta(x1, y1, x2, y2, cor="#000000", espessura=1, tracejado=""):
    traco = f' stroke-dasharray="{tracejado}"' if tracejado else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{cor}" '
            f'stroke-width="{espessura}"{traco}/>')


def _marcador(forma, x, y, cor, serie, r=4):
    comum = f'class="ponto" data-serie="{escape(serie)}" fill="{cor}"'
    if forma == "circulo":
        return f'<circle {comum} cx="{x:.1f}" cy="{y:.1f}" r="{r}"/>'
    if forma == "quadrado":
        return f'<rect {comum} x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r}" height="{2 * r}"/>'
    vertices = {"triangulo": ((0, -r - 1), (r + 1, r), (-r - 1, r)),
                "losango": ((0, -r - 1), (r + 1, 0), (0, r + 1), (-r - 1, 0))}[forma]
    pontos = " ".join(f"{x + dx:.1f},{y + dy:.1f}" for dx, dy in vertices)
    return f'<polygon {comum} points="{pontos}"/>'


def _trechos(pontos):
    """Os pedaços seguidos sem None: quem falta abre um buraco, e os vizinhos não são ligados."""
    saida, atual = [], []
    for p in [*pontos, None]:
        if p is not None:
            atual.append(p)
        elif atual:
            saida.append(atual)
            atual = []
    return saida


def _linha(pontos, cor, espessura, tracejado, serie):
    d = " ".join("M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in trecho) for trecho in _trechos(pontos))
    traco = f' stroke-dasharray="{tracejado}"' if tracejado else ""
    return (f'<path class="linha" data-serie="{escape(serie)}" fill="none" stroke="{cor}" '
            f'stroke-width="{espessura}"{traco} d="{d}"/>')


def _marcas(maximo):
    """De zero até um valor redondo que não corta o maior, em cerca de 5 passos."""
    if maximo <= 0:
        return [0, 1]
    bruto = maximo / 5
    base = 10 ** floor(log10(bruto))
    passo = next(f * base for f in (1, 2, 2.5, 5, 10) if f * base >= bruto)
    return [i * passo for i in range(ceil(maximo / passo - 1e-9) + 1)]


def _escrever_marcas(marcas):
    """Os valores do eixo, com vírgula decimal e ponto de milhar."""
    passo = marcas[1] - marcas[0]
    casas = next(c for c in range(10) if abs(passo - round(passo, c)) < passo * 1e-6)
    return [f"{v:,.{casas}f}".translate(str.maketrans(",.", ".,")) for v in marcas]


def _documento(largura, altura, titulo, descricao, corpo):
    abertura = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largura} {altura}" width="{largura}" '
                f'height="{altura}" font-family="sans-serif" role="img">')
    fundo = f'<rect width="{largura}" height="{altura}" fill="#ffffff"/>'
    return "\n".join([abertura, f"<title>{escape(titulo)}</title>", f"<desc>{escape(descricao)}</desc>", fundo,
                      *corpo, "</svg>"]) + "\n"


def erro_por_horizonte(secao, temporadas, horizontes) -> str:
    """Um painel por temporada: o modelo escolhido e as três referências, com a mesma escala.

    secao é o que tabelas._secao2 devolve: a seção 2 de modelos.csv no cenário central.
    """
    paineis = []
    for temporada in temporadas:
        modelo = next(m for m in unidades.MODELOS if (temporada, horizontes[0], "com", m) in secao)
        series = {quem: [tabelas._valor(secao[temporada, h, "com", modelo if quem == MODELO else quem]["wis_log"])
                         for h in horizontes] for quem in SERIES}
        paineis.append((temporada, modelo, series))
    marcas = _marcas(max((v for *_, s in paineis for serie in s.values() for v in serie if v is not None), default=0))

    topo, base, esquerda, largura_painel, vao = 92, 340, 66, 270, 28

    def y(v):
        return base - (base - topo) * v / marcas[-1]

    corpo = [_texto(16, 28, "Erro por horizonte (WIS em log, quanto menor, melhor)", 17),
             _texto(16, 48, "Cenário central, municípios com a capital, média das sementes do sorteio do atraso."),
             _texto(16, (topo + base) / 2, "WIS em log médio", ancora="middle",
                    extra=f' transform="rotate(-90 16 {(topo + base) / 2:.1f})"')]
    for i, (temporada, modelo, series) in enumerate(paineis):
        x0 = esquerda + i * (largura_painel + vao)
        passo = largura_painel / len(horizontes)
        xs = [x0 + passo * (j + 0.5) for j in range(len(horizontes))]
        corpo.append(_texto(x0 + largura_painel / 2, 76, f"{temporada}, modelo: {ROTULOS_MODELO[modelo]}", 13,
                            "middle"))
        for v, rotulo in zip(marcas, _escrever_marcas(marcas)):
            corpo.append(_reta(x0, y(v), x0 + largura_painel, y(v), "#dddddd"))
            if i == 0:
                corpo.append(_texto(x0 - 6, y(v) + 4, rotulo, 11, "end"))
        corpo += [_reta(x0, base, x0 + largura_painel, base), _reta(x0, topo, x0, base)]
        corpo += [_texto(x, base + 16, h, 11, "middle") for x, h in zip(xs, horizontes)]
        corpo.append(_texto(x0 + largura_painel / 2, base + 34, "horizonte (semanas)", 11, "middle"))
        # o modelo por último, por cima das referências
        for quem in reversed(SERIES):
            _, cor, tracejado, forma, espessura = SERIES[quem]
            pontos = [None if v is None else (x, y(v)) for x, v in zip(xs, series[quem])]
            corpo.append(_linha(pontos, cor, espessura, tracejado, quem))
            corpo += [_marcador(forma, *p, cor, quem) for p in pontos if p]
    for i, (rotulo, cor, tracejado, forma, espessura) in enumerate(SERIES.values()):
        x = esquerda + i * 210
        corpo += [_reta(x, 402, x + 36, 402, cor, espessura, tracejado),
                  _marcador(forma, x + 18, 402, cor, "legenda"), _texto(x + 44, 406, rotulo)]
    return _documento(960, 424, "Erro do modelo e das referências por horizonte",
                      "WIS em log médio por horizonte, de 1 a 4 semanas, em três temporadas, do modelo escolhido e "
                      "das referências última semana, ano anterior e média histórica. Quanto menor, melhor. Cenário "
                      "central, com a capital.", corpo)


def desenhar_exemplo(semanas, observado, previsto, modelo) -> str:
    """semanas são os sábados; observado e previsto, {sábado: casos} e {sábado: 9 quantis}. Falta vira buraco."""
    marcas = _marcas(max([*(v for s in semanas if (v := observado.get(s)) is not None),
                          *(previsto[s][metricas.LIMITES[0.90][1]] for s in semanas if s in previsto)], default=0))
    esquerda, direita, topo, base = 70, 940, 108, 370
    passo = (direita - esquerda) / len(semanas)
    xs = [esquerda + passo * (i + 0.5) for i in range(len(semanas))]

    def y(v):
        return base - (base - topo) * v / marcas[-1]

    corpo = [_texto(16, 28, f"Exemplo: capital, temporada {EXEMPLO_TEMPORADA}, {ROTULOS_MODELO[modelo]}", 17),
             _texto(16, 48, f"Horizonte de {EXEMPLO_H} semanas, cenário {EXEMPLO_CENARIO}, semente {EXEMPLO_SEMENTE} "
                            "do sorteio do atraso, intervalos calibrados."),
             _texto(16, 66, "O exemplo foi fixado antes de o resultado ser visto. Um caso só não prova nada.")]
    for v, rotulo in zip(marcas, _escrever_marcas(marcas)):
        corpo += [_reta(esquerda, y(v), direita, y(v), "#dddddd"), _texto(esquerda - 6, y(v) + 4, rotulo, 11, "end")]
    corpo.append(_texto(16, 92, "casos na semana", 11))

    for nivel, cor in ((0.90, "#cfe0f3"), (0.50, "#8fb8e0")):
        baixo, alto = metricas.LIMITES[nivel]
        pontos = [(x, y(previsto[s][baixo]), y(previsto[s][alto])) if s in previsto else None
                  for x, s in zip(xs, semanas)]
        for trecho in _trechos(pontos):
            if len(trecho) == 1:  # semana isolada: sem largura, a faixa não apareceria
                (x, a, b), = trecho
                trecho = [(x - passo / 3, a, b), (x + passo / 3, a, b)]
            contorno = [*((x, b) for x, _, b in trecho), *((x, a) for x, a, _ in reversed(trecho))]
            corpo.append(f'<polygon class="faixa" data-serie="{round(100 * nivel)}" fill="{cor}" points="'
                         + " ".join(f"{x:.1f},{v:.1f}" for x, v in contorno) + '"/>')

    meio = metricas.LIMITES[0.50]
    mediana = protocolo.NIVEIS.index(0.50)
    assert meio[0] < mediana < meio[1]
    for serie, valores, cor, tracejado, forma in (
            ("mediana", [previsto[s][mediana] if s in previsto else None for s in semanas], "#08519c", "6 3",
             "circulo"),
            ("observado", [observado.get(s) for s in semanas], "#000000", "", "quadrado")):
        pontos = [None if v is None else (x, y(v)) for x, v in zip(xs, valores)]
        corpo.append(_linha(pontos, cor, 1.8, tracejado, serie))
        corpo += [_marcador(forma, *p, cor, serie, 2.5) for p in pontos if p]

    corpo += [_reta(esquerda, base, direita, base), _reta(esquerda, topo, esquerda, base)]
    anterior = None
    for x, sabado in zip(xs, semanas):
        if sabado.month != anterior and sabado.month % 2:
            corpo += [_reta(x, base, x, base + 4),
                      _texto(x, base + 17, f"{MESES[sabado.month - 1]}/{sabado.year}", 11, "middle")]
        anterior = sabado.month
    corpo.append(_texto((esquerda + direita) / 2, base + 36, "semana prevista (sábado em que termina)", 11,
                        "middle"))

    linha_legenda = base + 62
    for x, cor, rotulo in ((70, "#cfe0f3", "intervalo de 90%"), (250, "#8fb8e0", "intervalo de 50%")):
        corpo += [f'<rect x="{x}" y="{linha_legenda - 8}" width="36" height="14" fill="{cor}"/>',
                  _texto(x + 44, linha_legenda + 4, rotulo)]
    for x, cor, tracejado, forma, rotulo in ((430, "#08519c", "6 3", "circulo", "mediana prevista"),
                                             (620, "#000000", "", "quadrado", "casos observados")):
        corpo += [_reta(x, linha_legenda, x + 36, linha_legenda, cor, 1.8, tracejado),
                  _marcador(forma, x + 18, linha_legenda, cor, "legenda", 3), _texto(x + 44, linha_legenda + 4, rotulo)]
    return _documento(960, 448, f"Exemplo de previsão com intervalo: capital, {EXEMPLO_TEMPORADA}",
                      f"Casos observados por semana na capital na temporada {EXEMPLO_TEMPORADA}, com a mediana e os "
                      f"intervalos de 50% e de 90% previstos com horizonte de {EXEMPLO_H} semanas. Exemplo fixado "
                      "antes de o resultado ser visto.", corpo)


def exemplo_capital(dados, raiz=tabelas.RAIZ) -> str:
    """O SVG do exemplo, lido de quantis-modelos.csv.gz e do total do histórico."""
    a = Arquivo(dados, raiz=raiz)
    capital = a.protocolo["metricas"]["capital"]
    escolhido = tabelas.configs_escolhidas(dados, [EXEMPLO_TEMPORADA], EXEMPLO_CENARIO)[EXEMPLO_TEMPORADA]
    querido = {"temporada": EXEMPLO_TEMPORADA, "h": str(EXEMPLO_H), "cenario": EXEMPLO_CENARIO,
               "semente": str(EXEMPLO_SEMENTE), "geocodigo": str(capital), "modelo": escolhido[0],
               "config": escolhido[1]}
    previsto = {}
    # milhões de linhas: uma a uma, e só as do exemplo ficam
    with gzip.open(Path(dados) / "derivados/modelos/quantis-modelos.csv.gz", "rt", encoding="utf-8", newline="") as f:
        for l in csv.DictReader(f):
            if any(l[c] != v for c, v in querido.items()):
                continue
            if l["sabado_alvo"] in previsto:
                raise ValueError(f"quantis-modelos: semana repetida no exemplo: {l['sabado_alvo']}")
            previsto[l["sabado_alvo"]] = [float(l[f"cal_{q}"]) for q in unidades.QUANTIS]
    if not previsto:
        raise ValueError("quantis-modelos: nenhuma previsão do exemplo")
    semanas = [d + SEIS for d in semanas_da_temporada(EXEMPLO_TEMPORADA)]
    return desenhar_exemplo(semanas, {s: a.total(capital, s - SEIS) for s in semanas},
                            {s: previsto[str(s)] for s in semanas if str(s) in previsto}, escolhido[0])
