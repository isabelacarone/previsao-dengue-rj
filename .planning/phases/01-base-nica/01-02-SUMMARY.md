---
phase: 01-base-nica
plan: 02
subsystem: dados
tags: [relatorio, licenca, decisao]
requires:
  - phase: 01-base-nica
    provides: "Histórico datado e regra commitada (01-01)"
provides:
  - "Relatório do histórico por município"
  - "Decisão de seguir"
  - "Dois pedidos de licença redigidos"
affects: [01-03, 01-04, 01-05, fase 2, fase 4]
key-files:
  created: [previsao/relatorio_dados.py, tests/test_relatorio.py, .planning/phases/01-base-nica/01-LICENCA.md, .planning/phases/01-base-nica/01-DECISAO.md]
  modified: []
key-decisions:
  - "A usuária respondeu \"Seguir\" em 2026-12-28"
requirements-completed: [DADOS-02]
completed: 2026-12-28
---

# Fase 1, plano 02: licença, relatório e decisão

**O projeto segue: a regra foi atendida e a usuária confirmou depois de ler o resultado.**

## Commits
- `e55f72f`: registro dos pedidos de licença
- `a23403d`: relatório do histórico

## Para as próximas fases
- A fonte preenche com zero as semanas sem registro. A regra conta ausências, então quase não separa os municípios.
- Há municípios com uma temporada de teste toda zerada. Neles, prever zero acerta tudo, e o erro dessa temporada diz pouco.
- As faixas de semanas zeradas de RES-02 precisam ser definidas antes do primeiro cálculo de erro.

## Pendente
- Os pedidos de licença estão em `dados/licenca/` e esperam o envio pela usuária.
