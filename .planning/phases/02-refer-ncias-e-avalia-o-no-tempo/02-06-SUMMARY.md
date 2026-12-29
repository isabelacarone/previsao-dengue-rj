---
phase: 02-refer-ncias-e-avalia-o-no-tempo
plan: 06
subsystem: testing
tags: [wis, cobertura, atraso-simulado, backtest, processpoolexecutor]

requires:
  - phase: 02-refer-ncias-e-avalia-o-no-tempo (plano 04)
    provides: Referencias.prever, lacunas e o formato dos CSV de previsão
provides:
  - previsao.metricas com WIS, cobertura e razão das somas
  - previsao.avaliar com a nota do passado e do teste real
  - resultados do passado em dados/derivados/avaliacao, fora do Git
affects: [02-07, phase-3]

tech-stack:
  added: []
  patterns:
    - rodadas independentes (cenário e semente) em vários processos, com saída igual byte a byte à de um só
    - resultados publicados só no fim, depois de conferir de novo código e protocolo

key-files:
  created:
    - previsao/metricas.py
    - previsao/avaliar.py
    - tests/test_metricas.py
    - tests/test_avaliar.py
  modified:
    - previsao/arquivo.py

key-decisions:
  - "Previsão cujo CSV não confere com o .json ao lado fica sem nota, aparece no relatório e o comando sai com código 1"
  - "Commit que só mexe em documento, feito durante a rodada, não descarta a avaliação"
  - "O passado usa até 6 processos e deixa 2 núcleos livres"

requirements-completed: [AVAL-05, AVAL-06]

duration: 25min
completed: 2026-12-29
---

# Phase 2 Plan 06: Nota do passado e do teste real Summary

**As três referências foram pontuadas nas três temporadas, nos três cenários com dez sementes e nos dados revisados; a nota do teste real está pronta e ainda não tem semana para pontuar.**

## Performance

- **Duration:** cerca de 25 min
- **Started:** 2026-12-29T19:01Z
- **Completed:** 2026-12-29T19:26Z
- **Tasks:** 2
- **Files modified:** 5, fora os de planejamento
- **Rodada completa:** 31 rodadas em 6 processos, 548 s. Uma rodada sozinha levou 66 s.

## Onde estão os resultados

Tudo fora do Git.

- `dados/derivados/avaliacao/passado.md` e `passado.csv`: as tabelas.
- `dados/derivados/avaliacao/passado.json`: proveniência, fontes lidas e alvos ausentes.
- `dados/derivados/avaliacao/tempo-real.md` e `tempo-real.csv`: o teste real.
- `dados/previsoes/retrospectiva/notas.csv.gz` e `quantis.csv.gz`: as linhas.

A rodada é do commit `41405f3`.

## Task Commits

1. **Task 1, testes:** `bae4545` (test)
2. **Task 1, métricas e passado:** `bbf72fc` (feat)
3. **Task 2, testes do teste real:** `57e17e1` (test)
4. **Task 2, teste real:** `48542c2` (feat)
5. **Task 2, commit de documento durante a rodada:** `41405f3` (fix)

Os testes das duas tarefas foram rodados antes do código e falharam por falta do módulo e da função. O teste do `fix` foi commitado junto com a correção, sem rodar antes dela.

## Uso

```bash
python -m previsao.avaliar passado [--cenarios ...] [--sementes ...] [--processos N]
python -m previsao.avaliar tempo-real [--previsoes DIR] [--copias DIR]
```

Códigos de saída: 0 gravado; 1 há previsão que não confere com o registro; 5 código sem commit, ou mudança no código ou no protocolo durante a rodada.

## Verificação

- `uv run --locked pytest -q`: 210 testes passaram no commit da rodada.
- `passado.md` e `tempo-real.md` existem e são ignorados pelo Git; `git status` não listou nada depois da rodada.
- `passado.csv` tem as 3 referências, h de 1 a 4, as 3 temporadas, os 3 cenários e `revisado`, com e sem a capital.
- O commit gravado em `passado.json` é o `HEAD` da rodada, e o protocolo tem um commit só.
- Os 92 geocódigos estão em `notas.csv.gz`, com as três referências em cada caso.
- O primeiro commit de `previsao/metricas.py` é posterior ao de `protocolo.toml`.
- Conferências de coerência, só com saída de passou ou falhou (valores finitos, faixas, ordem esperada entre horizontes e cenários): todas passaram. A leitura do relatório não mostrou sinal de defeito.
- Em dados sintéticos, a rodada em 3 processos grava os mesmos bytes que em um. Nos dados reais, a rodada em série completa não foi feita para comparar.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Bloqueio] Leitura da cópia da verdade**
- **Found during:** Task 2
- **Issue:** `Arquivo` só dava a cópia mais recente até uma data, e a nota precisa da primeira com 10 semanas.
- **Fix:** `Arquivo.primeira_copia` e `Arquivo.valor_na_copia`. `previsao/arquivo.py` não estava em `files_modified`.
- **Committed in:** `48542c2`

**2. [Rule 2 - Correção] Previsão alterada ou sem registro**
- **Found during:** Task 2
- **Issue:** o plano não dizia o que fazer com um CSV que não confere com o `.json`.
- **Fix:** fica sem nota, é listado no relatório e o código de saída é 1.
- **Committed in:** `48542c2`

**3. [Rule 2 - Correção] Código conferido também no fim**
- **Found during:** Tasks 1 e 2
- **Issue:** uma mudança durante a rodada deixaria o commit gravado errado.
- **Fix:** as saídas são montadas numa pasta temporária e só vão para o lugar se código e protocolo não mudaram. Um commit só de documento entrou na árvore durante a execução, e por isso a conferência compara o conteúdo vigiado, não só o `HEAD`.
- **Committed in:** `bbf72fc` e `41405f3`

### Outras diferenças

- O paralelismo e a opção `--processos` não estavam no plano.
- A rodada de medida (central, semente 0) gravou nos mesmos arquivos, que a rodada completa substituiu.
- O texto fixo dos dois relatórios foi revisado seguindo o arquivo da skill `humanizador-ptbr`, sem chamar a skill pela ferramenta.

**Total deviations:** 3 auto-fixed
**Impact on plan:** sem mudança no protocolo nem nas regras das referências.

## Issues Encountered

Os primeiros testes do teste real usavam a data errada para o alvo de h = 1. A data foi corrigida nos testes antes do commit.

O `ruff` aponta dois avisos em `previsao/baixar_grande.py` e `previsao/relatorio_dados.py`, que este plano não tocou.

## Não verificado e limites

- O teste real só foi exercitado com dados sintéticos. Não há previsão gravada, e este PC não tem pasta de cópias semanais: para a nota, será preciso apontar `--copias` e `--previsoes` para os arquivos trazidos do servidor ou do backup.
- A verdade do teste real é a primeira cópia com 10 semanas entre as que estiverem na pasta. Se faltar uma cópia na pasta, uma posterior entra no lugar.
- A usuária ainda não abriu as tabelas. Isso é o 02-07.
- Nada foi rodado no Linux.

## User Setup Required

Nenhum.

## Next Phase Readiness

O 02-07 pode abrir `passado.md`. AVAL-07 continua pendente até a primeira previsão real.

## Self-Check: PASSED

Conferidos os cinco arquivos de código, os sete arquivos de resultado e os commits `bae4545`, `bbf72fc`, `57e17e1`, `48542c2` e `41405f3`.

---
*Phase: 02-refer-ncias-e-avalia-o-no-tempo*
*Completed: 2026-12-29*
