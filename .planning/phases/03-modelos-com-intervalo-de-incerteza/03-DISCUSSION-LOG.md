# Phase 3: Modelos com intervalo de incerteza - Discussion Log

> **Só para consulta.** Planejamento, pesquisa e execução usam o `03-CONTEXT.md`. Aqui ficam as alternativas consideradas.

**Date:** 2026-12-29
**Phase:** 03-Modelos com intervalo de incerteza
**Areas discussed:** modelo escolhido, atraso, escolha de parâmetros, critério de ajuda, uso do teste, simulações, teste real

As sete perguntas foram enviadas de uma vez. A usuária aceitou a recomendação em cinco e pediu mais debate na 1 e na 2, com interesse na opção B. Uma opção C foi proposta em cada uma, e ela escolheu as duas.

| # | Pergunta | Escolhida | Alternativas |
|---|----------|-----------|--------------|
| 1 | Qual resultado conta como "o modelo" | C: disputa nas temporadas anteriores, e o vencedor vai ao teste | A: LightGBM fixo; B: o melhor dos dois no teste |
| 2 | O que o modelo sabe do atraso | C: supõe a curva central; a curva certa sai ao lado, como limite otimista | A: só a central; B: a curva de cada cenário |
| 3 | Temporadas para a escolha | A: refazer a cada teste, com as três anteriores | B: escolher uma vez, com dados até 2022-23 |
| 4 | Quando dizer que "ajuda" | A: queda do erro nas três temporadas | B: queda na soma das três |
| 5 | Se o modelo perder | A: o primeiro resultado vale | B: uma rodada de ajustes declarada |
| 6 | Repetições | A: 10 sorteios no principal e 3 no restante | B: 10 em tudo |
| 7 | Modelo na previsão semanal | A: sim, quando congelado, em arquivo separado | B: só as referências |

## Notas

- Na 1, a recomendação inicial era A e mudou para C depois do interesse da usuária na B.
- Com a 1C, as respostas 6 e 7 passaram a valer para o modelo escolhido, e não só para o LightGBM. Isso foi dito a ela antes da confirmação.
- Na 6, ela pediu explicação sobre árvores e sobre a escolha do modelo. Depois da resposta, confirmou que bastou.
- Os padrões listados na primeira mensagem não receberam objeção e estão em D-12 a D-17.

## Claude's Discretion

Atributos, parâmetros, reajuste, método do tratamento do atraso, calibração e escolha das 3 sementes. Lista completa no `03-CONTEXT.md`.

## Deferred Ideas

Nenhuma.
