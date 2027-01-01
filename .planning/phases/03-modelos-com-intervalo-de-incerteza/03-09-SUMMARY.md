---
phase: 03-modelos-com-intervalo-de-incerteza
plan: 09
subsystem: modelos
tags: [lote, conferencia, revisao, correcao]

requires:
  - phase: 03-modelos-com-intervalo-de-incerteza (plano 06)
    provides: regras congeladas e lote iniciado
  - phase: 03-modelos-com-intervalo-de-incerteza (plano 07)
    provides: modelo agendado no mini PC
provides:
  - resultado dos modelos contra as referências, conferido e lido pela usuária
affects: [04]

key-files:
  created: []
  modified: [previsao/modelo_arima.py, tests/test_modelos.py, correcoes.toml]

key-decisions:
  - "A usuária autorizou corrigir o defeito do AutoARIMA e refazer o lote inteiro em 2026-12-31"
  - "A usuária aprovou o resultado em 2027-01-01, sem pedir mudança"

requirements-completed: [MODEL-01, MODEL-02, MODEL-03, MODEL-04, MODEL-05, MODEL-06, MODEL-07]

completed: 2027-01-01
---

# Fase 3 Plano 09: fim do lote e leitura do resultado

**O lote terminou, os cinco critérios da fase foram conferidos e a usuária leu e aprovou o resultado.**

As tabelas ficam em `dados/derivados/modelos/`, fora do Git. Nenhum resultado aparece aqui.

- `previsao.experimento conferir` saiu com código 0, e outra doença é recusada com código 6.
- Quantis brutos e calibrados sem valor negativo nem cruzamento, em todas as linhas.
- Cada temporada foi escolhida só com as três anteriores, e nenhum erro usado na calibração passa do limite da data.
- As tabelas de atraso (três cenários) e de clima existem, com um veredito por modelo.
- As referências têm o mesmo sha256 de antes do lote. Nada de `dados/` está no Git.

## Desvio do plano: defeito achado na primeira rodada

- **O que era:** no cenário lento, a última semana ainda está vazia. O ajuste do AutoARIMA com Fourier ou clima dava erro, e os 92 municípios caíam na reserva em todas as datas. Sem variáveis externas não havia erro, mas a forma escolhida mudava em silêncio.
- **Por que passou:** a conferência mecânica não olhava quantos municípios estavam na reserva. Quem mostrou foi a leitura do relatório, antes de o resultado chegar à usuária.
- **Alcance:** só o AutoARIMA no cenário lento. A disputa e os vereditos usam só o central.
- **Correção:** commit `f5f3b15`, com teste que falhava antes, registrado em `correcoes.toml`. A suíte inteira passou (533 testes).
- **Rodada refeita:** a escolha saiu idêntica, e só as 45 unidades atingidas mudaram; as outras 538 são iguais, byte a byte. Nenhum município caiu na reserva. As saídas antigas estão em `dados/derivados/modelos/anterior-<commit>/`.
- **Mini PC:** nada a mudar, porque a escolha de 2026-27 é a mesma.

## Para a revisão de fim de fase

Correção em arquivo vigiado continua caindo em D-08: registro em `correcoes.toml`, saídas antigas preservadas e rodada refeita.

## Pendente

- Primeira previsão real do modelo, em 2027-01-05 depois das 19h.
- Plano 03-08, o backup, depois da conferência de 2027-01-06.
