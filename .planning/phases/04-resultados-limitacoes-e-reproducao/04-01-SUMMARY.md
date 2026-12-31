---
phase: 04-resultados-limitacoes-e-reproducao
plan: 01
subsystem: resultados
tags: [tabelas, veredito, faixas, teste-real]

requires:
  - phase: 02 e 03
    provides: formato das notas, de modelos.csv, de selecao.json e das previsões gravadas
provides:
  - resultados/tabelas.py, com a resposta por horizonte, os municípios, as faixas e o teste real
affects: [04-02, 04-04]

tech-stack:
  added: []
  patterns: ["código novo fora de previsao/, que é vigiada", "as funções devolvem linhas e texto; quem grava é o plano 02"]

key-files:
  created:
    - resultados/__init__.py
    - resultados/tabelas.py
    - tests/test_resultados.py
  modified: []

key-decisions:
  - "Só o teste real grava arquivo nesta etapa (tempo-real-modelo.csv); as demais saídas são devolvidas para o plano 02 gravar"
  - "Cópia da verdade ausente no teste real para a execução, em vez de descartar o caso em silêncio"

requirements-completed: []

completed: 2026-12-31
---

# Fase 4 Plano 01: tabelas finais

**A régua de D-01 e D-02 está em código e commitada antes de qualquer resultado dos modelos ser aberto. Testes só com números inventados.**

## Commits

| Tarefa | Commit |
|---|---|
| 1. Resposta por horizonte | 4cbe425 |
| 2. Municípios e faixas | 45484e5 |
| 3. Teste real | f74ecfc |

`pytest -q tests/test_resultados.py`: 20 passaram. Os arquivos vigiados são iguais aos de `1fac28e`.

## Funções de `resultados.tabelas`, para o plano 02

`dados`, `raiz` e `conferir` (ou `hoje`) são trocáveis no teste.

### `principal(dados, raiz, conferir=None)`
Devolve `{"linhas", "respostas"}`.

- `linhas`: uma por temporada e horizonte, colunas `COLUNAS_PRINCIPAL`: `temporada`, `h`, `modelo`; para cada capital `c` (`com`, `sem`) e métrica `m` (`wis_log`, `wis`, `rel_log`, `rel`), `m_c` (modelo), `m_c_ref` (melhor referência) e `m_c_ref_nome`; `cobre90_com`, `cobre90_sem` (fração).
- `respostas`: uma por horizonte, com `h`, `veredito` (`ganhou`, `inconclusivo`, `não ganhou`), `vitorias`, `temporadas`, `intervalo` (`sim`, `só em N de M temporadas`, `não`).

`texto_principal(resposta)` devolve as quatro frases, a explicação de D-02 e duas tabelas (com e sem a capital).

### `por_municipio(dados, raiz, conferir=None)`
Devolve `{"municipios", "faixas", "texto_municipios", "texto_faixas"}`.

- `municipios` (`municipios.csv`), colunas `COLUNAS_MUNICIPIOS`: `geocodigo`, `municipio`, `temporada`, `h`, `populacao`, `zeradas` (fração), `faixa_populacao`, `faixa_zeros`, `n` (notas do modelo, somando as sementes), `wis_log_q` e `wis_q` para `q` em `modelo` e nas três referências, `cobre50` e `cobre90` do modelo. A linha `todos` tem `temporada` e `h` iguais a `todos`.
- `faixas` (`faixas.csv`), colunas `COLUNAS_FAIXAS`: `tipo` (`populacao`, `zeros`), `faixa`, `temporada`, `municipios`, `wis_log`, `wis`, `referencia`, `wis_log_referencia`, `wis_referencia`, `cobre90`, `veredito`. Faixa vazia vem com `veredito` = `nenhum município` e sem as colunas de erro (usar `restval=""` no `DictWriter`). A maior faixa de população aparece também `sem a capital`.
- `texto_municipios` é o `municipios.md`. `texto_faixas` traz as tabelas, "Onde o modelo vai mal" e a prova das datas (`prova_das_faixas`).

### `teste_real(dados, raiz, copias=None, previsoes_modelo=None, hoje=None, previsoes_referencias=None)`
Devolve `{"notas", "texto"}` e grava `dados/derivados/resultados/tempo-real-modelo.csv`, com as colunas de `avaliar.COLUNAS_REAL` e o nome do modelo em `referencia`. O texto é a seção "Teste real".

Ela lê `dados/derivados/avaliacao/tempo-real.csv`, então `previsao.avaliar tempo-real` roda antes.

**Para o plano 02:** o plano só prevê `--previsoes-modelo`. No 04-04, as previsões das referências também vão para uma pasta nova, e sem passá-la em `previsoes_referencias` a contagem delas e as terças sem previsão saem da pasta padrão. Vale expor uma opção para isso.

## Desvios do plano

- Teste e código de cada tarefa foram no mesmo commit (um commit por tarefa), sem commit `test(...)` separado nem passo vermelho registrado.
- Acrescentado em `teste_real` o parâmetro `previsoes_referencias`.
- Acrescentadas duas conferências em `por_municipio`: o modelo e as referências têm os mesmos casos em cada município, e o número de sementes somadas é o de `modelos.csv`.
- A frase sobre o passado otimista diz "nas versões com tratamento", porque o escolhido pode não tratar o atraso.

## O que não foi conferido

- Nada rodou com dado real. O formato das entradas vem do código, e as entradas dos testes são montadas à mão.
- `experimento.conferir` foi trocado nos testes; a chamada de verdade não rodou daqui.
- Tempo e memória de `por_municipio` sobre as tabelas de notas inteiras não foram medidos.
- Os textos gerados não foram lidos como página renderizada nem passaram pela skill `humanizador-ptbr`, que não estava disponível nesta execução.
- A suíte inteira não rodou, só `tests/test_resultados.py`.
