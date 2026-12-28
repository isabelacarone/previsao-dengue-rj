---
phase: 01-base-nica
plan: 04
subsystem: dados
tags: [ibge, populacao, duckdb, base]
requires:
  - phase: 01-base-nica
    provides: "Histórico (01-01), relatório (01-02) e clima (01-03)"
provides:
  - "Base única por município e semana"
  - "População com data de publicação"
affects: [01-05, fase 2, fase 3]
key-files:
  created: [previsao/populacao.py, previsao/base.py, populacao_publicacoes.csv, tests/test_populacao.py, tests/test_base.py]
  modified: [baixar.py]
key-decisions:
  - "Cada semana usa a última população já publicada, sem interpolar"
requirements-completed: [DADOS-04, DADOS-05]
completed: 2026-12-28
---

# Fase 1, plano 04: população e base única

**A base tem uma linha por município e semana, de 2010 até a última semana completa, com casos, clima e população.**

## Commits
- População: `feat(01-04): adiciona população do IBGE`
- `0e73301`: base única

## Verificação
- Nenhum par de município e semana se repete, e as semanas 53 estão presentes.
- Semana ausente fica nula e marcada. Nenhuma linha usa população publicada depois da semana.
- As 17 datas de publicação têm fonte no IBGE, então nenhuma precisou da data de reserva de 31 de dezembro.

## Limites conhecidos
- A API do IBGE devolve o valor atual. Parte das estimativas foi modificada depois da publicação, e o valor original não é recuperável por ela.
- A relação municipal de agosto de 2023 não entra.
- A última semana de casos e as duas últimas de clima ficam ausentes, por ainda não estarem completas.
