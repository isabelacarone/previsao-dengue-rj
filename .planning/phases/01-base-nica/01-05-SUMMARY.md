---
phase: 01-base-nica
plan: 05
subsystem: dados
tags: [sinan, inmet, conferencia, licenca]
requires:
  - phase: 01-base-nica
    provides: "Base única (01-04)"
provides:
  - "Comparação dos casos com o SINAN em 3 municípios, 2024 e 2025"
  - "Comparação do clima com a estação do INMET mais próxima"
  - "Situação dos pedidos de licença registrada"
affects: [fase 2, fase 3, fase 4]
key-files:
  created: [previsao/baixar_grande.py, previsao/conferir_sinan.py, previsao/conferir_inmet.py, tests/test_conferir.py]
  modified: [.planning/phases/01-base-nica/01-LICENCA.md]
key-decisions:
  - "A usuária respondeu \"Diferenças ok\" em 2026-12-28. Nenhuma diferença pediu ação"
requirements-completed: [DADOS-06, DADOS-07]
completed: 2026-12-28
---

# Fase 1, plano 05: conferência e revisão

**Os casos e o clima da base foram comparados com as fontes oficiais, e a usuária aceitou as diferenças.**

## Commits
- `07c633a`: comparação com o SINAN
- `5fe640f` e `d9d98c8`: comparação com o INMET

## O que se aprendeu
- Os arquivos públicos do SINAN não trazem os casos descartados. Eles servem para conferir os prováveis (`casprov`), mas não os notificados (`casos`), que são o alvo do projeto.
- A combinação que mais se aproxima do InfoDengue é a data dos primeiros sintomas no município que notificou. É indício, sem confirmação da equipe.
- A temperatura acompanha bem as estações. A chuva acompanha menos, e a máxima da base fica abaixo da medida.

## Para a fase 2
- Rever a escolha do alvo, entre `casos` e `casprov`, antes do primeiro cálculo de erro. A base só tem `casos`; `casprov` está no histórico bruto.

## Desvios
- A busca de estação inclui os estados vizinhos, porque Natividade fica perto da divisa e D-10 pede a estação mais próxima.
- O arquivo do SINAN de 2023 não estava no plano e não foi baixado. A primeira semana de 2024 pode sair menor no SINAN.

## Licença
- Os pedidos não foram enviados até o fechamento da fase, pelo que se sabe. A usuária não informou envio. Sem resposta, nada de dados ou resultados é publicado.
