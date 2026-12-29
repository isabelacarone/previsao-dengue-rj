# Project Research Summary
**Project:** Previsão de dengue no Rio de Janeiro
**Domain:** previsão probabilística semanal de dengue, 92 municípios do RJ, 1 a 4 semanas à frente
**Researched:** 2026-12-28
**Confidence:** MEDIUM

Marcação: **[V]** verificado em fonte por um dos pesquisadores; **[T]** testado ou calculado por eles; **[L]** medido pelo projeto; **[S]** suposição ou recomendação; **[R]** resolução proposta nesta síntese, ainda sem teste. As fontes não foram reabertas na síntese.

## Executive Summary
O projeto é um backtest publicado como portfólio: o que ele entrega é a confiança no método, e o modelo é uma parte disso. Os hubs de previsão (FluSight, hubverse, desafio Infodengue-Mosqlimate) trabalham com previsões em quantis, WIS, referência simples e separação entre teste retrospectivo e prospectivo [V].

A recomendação é guardar os casos com a data da versão, passar todo acesso por uma única função `ver_em(t)` e pontuar as referências antes de treinar qualquer modelo. Depois entra um LightGBM global em quantis. As temporadas vão da SE 41 à SE 40 [V], e o teste cobre 2023-24, 2024-25 e 2025-26.

O maior risco é o vazamento por contagens revisadas: a API só devolve a versão atual [L], e o atraso de hoje no RJ não foi medido. A simulação do passado depende de premissa, por isso o resultado precisa sair com cenários e sensibilidade. Outros dois pontos podem parar o projeto: o histórico de 91 municípios não foi verificado, e nenhuma licença foi encontrada para as APIs. **Baixar o histórico completo e pedir a licença são as duas primeiras ações.**

## Key Findings
### Recommended Stack
Detalhes em `STACK.md`. As versões foram conferidas no PyPI [V], mas nada foi instalado em conjunto; a prova é o primeiro `uv lock`.

**Core technologies:**
- Python 3.14 e uv 0.14.0: ambiente travado. Definir `UV_PROJECT_ENVIRONMENT=.venv` antes de qualquer `uv`, senão ele altera o ambiente de outro projeto
- DuckDB 2.0.1: monta a base; a escolha é por conveniência, não por volume
- pandas 2.3.3: **não usar 3.x**, porque StatsForecast 2.1.1 exige `<3.0.0` [V]
- LightGBM 4.7.0: modelo global com `objective="quantile"`, em CPU
- StatsForecast 2.1.1: só para o comparador AutoARIMA
- WIS em NumPy, conferido contra scoringrules 0.12.0 nos testes; pytest desde a fase 1
### Expected Features
**Must have (table stakes):**
- Alvo, temporada, faixas, métrica principal e critério de sucesso escritos antes de modelar
- Três referências em quantis: última semana, mesma semana do ano anterior e média histórica
- Origem móvel em 3 temporadas; WIS, WIS relativo, cobertura e largura do intervalo
- Erro por horizonte, temporada, município e faixa de população, com os 92 na tabela
- Rótulo "retrospectivo" ou "prospectivo" em todo resultado, limitações e comando único

**Should have (competitive):**
- Teste real com cópias datadas, com a previsão gravada antes de o valor sair
- Atraso simulado com sensibilidade; ablação com e sem clima
- Mapa ou tabela de onde a previsão não ajuda; derrota publicada no início dos resultados

**Defer (v2+):**
- Alerta "acima do esperado", rede neural, combinação de modelos, painel e chikungunya
- Para v1.x: teste real ampliado (sugestão: 12 semanas ou mais [S]) e atraso refeito com o valor medido
### Architecture Approach
Passado e teste real usam o mesmo código; só muda o conteúdo do arquivo de versões. O desenho segue o `epi_archive`, do grupo Delphi [V].

**Major components:**
1. `baixar.py`: única parte com rede; falta o histórico longo e o clima dos 92
2. `arquivo.py` e `atraso.py`: versões reais e simuladas, com corte por `ver_em(t)`
3. `atributos.py`, `modelos.py` e `backtest.py`: mesma interface para referências e modelos
4. `metricas.py` e `relatorio.py`: leem só previsões gravadas e a verdade congelada
### Critical Pitfalls
1. **Contagens revisadas:** `ver_em(t)` para todos, inclusive as referências; teste que altera o futuro e exige previsão idêntica, com controle positivo
2. **Colunas derivadas (`casos_est`, `Rt`, `nivel`):** lista de permissão com data, SE, geocódigo e `casos`
3. **Atraso inventado:** várias curvas fixadas antes de ver o erro, várias sementes e sensibilidade publicada
4. **Ajuste olhando o teste:** protocolo em arquivo versionado no Git antes da primeira rodada
5. **Média dominada pela capital ou por 2024:** duas escalas, faixas, resultado sem a capital e nota por temporada

## Contradições entre os arquivos
| # | Tema | O que cada arquivo diz | Resolução recomendada [R] |
|---|------|------------------------|---------------------------|
| 1 | Tamanho do atraso | ARCHITECTURE usa só Bastos (2011-12): menos de 50% em 1 semana, menos de 75% em 4, no máximo 90% em 9. PITFALLS soma Mizzi et al. (arXiv 2112.12101): cerca de 25% em 1, menos de 50% em 2, 95% em 9 semanas em média [V] | Não escolher um número. Curvas rápida, central e lenta dentro dessas faixas, como premissa. Tudo é da cidade do Rio, de 2011 a 2016 |
| 2 | Cenários e sorteio | ARCHITECTURE: sem atraso, base e pessimista, com multinomial. PITFALLS: revisado e três curvas, com beta-binomial | Quatro cenários: revisado e três curvas. Manter o triângulo acumulado, que nunca decresce, e pôr a variação extra nas proporções de cada semana (Dirichlet-multinomial) |
| 3 | Quando medir o atraso | PITFALLS: com 2 cópias ou mais. ARCHITECTURE: umas 10 | Estimativa exploratória a partir de 2; trocar a premissa só com umas 10 |
| 4 | Alvo | FEATURES deixa `casos` ou `casprov` em aberto (valores bem diferentes na semana consultada no Rio [V]). PITFALLS exclui `casprov`; os demais supõem `casos` | `casos`, com a diferença declarada. Medir `casprov` na fase 1, sem usá-lo como atributo |
| 5 | Escala do alvo no treino | STACK: `log1p(casos)`. ARCHITECTURE: incidência ou log. PITFALLS: log ou contagem com offset, e variação sobre o nível recente | `log1p(casos)`, com população como atributo. Variação sobre o nível recente é a alternativa, decidida só nas temporadas de ajuste |
| 6 | Escala da métrica | STACK avalia em casos. FEATURES põe o log como P2 e pede escolher a principal. PITFALLS quer as duas desde o início | Calcular as duas na fase 2. Log(x+1) no resumo dos 92, casos sempre ao lado e por faixa |
| 7 | WIS relativo | ARCHITECTURE: por município. FEATURES e PITFALLS: somar antes de dividir | Razão das somas por faixa. Por município, diferença absoluta e contagem de vitórias |
| 8 | Quantis | STACK e FEATURES: 9. ARCHITECTURE: 7 | Os 9 do desafio. A conta de ARCHITECTURE sobe de 273 para 351 ajustes por cenário (39 × 9) |
| 9 | Comparadores | FEATURES e ARCHITECTURE: três referências. STACK acrescenta AutoARIMA. PITFALLS acrescenta "sempre zero" | Três obrigatórias, com "última semana" no denominador; "sempre zero" como diagnóstico. AutoARIMA na fase 3, após medir o tempo em 3 municípios |
| 10 | Temporadas | FEATURES e ARCHITECTURE: teste em três, de 2023-24 a 2025-26. PITFALLS: quatro, a partir de 2022-23, com ajuste em 2018-19 a 2021-22 | Teste nas três; 2022-23 entra no ajuste. Depende do histórico |
| 11 | Ordem do atraso | ARCHITECTURE: junto das referências. PITFALLS: na fase dos modelos, embora exija referências com a mesma visão atrasada | Fase 2, senão a comparação teria de ser refeita |
| 12 | Início do teste real | ARCHITECTURE: logo após as referências. FEATURES: com modelo congelado, no fim | Referências começam no fim da fase 2. O LightGBM entra ao ser congelado com tag; comparar só semanas em comum |
| 13 | Horizonte | PITFALLS deixa a origem em aberto. ARCHITECTURE conta do sábado da última semana completa | Adotar ARCHITECTURE (`reference_date`). Conferir com a cópia de 2026-12-29 |
| 14 | Reajuste | STACK: horizonte como variável. ARCHITECTURE: a cada 4 semanas. PITFALLS calcula 7.488 ajustes se tudo for separado | Horizonte como variável e reajuste a cada 4 semanas; medir uma origem antes |
| 15 | Calibração conformal | STACK a trata como parte do método. FEATURES a deixa para v1.x, se a cobertura falhar | Condicional na fase 3, com critério fixado nas temporadas de ajuste. Publicar antes e depois |
| 16 | Formato e comando | STACK: DuckDB, Parquet e `pipeline.py`. ARCHITECTURE: pandas, CSV e `python -m previsao tudo` | Parquet nos derivados, CSV nas previsões reais e `uv run --locked python -m previsao tudo` |
| 17 | Versão do pandas | `ver_em` foi testada no 3.0.5 (ARCHITECTURE); STACK fixa 2.3.3 | Manter 2.3.3 e refazer o teste |
| 18 | População | PROJECT e ARCHITECTURE citam `pop`. PITFALLS a deixa fora da lista de permissão e indica o IBGE, sem 2007, 2010, 2022 e 2023 na tabela 6579 [V] | IBGE e Censo, sempre com a última população publicada até a origem. `pop` só para conferência |
| 19 | Nome do clima | PROJECT diz ERA5. PITFALLS achou ERA5-Land na documentação do Mosqlimate [V] | Corrigir para ERA5-Land após conferir a página original |

**Sem conflito real:** a folga do clima. Com origem na terça, os 7 dias de ARCHITECTURE e a "origem menos 1 semana" de PITFALLS deixam a mesma última semana completa. Para a SE 53, vale a regra de PITFALLS: comparar com a SE 52 e declarar.

## Implications for Roadmap
### Phase 1: Base, histórico e corte por versão
**Rationale:** decide se o projeto continua; sem histórico não há 3 temporadas. O download cedo também define a partir de quando o teste real tem passado para treinar.
**Delivers:** histórico longo dos 92 datado e com hash, arquivo de versões, `ver_em(t)` testada, calendário SE 41-40, população, relatório de zeros e ausências, pedido de licença enviado. O clima baixa em paralelo.
**Addresses:** base única, confirmação das 3 temporadas, definição do alvo.
**Avoids:** pitfalls 1 e 2, semana 53, semana ausente tratada como zero.
### Phase 2: Avaliação com referências e atraso
**Rationale:** pontuar algo simples testa as métricas e fixa o número a bater.
**Delivers:** protocolo versionado, atraso simulado, backtest, referências com 9 quantis, WIS nas duas escalas, cobertura, primeira versão do comando `tudo` e previsões reais semanais das referências.
**Uses:** DuckDB, pandas, NumPy, pytest, scoringrules.
**Implements:** `atraso.py`, `backtest.py`, `metricas.py`.
### Phase 3: Modelos probabilísticos
**Rationale:** só faz sentido com a régua pronta.
**Delivers:** LightGBM só com casos, ablação de clima, AutoARIMA, calibração se necessária e modelo congelado com tag no teste real. Perder para a referência é resultado válido.
### Phase 4: Resultados e reprodução
**Rationale:** depende das previsões gravadas e da resposta sobre a licença.
**Delivers:** erro dos 92 por faixa e temporada, com e sem a capital; teste real com as semanas que houver, sem conclusão estatística; comando completo; README. **Sem licença confirmada, nada disso é publicado.**
### Phase Ordering Rationale
- O corte por versão vem primeiro porque um vazamento achado tarde obriga a refazer tudo.
- O atraso vem antes dos modelos para que todos sejam comparados com a mesma visão dos dados.
- O teste real das referências começa cedo porque semana não prevista a tempo não se recupera.
- O clima não trava as fases 1 e 2; ele só é necessário para a ablação da fase 3.
### Research Flags
Phases likely needing deeper research during planning:
- **Phase 1:** `per_page` e volume do clima (estimativa de 5.700 pedidos e cerca de 10 horas de coleta [T], pelo limite observado); população por ano; significado de `casos`
- **Phase 2:** parâmetros das curvas de atraso, o ponto de menor confiança

Phases with standard patterns (skip research-phase):
- **Phase 3:** LightGBM em quantis, CQR e AutoARIMA estão documentados; falta medir o tempo
- **Phase 4:** relatório e README; a pendência é a licença, não pesquisa

## Confidence Assessment
| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH / MEDIUM | Alta em versões e APIs; média na modelagem. Instalação conjunta não testada |
| Features | MEDIUM-HIGH | Regras dos hubs lidas; pouca literatura sobre municípios pequenos |
| Architecture | MEDIUM | Alta no corte por versão; baixa no atraso simulado |
| Pitfalls | MEDIUM | Campos, calendário e licenças lidos; atraso atual desconhecido. Páginas lidas por ferramenta que resume |

**Overall confidence:** MEDIUM
### Gaps to Address
- Histórico de 91 municípios: medir na fase 1; é critério de parada
- Licença do InfoDengue e do Mosqlimate: perguntar por escrito já, separando métricas de base agregada
- Atraso atual e revisões após 10 semanas: medir nas cópias; até lá, a idade mínima de 10 semanas para pontuar é provisória
- Data que define `casos` (sintomas ou notificação) e disponibilidade de `casprov`: não confirmadas
- Zero real ou falta de notificação: a API não diferencia; marcar indícios e repetir o aviso na tabela
- Coleta automática: primeiro disparo em 2026-12-29, ainda não visto; conferir
- Tempo de execução, glibc do mini PC e versão do uv: não verificados

## Sources
Lista completa, com URLs, nos quatro arquivos de pesquisa.
### Primary (HIGH confidence)
- PyPI e documentação de LightGBM, StatsForecast, DuckDB e uv: versões e parâmetros
- Regras do desafio Infodengue-Mosqlimate 2026: temporada, quantis e protocolo
- Documentação do Mosqlimate, hubverse, epiprocess e CDC FluSight: campos, formato, corte por versão e métricas
### Secondary (MEDIUM confidence)
- Bastos et al. e Mizzi et al. (arXiv 2112.12101): atraso só na cidade do Rio, de 2011 a 2016
- Bosse et al. e Bracher et al.: WIS e escalas, lidos em trechos ou resumo
- Slides do desafio 2025
### Tertiary (LOW confidence)
- Preprints lidos só no resumo ou em trechos (5.570 municípios; Paraná)
- Imprensa sobre o recorde de 2024, só trecho de busca

---
*Research completed: 2026-12-28*
*Ready for roadmap: yes*
