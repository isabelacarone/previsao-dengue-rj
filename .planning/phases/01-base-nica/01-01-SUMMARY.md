---
phase: 01-base-nica
plan: 01
subsystem: dados
tags: [uv, duckdb, pytest, infodengue]
requires: []
provides:
  - "Ambiente travado com uv.lock"
  - "Calendário epidemiológico e temporadas"
  - "Regra de seguir ou parar, commitada antes do download"
  - "Histórico datado de dengue dos 92 municípios"
affects: [01-02, 01-04, 01-05, fase 2]
tech-stack:
  added: [duckdb 2.0.1, pytest 9.2.0]
  patterns: ["pasta sem manifesto.json é download incompleto"]
key-files:
  created: [pyproject.toml, uv.lock, previsao/calendario.py, previsao/regra.py, tests/test_calendario.py, tests/test_regra.py, tests/test_historico.py]
  modified: [baixar.py, .gitignore]
key-decisions:
  - "A usuária aprovou a execução em 2026-12-28 (\"Pode executar\"), depois de ver a lista com duckdb 2.0.1 e pytest 9.2.0"
requirements-completed: [DADOS-01]
completed: 2026-12-28
---

# Fase 1, plano 01: ambiente, regra e histórico

**O histórico de dengue dos 92 municípios está em disco, com manifesto, e a regra de D-01 foi para o Git antes dele.**

## Commits
- `4fc10d8`: ambiente, calendário e regra
- `29341f3`: modo `historico` do `baixar.py`

## Verificação
- Testes de calendário, regra e histórico passaram, sem rede.
- A soma dos arquivos do manifesto com as falhas é 92, sem nenhuma falha.
- O modo `semanal` continua com 184 pedidos, conferido em teste. O servidor não foi alterado.

## Desvios
- O código do `duckdb` para Python está em `duckdb/duckdb-python`, e não em `duckdb/duckdb`, como o plano dizia. É a mesma organização oficial, e o pacote foi aceito.
- O final do `baixar.py` virou a função `executar`, para os testes cobrirem a criação da pasta e do manifesto.
