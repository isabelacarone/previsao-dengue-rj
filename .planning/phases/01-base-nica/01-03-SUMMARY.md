---
phase: 01-base-nica
plan: 03
subsystem: dados
tags: [clima, mosqlimate, era5-land]
requires:
  - phase: 01-base-nica
    provides: "Decisão de seguir (01-02)"
provides:
  - "Clima semanal dos 92 municípios desde 2010, com manifesto"
  - "Leitura do clima com a semana conferida"
affects: [01-04, 01-05, fase 2, fase 3]
key-files:
  created: [baixar_clima.py, previsao/clima.py, tests/test_clima.py, tests/test_clima_semanal.py]
  modified: [README.md]
key-decisions:
  - "Só vale a semana de clima que terminou pelo menos 14 dias antes do download"
requirements-completed: [DADOS-03]
completed: 2026-12-28
---

# Fase 1, plano 03: clima semanal

**O clima semanal dos 92 municípios está em disco, sem semana faltando, e reproduz o clima diário dentro da tolerância.**

## Commits
- Coletor retomável: `feat(01-03): adiciona coletor do clima semanal`
- `50d630d`: conferência da semana e README

## Verificação
- A semana do Mosqlimate vai de domingo a sábado, como a dos casos, incluída a SE 53.
- Temperatura e umidade são a média dos dias; chuva é a soma.
- A cópia local bate com os hashes do servidor. A cópia semanal de casos continua agendada.

## Desvios
- Os campos de umidade se chamam `umid_min_avg`, `umid_med_avg` e `umid_max_avg`, e não como a pesquisa anotou.
- A conexão caiu durante a cópia do servidor. A cópia foi refeita em um arquivo só.
- A existência do `.env` no servidor não foi verificada à parte, porque uma trava de segurança impede tocar nele. O coletor funcionou com a chave.

## Limite conhecido
- O endpoint não diz quantos dias entraram em cada semana. A comparação com o diário cobre 3 municípios, de 2025 em diante.
