# Fase 2: Referências e avaliação no tempo - Mapa de padrões

**Mapeado em:** 2026-12-29
**Arquivos:** 10 de código e configuração (7 novos, 3 alterados) e 9 de teste (7 novos, 2 alterados). Linhas citadas valem para o `HEAD` desta data.

## Classificação

| Arquivo | Novo/alterado | Papel | Fluxo | Análogo | Semelhança |
|---|---|---|---|---|---|
| `protocolo.toml` | novo | config | leitura | `previsao/regra.py` | parcial (regra fixada antes) |
| `previsao/atraso.py` | novo | utility | transformação | `previsao/calendario.py`, `regra.py` | parcial |
| `previsao/arquivo.py` (`ver_em`) | novo | service | I/O de arquivo | `relatorio_dados.py`, `clima.py`, `populacao.py` | boa |
| `previsao/referencias.py` | novo | service | transformação | `previsao/regra.py` | parcial |
| `previsao/metricas.py` | novo | utility | transformação | `previsao/regra.py` | parcial |
| `previsao/avaliar.py` | novo | service | lote | `relatorio_dados.gerar`/`escrever` | boa |
| `previsao/prever.py` | novo | service | lote, I/O | `baixar_clima.coletar`, `base.__main__` | boa |
| `previsao/clima.py` | alterado | service | I/O | o próprio | exata |
| `baixar_clima.py` | alterado | script de coleta | lote | o próprio | exata |
| `baixar.py` | alterado | script de coleta | requisição | o próprio | exata |
| `tests/test_atraso.py`, `test_referencias.py`, `test_metricas.py` | novo | teste | — | `tests/test_relatorio.py`, `test_clima.py` | boa |
| `tests/test_arquivo.py`, `test_vazamento.py` | novo | teste | — | `tests/test_historico.py`, `test_clima.py` | boa |
| `tests/test_avaliar.py`, `test_prever.py` | novo | teste | — | `tests/test_historico.py`, `test_clima_semanal.py` | boa |

Os nomes dos testes são sugestão. Alterar também `test_clima_semanal.py` e `test_historico.py`.

## Imports sem duckdb

Conferido por execução: importar os módulos abaixo não carrega `duckdb`. Todos usam só a biblioteca padrão. `previsao/__init__.py` está vazio.

| Módulo | Importar |
|---|---|
| `previsao.calendario` | `SEMANA`, `INICIO_HISTORICO`, `inicio_se1`, `semana_de`, `grade`, `temporada`, `semanas_da_temporada` |
| `previsao.regra` | `TEMPORADAS_TESTE`, `TEMPORADAS_TREINO` |
| `previsao.relatorio_dados` | `pasta_mais_recente`, `ler_serie`, `ler_historico` (só no histórico), `ultima_semana_completa` |
| `previsao.clima` | `pasta_completa`, `ler_itens`, `domingo_de`, `CAMPOS`, `MARGEM`, `carregar` |
| `previsao.populacao` | `carregar`, `vigente` |
| `baixar` | `RAIZ`, `buscar`, `salvar` |
| `baixar_clima` | `conferir`, `travar` (usa `fcntl`, só Linux), `epiweek` |

**Não importar:** `previsao.base` (`base.py` linha 13 faz `import duckdb`).

`pyproject.toml` pede `requires-python = ">=3.14"`. Rodar `python3 -m previsao.prever` sem `uv` ignora essa exigência, mas `uv run` não. Conferir a versão no mini PC.

## Padrões por arquivo

### `protocolo.toml` (config)

Não há TOML de regras no projeto. O análogo é a ideia de `previsao/regra.py` (linhas 1-12): regra escrita antes do resultado, com docstring que diz quando foi fixada.

```python
"""Regra de seguir ou parar.

O corte é escolha do projeto, sem referência externa. Foi fixado antes de baixar o histórico
e não muda depois do relatório.
"""
TEMPORADAS_TESTE = ("2023-24", "2024-25", "2025-26")
TEMPORADAS_TREINO = ("2020-21", "2021-22", "2022-23")  # confirmado pela usuária em 2026-12-28
```

Ler com `tomllib`. As temporadas vêm de `regra.py`; não duplicar no TOML sem um teste de igualdade.

### `previsao/atraso.py` e `previsao/metricas.py` (funções puras)

**Análogo:** `previsao/calendario.py`, linhas 1-11 e 27-33.

```python
"""Semanas epidemiológicas (domingo a sábado) e temporadas da SE 41 à SE 40."""
from datetime import date, timedelta

SEMANA = timedelta(days=7)
INICIO_HISTORICO = date(2010, 1, 3)
```

```python
def grade(inicio, fim):
    """Domingos de início de semana, de inicio a fim, inclusive."""
```

Copiar: docstring curta no módulo e na função, constantes em maiúsculas, sem classe, sem anotação de tipo, linhas até 120 colunas. Semana é identificada pelo **domingo** (`date`); o sábado é `domingo + timedelta(days=6)`. O sorteio e o WIS não têm análogo; usar o código da pesquisa.

### `previsao/arquivo.py` (`ver_em`)

**Imports e raiz** (`previsao/clima.py`, linhas 8-16):

```python
import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from previsao.calendario import SEMANA, inicio_se1, semana_de

RAIZ = Path(__file__).resolve().parent.parent
```

Toda função de leitura recebe `raiz=RAIZ`. É assim que os testes trocam a pasta. A raiz das cópias semanais deve ser outro parâmetro, porque precisa ser configurável.

**Pasta completa** (`clima.py`, linhas 26-30). `ver_em` precisa da mais recente **até `t`**, então filtrar esta lista:

```python
def pasta_completa(fonte, raiz):
    completas = sorted((raiz / "dados/brutos" / fonte).glob("*/manifesto.json"))
    if not completas:
        raise FileNotFoundError(f"nenhuma coleta completa em {fonte}")
    return completas[-1].parent
```

**Manifesto com sha256** (`relatorio_dados.py`, linhas 49-57):

```python
    series = {}
    for item in json.loads((pasta / "manifesto.json").read_text(encoding="utf-8")):
        arquivo = pasta / item["arquivo"]
        if hashlib.sha256(arquivo.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"{arquivo.name}: conteúdo diferente do manifesto")
        series[int(arquivo.stem.rsplit("_", 1)[1])] = ler_serie(arquivo)
    return series
```

**Atenção:** não usar `ler_historico` na cópia semanal. Ela traz `dengue_*` e `chikungunya_*` (`baixar.py` linha 65), e a chave é só o geocódigo. Escrever o laço com `item["arquivo"].startswith("dengue_")` e reaproveitar `ler_serie`.

**Série** (`relatorio_dados.py`, linhas 32-46): `ler_serie` devolve `{domingo: (casos, casprov)}` e falha com SE fora do calendário ou repetida. `ver_em` usa só `[0]` (D-01). Semana ausente não tem chave; nunca preencher com zero.

**Data do download:** `date.fromisoformat(pasta.name[:10])` (`relatorio_dados.py` linha 138) e `ultima_semana_completa(dia)` (linhas 60-63), que devolve o **domingo** da semana de `ref`.

**Erros:** `ValueError` para conteúdo errado, `FileNotFoundError` para coleta ausente, mensagem em português com o nome do arquivo.

### `previsao/clima.py` (alterado)

Trecho atual, linhas 56-67:

```python
def carregar(raiz=RAIZ):
    """{(geocodigo, data_iniSE): valores}. Semana sem linha ou recente demais não aparece."""
    pasta = pasta_completa("mosqlimate-clima-semanal-92", raiz)
    baixado = date.fromisoformat(pasta.name[:10])
    linhas = {}
    for item in ler_itens(pasta):
        dia = domingo_de(item["epiweek"])
        if (item["geocodigo"], dia) in linhas:
            raise ValueError(f"semana repetida: {item['geocodigo']} {dia}")
        if dia + timedelta(days=6) <= baixado - MARGEM:
            linhas[item["geocodigo"], dia] = {c: item[campo] for c, campo in CAMPOS.items()}
    return linhas
```

Extrair `carregar_pasta(pasta)` e manter `carregar(raiz)` com a mesma assinatura (`base.py` linha 67 e os testes usam).

**Cuidado:** a pesquisa propõe datar a cópia pelo maior `baixado_em` do manifesto. Os manifestos sintéticos de `test_clima.py` (linha 18) e `test_base.py` não têm esse campo. Usar `item.get("baixado_em")` com o nome da pasta como reserva, ou ajustar as fixtures. O formato real do campo está em `baixar.py` linha 53 (ISO em UTC).

### `previsao/avaliar.py` (lote)

**Análogo:** `previsao/relatorio_dados.py`.

**Orquestração** (linhas 132-142): lê, calcula, grava em `dados/derivados/<assunto>/`.

```python
def gerar(raiz=RAIZ, commit_regra="desconhecido"):
    pasta = pasta_mais_recente(raiz)
    with open(raiz / "municipios_rj.csv", encoding="utf-8", newline="") as f:
        municipios = list(csv.DictReader(f))
    series = ler_historico(pasta)
    fim = ultima_semana_completa(date.fromisoformat(pasta.name[:10]))
    ...
    saida = raiz / "dados/derivados/relatorio_historico" / pasta.name
```

**Saída CSV e Markdown** (linhas 125-129; `tabela()` nas linhas 92-93):

```python
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "relatorio.md").write_text(texto, encoding="utf-8")
    with open(saida / "municipios.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(linhas)
```

Para gzip, trocar por `gzip.open(arquivo, "wt", encoding="utf-8", newline="")`.

**Commit no `__main__`** (linhas 145-149):

```python
if __name__ == "__main__":
    commit = subprocess.run(["git", "log", "-1", "--format=%h", "--", "previsao/regra.py"], cwd=RAIZ,
                            capture_output=True, text=True, check=True).stdout.strip()
    print(gerar(commit_regra=commit).relative_to(RAIZ))
```

A função recebe o commit como argumento e o `git` fica só no `__main__`, então o teste não depende do repositório. Manter. Não copiar `base.py` linhas 88-89 (`rev-parse HEAD` sem olhar o estado); antes, exigir `git status --porcelain --untracked-files=all -- previsao protocolo.toml baixar.py` vazio.

**Faixa de população:** `populacao.vigente(linhas, geo, date(2023, 10, 8))` (`populacao.py` linhas 50-53).

### `previsao/prever.py` (lote no mini PC)

**Códigos de saída e constantes** (`baixar_clima.py`, linha 16 e linhas 181-187):

```python
TEMPO_ESGOTADO, NA_JANELA, OCUPADO = 3, 4, 5
...
        p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        p.add_argument("--max-minutos", type=float)
        sys.exit(coletar(p.parse_args().max_minutos))
```

**Relógio injetável** (linhas 131-132), para testar sem aceitar data pela linha de comando:

```python
def coletar(max_minutos=None, agora=None, relogio=time.monotonic):
    agora = agora or datetime.now()
```

**Gravação que não sobrescreve** (`baixar.py`, linhas 49-53):

```python
def salvar(pasta, nome, url, corpo):
    with open(pasta / nome, "xb") as f:  # "x" falha se o arquivo já existir
        f.write(corpo)
    return {"arquivo": nome, "url": url, "bytes": len(corpo), "sha256": hashlib.sha256(corpo).hexdigest(),
            "baixado_em": datetime.now(timezone.utc).isoformat(timespec="seconds")}
```

**Atômico** (`baixar_clima.py`, linhas 126-128) usa temporário e `os.replace`, que **sobrescreve**. Na previsão, trocar por `os.link(tmp, destino)` e apagar o temporário.

### `baixar_clima.py` (alterado, D-16)

Trecho a mudar, linhas 57-64:

```python
def abrir_pasta(destino, agora):
    """(pasta, plano) da coleta a retomar ou de uma nova; plano None se a mais recente já terminou."""
    pastas = sorted(p.parent for p in destino.glob("*/plano.json"))
    for pasta in pastas:
        if not (pasta / "manifesto.json").exists():
            return pasta, json.loads((pasta / "plano.json").read_text(encoding="utf-8"))
    if pastas:
        return pastas[-1], None
```

- Retornar `None` só se o `plano["end"]` da última for pelo menos `epiweek(agora.date() - timedelta(days=7))`.
- O arquivo usa só a biblioteca padrão e não importa `previsao` (tem `epiweek` própria, linhas 19-28). Manter.
- **Conflito:** a pesquisa sugere não retomar pasta incompleta de semana antiga. `tests/test_clima_semanal.py` linhas 75-90 retoma 10 dias depois e exige a mesma pasta. O plano precisa escolher: manter a retomada ou mudar o teste de propósito.

### `baixar.py` (alterado)

`buscar`, linhas 44-47. Acrescentar `ConnectionError` e `http.client.IncompleteRead` à tupla (e `http.client` ao import da linha 6):

```python
        except (urllib.error.URLError, TimeoutError):
            if tentativa == 5:
                raise
        time.sleep(3 * (tentativa + 1))
```

Não há teste de `buscar` hoje; todos a substituem. O teste novo precisa trocar `urllib.request.urlopen` e `time.sleep`.

## Padrões de teste

`pytest`, `tests/` sem `conftest.py`, `pythonpath = ["."]`. Dados sintéticos em `tmp_path`, sem rede. Nomes de teste em português. Antes de rodar: `export UV_PROJECT_ENVIRONMENT=.venv`.

**Coleta falsa com manifesto** (`tests/test_relatorio.py`, linhas 16-41): `corpo(semanas, casos=lambda d: 2)` monta o CSV; `montar(raiz, especiais, nome, manifesto=True)` grava a pasta. É a base para as fixtures de `ver_em`. Para a cópia semanal, o `nome` muda a data, e é preciso acrescentar itens `chikungunya_*` e usar a fonte `infodengue-semanal`.

```python
def corpo(semanas, casos=lambda d: 2):
    linhas = ["data_iniSE,SE,casos,casprov"]
    for d in reversed(semanas):
        ano, se = semana_de(d)
        linhas.append(f"{d},{ano}{se:02d},{casos(d)},1.0")
    return ("\n".join(linhas) + "\n").encode()
```

**Clima falso** (`tests/test_clima.py`, linhas 13-20 e 37-47): `gravar(raiz, fonte, itens, nome=...)` e `semanal(domingos)`.

**Raiz e rede trocadas** (`tests/test_historico.py`, linhas 13-28):

```python
@pytest.fixture
def raiz(tmp_path, monkeypatch):
    shutil.copy(baixar.RAIZ / "municipios_rj.csv", tmp_path)
    monkeypatch.setattr(baixar, "RAIZ", tmp_path)
    return tmp_path
```

Para o clima semanal, `test_clima_semanal.py` linhas 19-45 já troca `RAIZ`, `chave`, `travar` e `semanas`, e traz a classe `Api` falsa.

**Casos de borda** (`test_relatorio.py`, linhas 69-78): `@pytest.mark.parametrize("texto, erro", ...)` com `pytest.raises(ValueError, match=...)`.

**Fixture cara** (`test_base.py`): `@pytest.fixture(scope="module")` com `tmp_path_factory`. Usar no backtest sintético. `test_base.py` importa `duckdb`; não copiar esse import.

**Vazamento (AVAL-03):** não há análogo; seguir o Padrão 7 da pesquisa, com controle positivo.

## Padrões comuns

| Padrão | Fonte | Aplicar em |
|---|---|---|
| `RAIZ` e parâmetro `raiz=RAIZ` | `clima.py` 16, 56 | toda leitura |
| sha256 contra o manifesto | `relatorio_dados.py` 52-55, `clima.py` 33-39 | `arquivo.py`, `prever.py` |
| Pasta sem manifesto não vale | `relatorio_dados.py` 24-29 | `arquivo.py` |
| `encoding="utf-8"`, `newline=""` em CSV | `relatorio_dados.py` 35, 127 | todas as saídas |
| Manifesto gravado por último | `baixar.py` 131-132 | saídas com proveniência |
| Saída em `dados/`, fora do Git | `.gitignore` | `avaliar.py`, `prever.py` |
| Docstring com `Uso: python -m previsao.<nome>` | `base.py` 1, `clima.py` 1 | `avaliar.py`, `prever.py` |
| `sys.stdout.reconfigure(encoding="utf-8")` ao imprimir acentos | `clima.py` 166 | scripts que imprimem |

Não há `logging` no projeto: usa `print`.

## Sem análogo

| Item | Motivo | Usar |
|---|---|---|
| Sorteio do atraso | não há aleatoriedade no código | Pesquisa, "Sorteio" |
| Quantis e WIS | não há métrica no código | Pesquisa, Padrões 3 e 5 |
| Teste de vazamento | não há | Pesquisa, Padrão 7 |
| Agendamento no mini PC | não há unidade no repositório | Pesquisa, Padrão 8; olhar o servidor na execução |
| Cópia dos arquivos de previsão para o backup | a rotina de backup não está no repositório | Conferir na execução |
