---
phase: 02-refer-ncias-e-avalia-o-no-tempo
plan: 04
subsystem: testing
tags: [referencias, quantis, vazamento, previsao-semanal, os.link, proveniencia]

requires:
  - phase: 02-refer-ncias-e-avalia-o-no-tempo (plano 03)
    provides: previsao.arquivo, a leitura do que se sabia numa data
provides:
  - previsao.referencias com Referencias.prever (ponto e 9 quantis das três referências)
  - previsao.prever com a previsão semanal, o ensaio e a conferência
  - verificador de vazamento com os dois controles positivos
affects: [02-05, 02-06, 02-07, phase-3]

tech-stack:
  added: []
  patterns:
    - erros acumulados em ordem de data, uma instância de Referencias por cenário e semente
    - saída do teste real publicada por link exclusivo, com .json de proveniência ao lado

key-files:
  created:
    - previsao/referencias.py
    - previsao/prever.py
    - tests/test_referencias.py
    - tests/test_vazamento.py
    - tests/test_prever.py
  modified:
    - previsao/arquivo.py
    - tests/test_arquivo.py

key-decisions:
  - "Uma origem só dá erro se o alvo completou a idade 10 até o sábado de referência e até a data: no domingo e na segunda isso tira a origem mais nova"
  - "Antes da primeira terça do protocolo, o modo real não grava (código 4)"
  - "Arquivo.fontes(t) inclui as cópias que a instância já leu, mesmo em datas anteriores a t"

patterns-established:
  - "Quem precisa da proveniência chama fontes(t) depois das previsões"

requirements-completed: [AVAL-03, AVAL-04]

duration: 35min
completed: 2026-12-29
---

# Phase 2 Plan 04: Referências e previsão semanal Summary

**As três referências saem com 9 quantis de 1 a 4 semanas, um teste de vazamento que falha quando o erro é plantado, e a previsão de terça que se grava uma vez só.**

## Performance

- **Duration:** cerca de 35 min, dos quais 7 numa rodada de testes lenta, corrigida antes do commit
- **Completed:** 2026-12-29
- **Tasks:** 2
- **Files modified:** 7, fora os de planejamento

## Task Commits

1. **Task 1, testes:** `7c67694` (test)
2. **Task 1, fontes das cópias lidas:** `1db4754` (fix)
3. **Task 1, referências:** `f578454` (feat)
4. **Task 2, testes:** `9cf1d4b` (test)
5. **Task 2, previsão semanal:** `023a7cd` (feat)

O teste da Task 1 foi rodado antes do código e falhou na importação. O da Task 2 foi commitado antes do código, mas não foi rodado sem ele.

## Assinaturas

```python
# previsao/referencias.py
NOMES = ("ultima_semana", "ano_anterior", "media_historica")
Referencias(arquivo)
Referencias.prever(t, municipios, horizontes=(1, 2, 3, 4))
    # [{referencia, geocodigo, h, sabado_ref, sabado_alvo, ponto, quantis}]
Referencias.observado(geo, domingo_alvo)   # valor na idade 10, ou None

# previsao/prever.py
rodar(dados=RAIZ / "dados", copias=None, agora=None, ensaio=False, proveniencia=None)  # código de saída
lacunas(previsoes, hoje, primeira_terca)   # [terças sem CSV]
conferir(dados=RAIZ / "dados", hoje=None)  # 0 ou 1
principal(argv=None)

# previsao/arquivo.py, novo ou alterado
Arquivo.copia(t)      # pasta da cópia que vale em t, ou None (antes era _copia)
Arquivo.inicio(geo)   # primeiro domingo do município no histórico
Arquivo.fontes(t)     # agora inclui as cópias já lidas pela instância
```

Códigos de saída de `prever`: 0 gravado ou já estava; 1 CSV sem `.json` ou sha256 diferente; 3 sem cópia completa; 4 fora de terça ou antes da primeira; 5 código sem commit.

## Verificação

- `uv run --locked pytest -q`: 186 testes passaram.
- O teste de vazamento roda nos três cenários, com e sem cópia real, numa terça e num domingo. Os dois controles positivos falham como devem.
- `.total(` em `previsao/referencias.py`, fora comentários: 0.
- `os.replace` em `previsao/prever.py`: 0.
- `import previsao.prever` não carrega o `duckdb`.
- Ensaio, depois do commit, com as cópias do disco de backup: código 0, cerca de 73 s. `tempo-real` não foi criada e nenhuma pasta temporária ficou em `dados/previsoes`.
- Duração de um cenário e uma semente numa temporada (2025-26), medida com um quarto dos municípios e multiplicada por 4: cerca de 90 s, sendo cerca de 70 s só a primeira data. Para o 02-06 (3 temporadas, 31 rodadas em um processo), a estimativa é de cerca de 1 hora. É estimativa, não medida.

Nenhum erro de previsão foi mostrado nem salvo, e não houve previsão real.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Correção] Proveniência incompleta quando se lêem datas passadas**
- **Found during:** Task 1
- **Issue:** `fontes(t)` só listava a cópia que valia em `t`. As origens passadas lêem cópias mais antigas.
- **Fix:** o `Arquivo` anota cada cópia que usa, e `fontes(t)` as inclui. Outra configuração criada por `com` começa sem anotações.
- **Files modified:** `previsao/arquivo.py`, `tests/test_arquivo.py`, `tests/test_prever.py`
- **Committed in:** `1db4754`

**2. [Rule 1 - Bug] Procura de semana voltava até 2010 sem haver dado**
- **Found during:** Task 1
- **Issue:** nos testes, com histórico curto, a rodada levou 7 minutos.
- **Fix:** `Arquivo.inicio(geo)` limita a procura e as origens à primeira semana do município. O resultado não muda.
- **Committed in:** `1db4754` e `f578454`

**3. [Rule 1 - Correção] Alvo sem a idade 10 na data**
- **Found during:** Task 1
- **Issue:** com `t` no domingo ou na segunda, o observado do alvo mais novo seria lido numa data depois de `t`, e uma cópia posterior poderia entrar.
- **Fix:** o limite é o menor entre `sabado_ref(t) - 70 dias` e `t - 73 dias`. Na terça e de quarta a sábado, é a regra do plano.
- **Committed in:** `f578454`

**4. [Rule 2 - Correção] Modo real antes da primeira terça**
- **Found during:** Task 2
- **Issue:** o plano não dizia o que fazer numa terça anterior a `primeira_terca`, e um disparo criaria uma previsão fora do teste.
- **Fix:** código 4, nada gravado.
- **Committed in:** `023a7cd`

### Outras diferenças

- Códigos que o plano não dava: 1 para CSV sem `.json` numa segunda execução e para problema achado por `--conferir`; 3 para `--ensaio` sem cópia nenhuma.
- Só a falta de cópia e erros inesperados vão para `tentativas.jsonl`. Nos códigos 4 e 5 nada é gravado; a terça aparece depois como lacuna.
- Dois testes da Task 1 foram ajustados no commit do código: a data da coleta de clima sintética e a checagem de saída vazia do verificador, que antes não conferia nada.

**Total deviations:** 4 auto-fixed
**Impact on plan:** sem mudança no protocolo nem nas regras das referências.

## Issues Encountered

Uma chamada do terminal não passou pela checagem do modo automático porque um hook reescreve o comando. Foi reenviada com o texto que o hook produz, como a mensagem pedia.

## Não verificado e limites

- O modo real de `prever` não foi executado: só o ensaio e os testes sintéticos.
- Nada foi testado no mini PC (Linux). A duração lá deve ser diferente.
- Se a máquina cair entre a publicação do CSV e a gravação do `.json`, o CSV fica sem registro. Ele não é refeito; `--conferir` acusa.
- `fontes(t)` lista o que a instância leu até ali. Numa instância que percorre muitas datas, inclui cópias de todas elas.
- Cada lacuna nova na última semana monta a sua amostra desde o começo, o que custa mais na primeira vez.

## Next Phase Readiness

O 02-05 pode instalar `python -m previsao.prever`. O 02-06 pode usar `Referencias`, com uma instância por cenário e semente e as datas em ordem crescente. AVAL-07 está implementado, mas só fecha depois da instalação e da primeira terça.

## Self-Check: PASSED

Conferidos os sete arquivos e os commits `7c67694`, `1db4754`, `f578454`, `9cf1d4b` e `023a7cd`.

---
*Phase: 02-refer-ncias-e-avalia-o-no-tempo*
*Completed: 2026-12-29*
