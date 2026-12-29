---
phase: 02-refer-ncias-e-avalia-o-no-tempo
plan: 02
subsystem: infra
tags: [coleta, infodengue, mosqlimate, urllib, pytest]

requires:
  - phase: 01-base-nica
    provides: "baixar.py (cópia semanal dos casos) e baixar_clima.py (coleta retomável do clima dos 92)"
provides:
  - "buscar() tenta de novo quando a conexão cai durante a leitura"
  - "baixar_clima.py abre uma pasta datada nova a cada semana, sem alterar as anteriores"
affects: [02-03, 02-05, previsão semanal, teste real]

tech-stack:
  added: []
  patterns:
    - "Coleta semanal do clima: retoma a incompleta primeiro; só abre pasta nova se a última completa termina antes da semana anterior"

key-files:
  created:
    - tests/test_baixar.py
  modified:
    - baixar.py
    - baixar_clima.py
    - tests/test_clima.py

key-decisions:
  - "A coleta nova do clima baixa o período inteiro desde 201001, na mesma fonte, para base.py continuar lendo sem mudança (D-16)"

patterns-established:
  - "Teste de rede em buscar: urlopen e time.sleep falsos, sem acesso externo"

requirements-completed: []

duration: 10min
completed: 2026-12-29
---

# Phase 2 Plan 02: coleta mais resistente e clima semanal Summary

**Uma queda de conexão no meio da leitura agora é tentada de novo, e o clima dos 92 passa a ganhar uma pasta datada por semana sem tocar nas anteriores.**

## Performance

- **Duration:** cerca de 10 min
- **Started:** 2026-12-29T18:13Z
- **Completed:** 2026-12-29T18:23Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- `buscar` repete em `ConnectionError` e `http.client.IncompleteRead`. Tentativas, esperas e modos não mudaram.
- `abrir_pasta` só responde "completo" quando a última coleta já chega à semana anterior à de hoje.
- Uma coleta interrompida continua sendo retomada na mesma pasta. O teste `test_retoma_depois_de_queda` passou sem alteração.

## Task Commits

1. **Task 1: `buscar` repete em conexão derrubada** - `0c0ae43` (fix)
2. **Task 2: coleta semanal do clima dos 92** - `14f324f` (feat)

Cada tarefa tem um commit só, como o plano pede. Os testes novos foram rodados antes da mudança e falharam (4 na Task 1, 2 na Task 2), mas não há commit `test(...)` separado.

## Verification

| Comando | Resultado |
|---|---|
| `pytest -q tests/test_baixar.py tests/test_historico.py` | 9 passaram |
| `pytest -q tests/test_clima.py` | 13 passaram |
| `pytest -q --ignore=tests/test_protocolo.py` | 79 passaram |
| `pytest -q` (suíte inteira) | 91 passaram |
| `grep -c IncompleteRead baixar.py` | 1 |

Todos com `uv run --locked`, sem rede.

## Decisions Made

Nenhuma além das do plano.

## Deviations from Plan

- **AVAL-07 e AVAL-01 não foram marcados como concluídos.** O plano os lista, mas só prepara a coleta. Os dois voltam nos planos 02-03, 02-04, 02-06 e 02-07. `requirements-completed` ficou vazio.
- **Um teste a mais** em `tests/test_clima.py`: depois de retomar uma coleta antiga, a execução seguinte abre a da semana. É o comportamento descrito no docstring.

## Issues Encountered

O hook de lint apontou avisos de estilo que já existiam antes: imports numa linha só (I001) em `baixar.py` e `baixar_clima.py`, `timezone.utc` (UP017) em `baixar.py` e `open` sem `with` na trava (SIM115) em `baixar_clima.py`. Não foram alterados, por estarem fora do escopo.

## Não verificado

- Nada rodou contra o InfoDengue ou o Mosqlimate, nem no servidor. O servidor ainda usa o código antigo até o 02-05.
- Duração e número de pedidos de uma coleta semanal real do clima depois desta mudança.

## Next Phase Readiness

- Para o 02-05: são necessárias as duas execuções semanais já previstas (terça e quarta), porque uma retomada de coleta antiga não baixa a da semana na mesma chamada.
- A janela de terça continua sendo checada só no início da coleta (limite já registrado na verificação da fase 1). Com coleta toda semana, o horário do agendamento passa a importar.
- Cada semana grava o período inteiro de novo, então o espaço em disco cresce semana a semana. O 02-05 já prevê anotar o espaço livre.

## User Setup Required

None - no external service configuration required.

---
*Phase: 02-refer-ncias-e-avalia-o-no-tempo*
*Completed: 2026-12-29*

## Self-Check: PASSED

Arquivos e commits `0c0ae43` e `14f324f` conferidos.
