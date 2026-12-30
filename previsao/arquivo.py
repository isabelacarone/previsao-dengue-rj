"""O que se sabia numa data. Uso: python -m previsao.arquivo AAAA-MM-DD [--cenario X] [--municipio GEO]

É o único caminho de leitura da avaliação, no passado e no teste real. Numa data t só aparecem semanas
com sábado anterior a t.

- Sem cópia semanal completa datada até t, o passado é simulado: o total do histórico, reduzido à fração
  que a curva do cenário diz que já se via. É premissa, e não o que se soube de fato.
- Com cópia, a mais recente até t vale sozinha nas semanas da janela dela (do penúltimo ano em diante).
  Antes da janela vale o histórico.

A escolha da versão é por dia, não por hora: uma cópia baixada no próprio dia t conta.
"""
import argparse
import copy
import csv
import hashlib
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

from previsao import atraso, clima, protocolo
from previsao.calendario import INICIO_HISTORICO, SEMANA, grade, semana_de
from previsao.relatorio_dados import ler_historico, ler_serie, ultima_semana_completa

RAIZ = Path(__file__).resolve().parent.parent
FONTE_HISTORICO = "infodengue-historico"
FONTE_COPIAS = "infodengue-semanal"
FONTE_CLIMA = "mosqlimate-clima-semanal-92"
LACUNA_MAXIMA = 2  # semanas que podem faltar no fim de uma série da cópia do dia
SEIS = timedelta(days=6)  # do domingo ao sábado da semana


def sabado_ref(t):
    """Último sábado estritamente anterior a t."""
    return t - timedelta(days=(t.weekday() - 5) % 7 or 7)


def _itens_de_dengue(pasta, doenca="dengue"):
    """{geocodigo: item} do manifesto. A cópia semanal traz chikungunya no mesmo lugar; o prefixo separa."""
    itens = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    return {int(Path(i["arquivo"]).stem.rsplit("_", 1)[1]): i for i in itens if i["arquivo"].startswith(f"{doenca}_")}


class Arquivo:
    """Os dados de uma pasta dados/, vistos num cenário de atraso e numa semente.

    Cada arquivo é lido uma vez, com o sha256 conferido. A lista de coletas é a do primeiro acesso.
    """

    def __init__(self, dados=RAIZ / "dados", copias=None, cenario="central", semente=0, raiz=RAIZ, doenca="dengue"):
        self.doenca = doenca
        self.dados = Path(dados)
        self.copias = Path(copias) if copias else self.dados / "brutos" / FONTE_COPIAS
        self.protocolo = protocolo.carregar(raiz)
        with open(raiz / "municipios_rj.csv", encoding="utf-8", newline="") as f:
            self.municipios = [int(m["geocodigo"]) for m in csv.DictReader(f)]
        self.historico = self.dados / "brutos" / FONTE_HISTORICO / self.protocolo["historico"]
        # a semana em curso no download do histórico está pela metade e não tem total
        self._fim = ultima_semana_completa(date.fromisoformat(self.historico.name[:10]))
        self._lidos = {}
        self._configurar(cenario, semente)

    def _configurar(self, cenario, semente):
        if cenario not in (*self.protocolo["atraso"]["cenarios"], "revisado"):
            raise ValueError(f"cenário desconhecido: {cenario}")
        self.cenario, self.semente, self._sorteios = cenario, semente, {}
        self._copias_lidas = set()
        self._curva = None if cenario == "revisado" else atraso.curva(self.protocolo, cenario)

    def com(self, cenario=None, semente=None):
        """Outro cenário ou semente sobre as mesmas leituras."""
        outro = copy.copy(self)
        outro._configurar(cenario or self.cenario, self.semente if semente is None else semente)
        return outro

    def _ler(self, chave, leitura):
        if chave not in self._lidos:
            self._lidos[chave] = leitura()
        return self._lidos[chave]

    def _historico(self):
        return self._ler("historico", lambda: ler_historico(self.historico))

    def copia(self, t):
        """Pasta da cópia completa mais recente datada até t, ou None. Fica anotada para as fontes."""
        pasta = self._ler(("copia", t), lambda: self._escolher_copia(t))
        if pasta:
            self._copias_lidas.add(pasta)
        return pasta

    def _escolher_copia(self, t):
        pastas = self._ler("copias", lambda: sorted(p.parent for p in self.copias.glob("*/manifesto.json")))
        for pasta in reversed(pastas):
            # o nome é conferido antes: o que é posterior a t nem é aberto
            if date.fromisoformat(pasta.name[:10]) <= t and self._completa(pasta):
                return pasta
        return None

    def copias_completas(self) -> list[Path]:
        """Todas as cópias completas da pasta, da mais antiga para a mais recente."""
        pastas = self._ler("copias", lambda: sorted(p.parent for p in self.copias.glob("*/manifesto.json")))
        return [p for p in pastas if self._completa(p)]

    def primeira_copia(self, desde, ate):
        """Primeira cópia completa datada de desde até ate, ou None. É a verdade do teste real."""
        for pasta in self._ler("copias", lambda: sorted(p.parent for p in self.copias.glob("*/manifesto.json"))):
            if desde <= date.fromisoformat(pasta.name[:10]) <= ate and self._completa(pasta):
                return pasta
        return None

    def valor_na_copia(self, pasta, geo, domingo):
        """Casos da semana nessa cópia, ou None. Serve para pontuar, nunca para prever."""
        linha = self._series_da_copia(pasta).get(geo, {}).get(domingo)
        return linha[0] if linha else None

    def defeitos_da_copia(self, pasta: Path, t: date) -> str | None:
        """Por que a cópia do dia não serve para prever, ou None. Valor mudado não é defeito.

        Serve se nenhum município perdeu semana que estava na cópia completa anterior e nenhum tem a última
        semana presente a mais de LACUNA_MAXIMA semanas do sábado de referência. Semana fora da janela da
        cópia nova (na virada do ano ela anda) não é perda, e a que estava em curso na anterior não conta.
        """
        dia = date.fromisoformat(pasta.name[:10])
        anterior = self._ler(("copia", dia - timedelta(days=1)),
                             lambda: self._escolher_copia(dia - timedelta(days=1)))
        novas, referencia = self._series_da_copia(pasta), sabado_ref(t)
        antigas = self._series_da_copia(anterior) if anterior else {}
        acabadas = sabado_ref(date.fromisoformat(anterior.name[:10])) if anterior else None
        defeitos = []
        for geo in self.municipios:
            serie = novas.get(geo, {})
            perdidas = [d for d in antigas.get(geo, {})
                        if d + SEIS <= acabadas and self._na_janela(pasta, d) and d not in serie]
            if perdidas:
                defeitos.append(f"{geo} perdeu {len(perdidas)} semana(s) desde {anterior.name}")
            ultima = max((d for d in serie if d + SEIS <= referencia), default=None)
            if ultima is None:
                defeitos.append(f"{geo} sem nenhuma semana acabada")
            elif (lacuna := (referencia - ultima - SEIS) // SEMANA) > LACUNA_MAXIMA:
                defeitos.append(f"{geo} sem as últimas {lacuna} semanas")
        if not defeitos:
            return None
        resto = f" e mais {len(defeitos) - 5}" if len(defeitos) > 5 else ""
        return "; ".join(defeitos[:5]) + resto

    def _completa(self, pasta):
        """Só vale a cópia com a dengue dos 92; a sonda de 3 municípios fica de fora."""
        return self._ler(("completa", pasta), lambda: clima.ler_manifesto(pasta) is not None
                         and set(self.municipios) <= set(_itens_de_dengue(pasta, self.doenca)))

    def _series_da_copia(self, pasta):
        def ler():
            series = {}
            for geo, item in _itens_de_dengue(pasta, self.doenca).items():
                caminho = pasta / item["arquivo"]
                if hashlib.sha256(caminho.read_bytes()).hexdigest() != item["sha256"]:
                    raise ValueError(f"{caminho.name}: conteúdo diferente do manifesto")
                series[geo] = ler_serie(caminho)
            return series
        return self._ler(("series", pasta), ler)

    def _na_janela(self, pasta, domingo):
        return pasta is not None and semana_de(domingo)[0] >= int(pasta.name[:4]) - 2

    def inicio(self, geo):
        """Domingo da primeira semana do município no histórico. Antes dela não há o que procurar."""
        return self._ler(("inicio", geo), lambda: min(self._historico().get(geo, {}), default=INICIO_HISTORICO))

    def total(self, geo, domingo):
        """Total do histórico, a verdade do passado. Serve para pontuar, nunca para prever."""
        linha = self._historico().get(geo, {}).get(domingo)
        return linha[0] if linha and domingo <= self._fim else None

    def _simulado(self, geo, domingo, total):
        """Acumulado por idade. As chaves repetem o sorteio, e a história é a mesma em qualquer data."""
        chave = f"{self.semente}|{self.cenario}|"
        if (geo, domingo) not in self._sorteios:
            if domingo not in self._sorteios:
                self._sorteios[domingo] = atraso.fracoes(self._curva, self.protocolo["atraso"]["kappa"],
                                                         random.Random(f"{chave}{domingo}"))
            self._sorteios[geo, domingo] = atraso.vistos(total, self._sorteios[domingo],
                                                         random.Random(f"{chave}{geo}|{domingo}"))
        return self._sorteios[geo, domingo]

    def valor(self, geo, domingo, t):
        """Casos da semana como se viam em t, ou None. É a única regra de visibilidade."""
        referencia, sabado = sabado_ref(t), domingo + timedelta(days=6)
        if sabado > referencia:
            return None
        copia = self.copia(t)
        if self._na_janela(copia, domingo):
            linha = self._series_da_copia(copia).get(geo, {}).get(domingo)
            return linha[0] if linha else None
        total = self.total(geo, domingo)
        if total is None or copia or self.cenario == "revisado":
            return total
        idade = (referencia - sabado) // SEMANA
        if idade == 0 and self.protocolo["atraso"][self.cenario]["ultima_ausente"]:
            return None
        acumulado = self._simulado(geo, domingo, total)
        return acumulado[min(idade, len(acumulado) - 1)]

    def serie(self, geo, t):
        """{domingo: casos} conhecidos em t. Semana ausente não tem chave."""
        domingos = set(self._historico().get(geo, {}))
        if copia := self.copia(t):
            domingos |= set(self._series_da_copia(copia).get(geo, {}))
        return {d: v for d in sorted(domingos) if (v := self.valor(geo, d, t)) is not None}

    def _clima(self, t):
        """Coleta de clima mais recente com versão até t; antes de todas, a mais antiga."""
        versoes = self._ler("climas", lambda: sorted(
            (clima.versao(p.parent), p.parent) for p in (self.dados / "brutos" / FONTE_CLIMA).glob("*/manifesto.json")
            if clima.ler_manifesto(p.parent) is not None))
        ate = [pasta for dia, pasta in versoes if dia <= t]
        if ate:
            return ate[-1]
        return versoes[0][1] if versoes else None

    def clima(self, t):
        """{(geocodigo, domingo): valores} conhecidos em t."""
        pasta = self._clima(t)
        if pasta is None:
            raise FileNotFoundError(f"nenhuma coleta completa em {FONTE_CLIMA}")
        linhas = self._ler(("clima", pasta), lambda: clima.carregar_pasta(pasta))
        corte = t - clima.MARGEM
        return {(geo, d): v for (geo, d), v in linhas.items() if d + timedelta(days=6) <= corte}

    def fontes(self, t):
        """{fonte/pasta: sha256 do manifesto} do que vale em t e das cópias que esta instância já leu.

        Quem consulta datas anteriores a t lê cópias mais antigas, que também entram no registro.
        """
        self.copia(t)
        pastas = [(FONTE_HISTORICO, self.historico), *((FONTE_COPIAS, p) for p in sorted(self._copias_lidas)),
                  (FONTE_CLIMA, self._clima(t))]
        return {f"{fonte}/{p.name}": hashlib.sha256((p / "manifesto.json").read_bytes()).hexdigest()
                for fonte, p in pastas if p}

    def origem(self, domingo, t):
        """De onde sai, em t, o valor dessa semana."""
        copia = self.copia(t)
        if self._na_janela(copia, domingo):
            return f"cópia {copia.name}"
        if copia:
            return "histórico"
        if self.cenario == "revisado":
            return "revisado (otimista)"
        return f"simulado ({self.cenario}, semente {self.semente})"


def ver_em(t, **opcoes):
    """{"casos": {geocodigo: série}, "clima": {(geocodigo, domingo): valores}} como se sabia em t."""
    a = Arquivo(**opcoes)
    return {"casos": {geo: a.serie(geo, t) for geo in a.municipios}, "clima": a.clima(t)}


def principal(argv=None):
    p = argparse.ArgumentParser(prog="python -m previsao.arquivo", description="O que se sabia numa data.")
    p.add_argument("data", type=date.fromisoformat, help="AAAA-MM-DD")
    p.add_argument("--cenario", default="central", help="cenário do protocolo ou revisado")
    p.add_argument("--municipio", type=int, help="geocódigo; sem ele, saem os 92")
    p.add_argument("--copias", help="pasta com as cópias semanais")
    p.add_argument("--dados", default=RAIZ / "dados", help="pasta dados")
    args = p.parse_args(argv)
    t = args.data
    a = Arquivo(args.dados, args.copias, args.cenario)
    linhas_de_clima = a.clima(t)
    semanas = grade(sabado_ref(t) - timedelta(days=55), sabado_ref(t))
    print(f"O que se sabia em {t}")
    for geo in [args.municipio] if args.municipio else a.municipios:
        print(f"\n{geo}: casos")
        for d in semanas:
            v = a.valor(geo, d, t)
            print(f"  {d}  {'ausente' if v is None else v}  [{a.origem(d, t)}]")
        print(f"{geo}: clima")
        for d in sorted(d for g, d in linhas_de_clima if g == geo)[-8:]:
            print(f"  {d}  " + "  ".join(f"{c}={v}" for c, v in linhas_de_clima[geo, d].items()))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(principal())
