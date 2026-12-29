---
phase: 02-refer-ncias-e-avalia-o-no-tempo
plan: 05
subsystem: infra
tags: [systemd, git-bundle, previsao-semanal, clima, backup]

requires:
  - phase: 02-refer-ncias-e-avalia-o-no-tempo (planos 02 e 04)
    provides: coleta semanal do clima e previsao.prever
provides:
  - previsão semanal agendada no mini PC, separada da coleta de casos
  - coleta semanal do clima agendada em unidade própria
affects: [02-07, teste real]

key-files:
  created: []
  modified:
    - dados/notas-locais.md

key-decisions:
  - "O clima roda da pasta antiga do projeto, que já encontra a chave; o código dele foi atualizado lá (decisão da usuária)"
  - "A previsão roda de um clone novo, lendo os dados da pasta antiga"
  - "O código instalado é o do commit validado do 02-04, e não o HEAD do PC na hora da instalação"

requirements-completed: []

completed: 2026-12-29
---

# Phase 2 Plan 05: Instalação no mini PC Summary

**A previsão semanal e a coleta do clima estão agendadas no mini PC. A previsão foi ensaiada pelo agendador; a chave e a rede do clima ainda não foram provadas com o código novo.**

## Agendado

| O quê | Quando | Primeira vez esperada |
|---|---|---|
| Previsão | terça, 14h e 18h, sem recuperar execução perdida | 2027-01-05 |
| Clima | terça, 15h, e quarta, 9h | 2027-01-05 |

Antes dessas datas, os disparos não gravam previsão nem pasta de clima. A coleta de casos continua no mesmo agendamento, sem edição na unidade.

## Conferência pedida

Em **2027-01-05, entre 14h e 18h**, conferir se a previsão foi gravada. Se faltar, ver o log, resolver e disparar a unidade no mesmo dia. Depois de terça não se refaz. Os comandos, os detalhes da instalação e o rollback estão em `dados/notas-locais.md`.

## Task Commits

As duas tarefas só mudam o servidor e arquivos fora do Git, então não há commit de código. Este resumo é o único commit do plano. STATE.md, ROADMAP.md e REQUIREMENTS.md ficaram para o orquestrador.

## Deviations from Plan

1. **Clima pela pasta antiga (decisão da usuária).** O plano previa links dentro do clone. Em vez disso, o coletor foi atualizado na pasta antiga, com cópia datada, e nenhum arquivo de chave foi tocado.
2. **Bundle de um commit fixo.** O plano 02-06 rodava na mesma árvore, então o bundle saiu do commit validado do 02-04.
3. **Ensaio do clima sem o plano B.** O coletor respondeu "completo" sem pedir páginas, porque a coleta existente já alcança a semana anterior. A cópia temporária com link para a chave não foi feita.
4. **Unidade real disparada numa terça.** O plano pedia esse disparo só fora de terça. Como a data é anterior à primeira terça do teste, ela saiu com o código esperado e não criou arquivo.

## Verificação

O comando de verificação do plano passa em tudo, menos na contagem de páginas do clima, que ficou em zero. O critério correspondente não foi atendido.

## Não verificado

- Chave, rede e abertura de pasta nova do clima no servidor, até a coleta de 2027-01-05.
- O modo real da previsão gravando um arquivo.
- A cópia de uma previsão real pela rotina diária de backup.
- O disparo pelos timers nos horários marcados; os ensaios iniciaram as unidades à mão.

AVAL-07 não foi marcado como concluído: só fecha depois da primeira terça (02-07).

## Self-Check: PASSED

Conferidos no servidor as unidades novas habilitadas, o commit instalado e a definição da coleta sem mudança; no PC, as notas fora do Git.

---
*Phase: 02-refer-ncias-e-avalia-o-no-tempo*
*Completed: 2026-12-29*
