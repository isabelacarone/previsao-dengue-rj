---
phase: 03-modelos-com-intervalo-de-incerteza
plan: 06
subsystem: modelos
tags: [congelamento, revisao, piloto, lote]

requires:
  - phase: 03-modelos-com-intervalo-de-incerteza (planos 01 a 05)
    provides: modelos, calibração, disputa, relatório e previsão real
provides:
  - regras congeladas em modelos.toml, commit 1785d04
  - revisão do código anterior a qualquer resultado (03-REVIEW-PRE.md)
  - lote em andamento no notebook
affects: [03-07, 03-08, 03-09, 04]

key-files:
  created:
    - .planning/phases/03-modelos-com-intervalo-de-incerteza/03-REVIEW-PRE.md
  modified:
    - modelos.toml
    - previsao/calibrar.py
    - previsao/unidades.py
    - previsao/experimento.py
    - previsao/relatorio_modelos.py
    - previsao/prever_modelo.py
    - previsao/protocolo.py
    - previsao/populacao.py

key-decisions:
  - "Reajuste do LightGBM a cada 8 semanas: a projeção ficou abaixo do limite de 24 h"
  - "A usuária autorizou em 2026-12-30 começar o lote sem nova pergunta se a projeção coubesse até 2027-01-03"

requirements-completed: []

completed: 2026-12-30
---

# Fase 3 Plano 06: revisão, congelamento e início do lote

**As regras foram congeladas em `1785d049831edf1ab79852e6777e16265259500f`, antes de qualquer erro de modelo, e o lote está rodando no notebook desde 2026-12-30 18:40.**

## Revisão (Task 1)

- Primeira passada: nenhum crítico, 6 avisos e 6 informações. Segunda passada: nenhum crítico, nenhum aviso e 3 informações.
- Correções em commits próprios: `10d55b3`, `1abe08b`, `4340375`, `82cab74`, `588d746`, `ae9e6d4`, `4b375e2`, `4274029` e `ca729ca`. Detalhes em `03-REVIEW-PRE.md`.
- Nenhum valor numérico de `modelos.toml` mudou com a revisão.

## Igualdade, piloto e congelamento (Task 2)

- As quatro saídas das referências, refeitas com o código novo, têm o mesmo sha256 de antes da fase.
- Suíte inteira: 476 testes, nenhum pulado. Depois dela só mudou a conta do piloto (abaixo), e aí rodaram os 105 testes de `test_experimento.py` e `test_protocolo.py`.
- **Defeito que a revisão não pegou:** o piloto dividia o tempo duas vezes pelo número de processos, e a projeção saía seis vezes menor. O teste tinha a mesma conta errada. Corrigido em `b922830`, antes do congelamento ("não divide o tempo do piloto duas vezes"). Só a projeção era afetada.
- Tempo medido, com 6 processos: 972 s para 6 unidades do LightGBM maior e 458 s para 6 do AutoARIMA, em 2025-26.
- Projeção: 17 a 19 h com a mesma configuração nas três temporadas (524 unidades) e até 23 h se ela mudar a cada temporada (642 unidades). A escolha para 2026-27 fica pronta em cerca de 9,7 h, perto das 4h30 de 2026-12-31.

## Lote (Task 3)

- Iniciado com `Start-Process`, janela oculta. A primeira unidade foi gravada depois de 388 s.
- Retomar: `uv run --locked --group modelos python -m previsao.experimento lote`, com `UV_PROJECT_ENVIRONMENT=.venv`. Se ainda estiver rodando, sai com código 7 sem estragar nada.
- Conferir: o mesmo comando com `conferir` ou `conferir --disputa`.

Enquanto ele roda:

- não editar arquivo de `VIGIADOS_MODELOS`; commit de documento pode;
- não fazer `amend` nem rebase;
- não trazer coleta nova de população para `dados/brutos`.

## Desvios do plano

1. O checkpoint da Task 3 foi resolvido pela autorização que a usuária deu antes, condicionada à projeção. A condição foi conferida com o tempo medido.
2. A revisão levou a `prever_modelo` registrar em `tentativas.jsonl` a terça sem modelo congelado. O plano 05 dizia que nada era gravado.
3. O piloto mede 2025-26, a temporada com mais histórico, e não 2020-21. Ele não calcula erro nem mostra previsão.

## Depois do congelamento

A revisão de fim de fase, e qualquer correção dela em arquivo vigiado, caem em D-08: registro em `correcoes.toml` e rodada refeita.
