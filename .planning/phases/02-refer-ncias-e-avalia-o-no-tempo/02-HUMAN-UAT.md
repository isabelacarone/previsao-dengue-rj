---
status: partial
phase: 02-refer-ncias-e-avalia-o-no-tempo
source: [02-VERIFICATION.md]
started: 2026-12-29T22:00:00Z
updated: 2026-12-29T22:00:00Z
---

## Current Test

[aguardando a primeira terça do teste real, 2027-01-05]

## Tests

### 1. Primeiro arquivo da previsão semanal (2027-01-05, das 14h às 18h)
expected: o CSV da terça e o `.json` ao lado existem, e `prever --conferir` confirma o sha256
result: [pending]

### 2. Coleta do clima com o código novo (2027-01-05, a partir das 15h)
expected: uma pasta datada nova com manifesto, o que prova a chave e a rede
result: [pending]

### 3. Backup da previsão gravada (2027-01-06, depois da rotina diária)
expected: o CSV e o `.json` da terça estão no backup
result: [pending]

### 4. Segundo arquivo, com o primeiro inalterado (2027-01-12)
expected: há um arquivo novo, e o sha256 do primeiro é o mesmo de 2027-01-05
result: [pending]

### 5. Primeira nota do teste real (a partir de 2027-03-23)
expected: `avaliar tempo-real` dá nota à primeira semana-alvo, 10 semanas depois dela
result: [pending]

## Summary

total: 5
passed: 0
issues: 0
pending: 5
skipped: 0
blocked: 0

## Gaps
