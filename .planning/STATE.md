---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
status: executing
stopped_at: "Fase 3: lote rodando no notebook desde 2026-12-30 18:40; o plano 03-07 espera a escolha de 2026-27"
last_updated: "2026-12-30T21:50:00.000Z"
last_activity: 2026-12-30
progress:
  total_phases: 4
  completed_phases: 1
  total_plans: 21
  completed_plans: 18
  percent: 25
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-12-28)

**Core value:** Uma avaliação honesta: a previsão de cada data usa só o que se sabia naquela data, dentro do que os dados permitem, e o resultado sai publicado mesmo que o modelo perca para uma referência simples.
**Current focus:** Phase 03 — modelos-com-intervalo-de-incerteza

## Current Position

Phase: 03 (modelos-com-intervalo-de-incerteza) — EXECUTING
Plan: 7 of 9
Status: Executando a fase 3. Fase 2 verificada em 4 de 5 critérios; critério 5 e AVAL-07 aguardam 2027-01-05 e 2027-01-12
Last activity: 2026-12-30 -- Plano 03-06 concluído, regras congeladas em 1785d04; próximo: 03-07, quando a disputa terminar

Progress: [████████░░] 86%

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
| Phase 03 P01 | 15min | 3 tasks | 11 files |
| Phase 03 P02 | 30min | 2 tasks | 6 files |
| Phase 03 P03 | 47min | 3 tasks | 5 files |
| Phase 03 P04 | 40min | 2 tasks | 4 files |
| Phase 03 P05 | 25min | 1 task | 3 files |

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

- [Phase 03, planejamento]: Lista vigiada própria dos modelos, para uma mudança neles não travar as referências (D-11); a trava de D-08 arma antes da disputa, que já calcula erro em temporadas de teste
- [Phase 03-01]: LightGBM 4.7.0 aceito com o CVE-2026-92786; nunca carregar modelo de arquivo nem calcular SHAP
- [Phase 03-01]: Lote no notebook; começa sem nova pergunta se o ensaio de tempo projetar fim até 2027-01-03
- [Phase 03-02]: Falha, forma sem dinâmica ou saída não finita do AutoARIMA caem no passeio aleatório, registrado; calibrar() não filtra por configuração, cenário ou semente, quem chama passa as linhas certas
- [Phase 03-03]: Saída do lote vale pelo sha256 dos arquivos vigiados; a trava de D-08 também exige HEAD descendente do commit do primeiro resultado
- [Phase 03-04]: O relatório recusa unidade ausente ou de outro código; `temporada_antes` e `unidades_de_teste` moram em `unidades.py`
- [Phase 03-05]: A previsão do modelo só traz alvos da temporada da escolha (2026-27) e sai com 7 quando não há nenhum

### Pending Todos

None yet.

### Blockers/Concerns

- [Phase 4] Licença do InfoDengue e do Mosqlimate não confirmada. Bloqueia a publicação de dados e resultados, mas não o trabalho local. O pedido é redigido na fase 1
- [Phase 2] Os cenários de atraso se apoiam em números de 2011 a 2016, só da cidade do Rio. O atraso atual no estado não foi medido
- [Phase 2] A primeira coleta automática rodou em 2026-12-29, sem a semana encerrada no sábado anterior. As referências precisam lidar com essa ausência
- [Phase 2] Critério 5 e AVAL-07 pendentes: conferir a previsão semanal em 2027-01-05 (14h às 18h) e em 2027-01-12. A chave e a rede do clima com o código novo só se provam em 2027-01-05, às 15h
- [Phase 3] Se `03-HUMAN-UAT.md` já existir no fim da fase (backup do modelo pendente), acrescentar itens a ele, sem sobrescrever

## Deferred Items

Items acknowledged and carried forward from previous milestone close:

| Category | Item | Status | Deferred At |
|----------|------|--------|-------------|
| *(none)* | | | |

## Session Continuity

Last session: 2026-12-30T19:58:13.409Z
Stopped at: Fase 3: lote rodando no notebook; 03-07 espera a escolha de 2026-27
Resume file: .planning/phases/03-modelos-com-intervalo-de-incerteza/03-07-PLAN.md
