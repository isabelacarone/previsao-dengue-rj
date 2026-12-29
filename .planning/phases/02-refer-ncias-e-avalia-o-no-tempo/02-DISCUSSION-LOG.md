# Phase 2: Referências e avaliação no tempo - Discussion Log

> **Só para consulta.** Planejamento, pesquisa e execução usam o `02-CONTEXT.md`. Aqui ficam as alternativas consideradas.

**Date:** 2026-12-29
**Phase:** 02-Referências e avaliação no tempo
**Areas discussed:** alvo, atraso simulado, horizonte, métricas e faixas, teste real, clima

As oito perguntas foram enviadas de uma vez, cada uma com uma recomendação. A mensagem oferecia responder "ok em tudo" ou só o que mudasse. A usuária respondeu "ok, prossiga", registrado como aceite de todas as recomendações e dos padrões listados.

| # | Pergunta | Escolhida | Alternativa |
|---|----------|-----------|-------------|
| 1 | O que prever | Notificados (`casos`) | Prováveis (`casprov`) |
| 2 | Cenário do número principal | Curva central, com as outras ao lado | Curva lenta |
| 3 | Quando o atraso real for medido | Manter as curvas e publicar a medida à parte | Trocar as curvas e recalcular, com registro |
| 4 | "1 semana à frente" | Semana em andamento na terça | Primeira semana ainda não iniciada |
| 5 | Escala do resumo dos 92 | Log, com casos ao lado, com e sem a capital | Casos |
| 6 | Faixas de população e de semanas zeradas | Quatro de cada, como propostas | Juntar as duas faixas de população maiores |
| 7 | Onde roda a previsão real | Mini PC, depois da coleta de terça | Computador de trabalho |
| 8 | Cópia semanal do clima | Começar nesta fase | Começar na fase 3 |

## Padrões informados e aceitos

- A média histórica usa todas as temporadas anteriores à data da previsão
- A SE 53 é comparada com a SE 52 do ano anterior
- "Última semana" é o denominador do WIS relativo
- No teste real, a nota sai 10 semanas depois, prazo provisório

## Claude's Discretion

Valores das curvas, sementes, geração dos quantis, limites exatos das faixas e organização do código. Lista completa no `02-CONTEXT.md`.

## Deferred Ideas

- Refazer o passado com o atraso medido nas cópias
