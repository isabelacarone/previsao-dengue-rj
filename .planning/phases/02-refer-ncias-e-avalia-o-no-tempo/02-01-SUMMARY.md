---
phase: 02-refer-ncias-e-avalia-o-no-tempo
plan: 01
subsystem: testing
tags: [protocolo, tomllib, proveniencia, atraso-simulado]

requires:
  - phase: 01-base-unica
    provides: histórico de casos em pasta datada e as temporadas de teste e de treino em previsao/regra.py
provides:
  - protocolo.toml com curvas de atraso, premissas, sementes, faixas, escala e regras das referências
  - previsao.protocolo.carregar, NIVEIS e proveniencia
affects: [02-03, 02-04, 02-05, 02-06, 02-07, phase-3]

tech-stack:
  added: []
  patterns:
    - regras da avaliação lidas de um arquivo versionado, não de constantes espalhadas
    - toda saída registra commit do código, commits do protocolo, sha256 do protocolo e versão do Python

key-files:
  created:
    - protocolo.toml
    - previsao/protocolo.py
    - tests/test_protocolo.py
  modified:
    - .planning/research/PITFALLS.md
    - .planning/research/SUMMARY.md

key-decisions:
  - "Protocolo da avaliação congelado em commit próprio: curvas propostas, última semana ausente só no cenário lento e mediana igual ao número visto"
  - "Sem push do protocolo: a ordem entre regras e erros só aparece no histórico local"
  - "Proveniência vigia previsao/, protocolo.toml e baixar.py, e recusa rodar com mudança não commitada neles"

patterns-established:
  - "Mudança no protocolo depois do primeiro commit é declarada; proveniencia lista todos os commits dele"

requirements-completed: []

duration: 4min
completed: 2026-12-29
---

# Phase 2 Plan 01: Protocolo congelado e proveniência Summary

**Regras da avaliação fixadas em `protocolo.toml`, num commit sozinho e anterior a qualquer código de métrica, com um carregador que registra de qual commit e de qual protocolo cada saída vem.**

## Performance

- **Duration:** cerca de 4 min
- **Started:** 2026-12-29T18:09Z
- **Completed:** 2026-12-29T18:12Z
- **Tasks:** 2 executadas; a Task 1 (checkpoint de decisão) já estava respondida
- **Files modified:** 5, fora os de planejamento

## Accomplishments

- `protocolo.toml` entrou no Git sozinho, quando `previsao/metricas.py` e `previsao/avaliar.py` ainda não existiam.
- `previsao/protocolo.py` lê o protocolo, expõe os 9 níveis e monta a proveniência só com a biblioteca padrão.
- A fonte dos números de atraso agora aponta para Mizzi et al. (arXiv 2112.12101).

## Task Commits

1. **Task 1: Confirmar o que fica congelado** - sem commit nesta execução; respostas registradas antes em `02-CONTEXT.md` (`99fe005`)
2. **Task 2: Protocolo sozinho** - `3cd9674` (feat)
3. **Task 2: Correção da citação** - `f8484a3` (docs)
4. **Task 3, RED: testes** - `c0d681a` (test)
5. **Task 3, GREEN: carregador e proveniência** - `3a8844c` (feat)

Não houve commit de refatoração.

## Verificação

- Comando de verificação da Task 2: passou.
- `git show --name-only` do commit do protocolo lista só `protocolo.toml`.
- Nas três curvas, `idades` e `vistos` têm o mesmo tamanho, `vistos` não decresce e termina em 1.0.
- `PITFALLS.md` cita Mizzi e não sobra Koplewitz nele nem em `research/SUMMARY.md`.
- RED: a coleta dos testes falhou por falta de `previsao.protocolo`.
- `uv run --locked pytest -q tests/test_protocolo.py`: passou, inclusive os casos de árvore suja.
- `uv run --locked pytest -q`: a suíte inteira passou.
- `grep -v '^#' previsao/protocolo.py | grep -c duckdb`: 0.
- `proveniencia()` no repositório real, depois dos commits: devolveu um único commit do protocolo.

## Decisions Made

As da usuária estão em `02-CONTEXT.md`, "Respostas ao checkpoint do 02-01". O `protocolo.toml` as repete e declara, em comentário, que o número principal sai otimista se a ausência da última semana for comum.

## Deviations from Plan

Nenhuma correção automática foi necessária. Diferenças em relação ao texto do plano:

- O escopo dos commits é `02-01`, e não `02` como no exemplo, por orientação de quem chamou a execução.
- Há testes além dos listados: formato das curvas de atraso e mudança só no índice do Git.
- `AVAL-02` não foi marcado como concluído em `REQUIREMENTS.md`. Este plano só fixa os cenários; a simulação é do 02-03, que também lista o requisito.
- `02-CONTEXT.md` não mudou, porque as respostas já estavam nele.

## Issues Encountered

Duas chamadas do terminal não passaram pela checagem do modo automático porque um hook reescreve o comando. Foram reenviadas com o texto que o hook produz, como a própria mensagem pedia, e rodaram.

## Não verificado e limites

- Os números das fontes de atraso vieram de `02-RESEARCH.md`; os artigos não foram relidos nesta execução.
- A data do commit do protocolo é a do relógio da máquina. Não há registro externo, porque não houve push.
- Os campos de regra escritos em texto (`lacuna`, `mediana`, `metodo_quantil` e outros) ainda não têm código que os cumpra; isso vem nos planos seguintes.
- `proveniencia` não olha `baixar_clima.py`, `pyproject.toml`, `uv.lock` nem arquivos ignorados pelo Git.

## User Setup Required

Nenhum.

## Next Phase Readiness

Os módulos de atraso, referências, métricas e previsão semanal podem ler as regras com `protocolo.carregar()`. `proveniencia()` é o que `avaliar.py` e `prever.py` devem chamar antes de gravar qualquer saída.

## Self-Check: PASSED

Conferidos `protocolo.toml`, `previsao/protocolo.py`, `tests/test_protocolo.py` e os commits `3cd9674`, `f8484a3`, `c0d681a` e `3a8844c`.

---
*Phase: 02-refer-ncias-e-avalia-o-no-tempo*
*Completed: 2026-12-29*
