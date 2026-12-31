---
phase: 03-modelos-com-intervalo-de-incerteza
plan: 07
subsystem: teste-real
tags: [mini-pc, agendamento, ensaio]

requires:
  - phase: 03-modelos-com-intervalo-de-incerteza (plano 06)
    provides: escolha de 2026-27 travada
provides:
  - previsão semanal do modelo agendada no mini PC
affects: [03-08, 03-09, 04]

key-files:
  created: []
  modified: []

key-decisions:
  - "A usuária autorizou a instalação em 2026-12-30, antes de a escolha ficar pronta, com a condição de respeitar os horários reservados"

requirements-completed: []

completed: 2026-12-31
---

# Fase 3 Plano 07: modelo agendado no mini PC

**O modelo escolhido para 2026-27 vai prever toda terça às 19h, com segunda tentativa às 21h. A primeira previsão real é esperada em 2027-01-05.**

- A escolha foi conferida antes da instalação, sem abrir nota nem ver qual modelo ganhou.
- A autorização veio em 2026-12-30. A instalação rodou na madrugada de quinta, 2026-12-31, fora dos horários reservados à coleta e às conferências.
- O ensaio, feito pelo próprio agendador do servidor, saiu com código 0 em cerca de 12 minutos (o limite é de 45) e não gravou previsão.
- As unidades e o código das referências são os mesmos de antes. A rotina de backup não foi alterada.
- Terça sem previsão do modelo é lacuna e não se refaz.

## Pendente

- Ver o primeiro arquivo do modelo em 2027-01-05, depois das 19h.
- Os arquivos do modelo ainda não têm backup automático. Isso é o plano 08, depois da conferência de 2027-01-06.

## Desvio do plano

A autorização da Task 2 foi pedida antes de a disputa terminar, para não perder tempo esperando resposta. A condição (escolha pronta e horário livre) foi conferida pelo script na hora de instalar.
