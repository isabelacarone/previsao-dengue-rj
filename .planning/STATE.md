---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
status: executing
stopped_at: Fase 2 verificada (4 de 5 critérios); aguarda as terças de janeiro
last_updated: "2026-12-29T19:51:11.054Z"
last_activity: 2026-12-29
progress:
  total_phases: 4
  completed_phases: 1
  total_plans: 12
  completed_plans: 12
  percent: 25
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-12-28)

**Core value:** Uma avaliação honesta: a previsão de cada data usa só o que se sabia naquela data, dentro do que os dados permitem, e o resultado sai publicado mesmo que o modelo perca para uma referência simples.
**Current focus:** Phase 2 — referências e avaliação no tempo

## Current Position

Phase: 02 (refer-ncias-e-avalia-o-no-tempo) — EXECUTING
Plan: 7 of 7
Status: Verificada, 4 de 5 critérios; critério 5 e AVAL-07 aguardam 2027-01-05 e 2027-01-12
Last activity: 2026-12-29

Progress: [██████████] 100% dos planos já escritos

## Performance Metrics

**Velocity:**

- Total plans completed: 5
- Average duration: -
- Total execution time: 0 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 1 | 5 | - | - |

**Recent Trend:**

- Last 5 plans: -
- Trend: -

*Updated after each plan completion*
| Phase 02 P01 | 4min | 2 tasks | 5 files |
| Phase 02 P02 | 10min | 2 tasks | 4 files |
| Phase 02 P03 | 7min | 2 tasks | 5 files |
| Phase 02 P04 | 35min | 2 tasks | 7 files |
| Phase 02 P06 | 25min | 2 tasks | 5 files |

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- Prever casos notificados (`casos`), não os prováveis (`casprov`)
- Prever dengue nos 92 municípios; chikungunya fica fora do v1
- Fazer duas avaliações: passado com atraso simulado e teste real com as cópias semanais
- Fechar o v1 com a avaliação do passado; o teste real entra com as semanas que houver
- Trabalhar localmente sem a licença confirmada, com a publicação bloqueada
- [Phase 02-01]: Protocolo da avaliação congelado em commit próprio, sem push; última semana ausente só no cenário lento e mediana igual ao número visto
- [Phase 02-02]: Clima semanal baixa o período inteiro em pasta nova; retomar uma coleta antiga exige uma segunda execução
- [Phase 02-03]: Leitura por data: a semana em curso no download do histórico não aparece, e com cópia real o cenário não muda o que se vê
- [Phase 02-04]: Referências só contam o erro de alvo com idade 10 até a data; o modo real de prever não grava antes da primeira terça; fontes inclui as cópias lidas
- [Phase 02-06]: Previsão que não confere com o registro fica sem nota no teste real; commit só de documento não descarta a rodada do passado

### Pending Todos

None yet.

### Blockers/Concerns

- [Phase 4] Licença do InfoDengue e do Mosqlimate não confirmada. Bloqueia a publicação de dados e resultados, mas não o trabalho local. O pedido é redigido na fase 1
- [Phase 2] Os cenários de atraso se apoiam em números de 2011 a 2016, só da cidade do Rio. O atraso atual no estado não foi medido
- [Phase 2] A primeira coleta automática rodou em 2026-12-29, sem a semana encerrada no sábado anterior. As referências precisam lidar com essa ausência
- [Phase 2] Critério 5 e AVAL-07 pendentes: conferir a previsão semanal em 2027-01-05 (14h às 18h) e em 2027-01-12. A chave e a rede do clima com o código novo só se provam em 2027-01-05, às 15h

## Deferred Items

Items acknowledged and carried forward from previous milestone close:

| Category | Item | Status | Deferred At |
|----------|------|--------|-------------|
| *(none)* | | | |

## Session Continuity

Last session: 2026-12-29T19:26:07.232Z
Stopped at: Fase 2 verificada (4 de 5 critérios); aguarda as terças de janeiro
Resume file: .planning/phases/02-refer-ncias-e-avalia-o-no-tempo/02-HUMAN-UAT.md
