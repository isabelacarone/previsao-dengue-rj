# Roadmap: Previsão de dengue no Rio de Janeiro

**Situação:** aprovado pela usuária em 2026-12-28.

## Overview

O projeto começa pelos dados, porque são eles que dizem se dá para continuar. Depois vem a avaliação no tempo, testada com referências simples. Só então entram os modelos, comparados com essas referências. A última fase reúne resultados, limitações e o comando que refaz tudo. O v1 pode ser concluído localmente. A publicação de dados e resultados depende da licença confirmada e do pedido da usuária.

## Phases

- [x] **Phase 1: Base única** - Histórico, clima e população dos 92 municípios em uma base conferida, com decisão de seguir ou parar (completed 2026-12-28)
- [ ] **Phase 2: Referências e avaliação no tempo** - Três referências avaliadas em três temporadas, com atraso simulado e início do teste real
- [ ] **Phase 3: Modelos com intervalo de incerteza** - LightGBM e AutoARIMA comparados com as referências, com e sem tratamento do atraso e com e sem clima
- [ ] **Phase 4: Resultados, limitações e reprodução** - Tabelas de erro, README e um comando que refaz tudo

## Phase Details

### Phase 1: Base única

**Goal**: A usuária sabe se há dados para testar as três temporadas e tem uma base única e conferida dos 92 municípios
**Depends on**: Nothing (first phase)
**Requirements**: DADOS-01, DADOS-02, DADOS-03, DADOS-04, DADOS-05, DADOS-06, DADOS-07
**Success Criteria** (what must be TRUE):

  1. A usuária abre a pasta datada e o manifesto e encontra o histórico de dengue dos 92 municípios, desde 2010 ou desde quando houver
  2. Um relatório mostra, por município, os anos existentes, as semanas ausentes, a comparação entre `casos` e `casprov` por ano e se dá para testar 2023-24, 2024-25 e 2025-26. A decisão de seguir ou parar fica registrada
  3. A base tem uma linha por município e semana, com casos, clima e população, inclui a SE 53 e separa zero de semana ausente. A coleta do clima, se interrompida, retoma de onde parou. A fonte da população e a regra para anos sem estimativa estão registradas
  4. A usuária consegue ler as diferenças encontradas nas amostras conferidas com o SINAN e com o INMET
  5. O pedido de licença ao InfoDengue e ao Mosqlimate está pronto para a usuária enviar, e há um registro com a resposta ou com a falta dela

**Plans**: 5 plans

Plans:
**Wave 1**

- [x] 01-01-PLAN.md — Ambiente, regra de seguir ou parar e histórico dos 92

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 01-02-PLAN.md — Pedido de licença, relatório e decisão de seguir

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 01-03-PLAN.md — Clima semanal dos 92: coleta no servidor, cópia e conferência da semana

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 01-04-PLAN.md — População do IBGE e base única

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 01-05-PLAN.md — Conferência com SINAN e INMET e revisão da usuária

**Ordem e ponto de decisão:**

- A primeira tarefa é baixar o histórico completo de casos dos 92 municípios (DADOS-01). Em seguida vem o relatório (DADOS-02).
- Se não der para testar as três temporadas, o projeto para e a usuária decide. Nenhuma outra tarefa de modelagem ou avaliação começa antes disso.
- O pedido de licença pode ser redigido logo no início. A espera pela resposta não trava o trabalho local.
- O clima (DADOS-03) é semanal e só baixa depois da decisão de seguir. São cerca de 280 páginas, ou meia hora no limite observado (cálculo, não medido).
- A fase 2 pode começar com a parte de casos da base, depois da decisão de seguir. A fase 1 só fecha com o clima incluído.

### Phase 2: Referências e avaliação no tempo

**Goal**: A usuária vê quanto erram três referências simples quando a previsão só usa o que se sabia na data, no passado com atraso simulado e no teste real
**Depends on**: Phase 1 (histórico de casos e decisão de seguir; o clima dos 92 não trava esta fase)
**Requirements**: AVAL-01, AVAL-02, AVAL-03, AVAL-04, AVAL-05, AVAL-06, AVAL-07
**Success Criteria** (what must be TRUE):

  1. A usuária informa uma data e recebe só os casos e o clima conhecidos nela, com a mesma função para o passado e para as cópias semanais reais
  2. Os testes automáticos passam no código correto e falham no caso proposital que usa dado posterior à data da previsão
  3. Os três cenários de atraso e suas premissas estão em arquivo versionado no Git, com data anterior ao primeiro cálculo de erro
  4. A usuária abre uma tabela com o resultado das três referências, de 1 a 4 semanas, nos 92 municípios e em 2023-24, 2024-25 e 2025-26. Ela traz WIS em casos e em log, WIS relativo pela razão das somas e cobertura dos intervalos de 50% e 90%
  5. A cada semana aparece um novo arquivo com a previsão das referências, feita com a cópia real daquela data, e os arquivos anteriores continuam iguais

**Plans**: 7 plans

Plans:
**Wave 1**

- [x] 02-01-PLAN.md — Protocolo congelado em commit próprio e proveniência
- [x] 02-02-PLAN.md — Coleta: nova tentativa em queda e clima semanal

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 02-03-PLAN.md — `ver_em` e atraso simulado

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 02-04-PLAN.md — Três referências, teste de vazamento e previsão semanal

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 02-05-PLAN.md — Instalação no mini PC (antes de 2027-01-05)
- [x] 02-06-PLAN.md — Métricas, avaliação do passado e nota do teste real

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 02-07-PLAN.md — Revisão da usuária: tabela, teste real e previsão semanal

**Dependências:**

- A função de AVAL-01 já atende casos e clima. Ela pode ser testada com o clima dos 3 municípios já baixado, enquanto a coleta dos 92 termina.
- O teste real (AVAL-07) deve começar assim que as referências funcionarem. Semana sem previsão gravada na hora não se recupera.

### Phase 3: Modelos com intervalo de incerteza

**Goal**: A usuária sabe se os modelos erram menos que as referências e se tratar o atraso e usar o clima ajuda, com todos avaliados do mesmo jeito
**Depends on**: Phase 2 (avaliação e referências); MODEL-06 também depende do clima dos 92 (DADOS-03) e da base completa (DADOS-05), da fase 1
**Requirements**: MODEL-01, MODEL-02, MODEL-03, MODEL-04, MODEL-05, MODEL-06, MODEL-07
**Success Criteria** (what must be TRUE):

  1. A usuária vê LightGBM, AutoARIMA e as três referências na mesma tabela. O LightGBM gera os 9 quantis de 1 a 4 semanas, sem valor negativo nem quantis cruzados
  2. Para cada temporada testada, um registro mostra quais temporadas anteriores serviram para escolher parâmetros e variáveis, e quais erros já observáveis serviram para calibrar os intervalos
  3. Uma tabela compara tratar e não tratar o atraso das semanas recentes, nos três cenários
  4. Uma tabela compara o modelo com e sem clima, usando só o clima disponível na data da previsão
  5. A doença é informada como parâmetro ao rodar o código, e só há modelo treinado para dengue

**Plans**: 9 plans

Plans:
**Wave 1**

- [x] 03-01-PLAN.md — Pacotes, regras dos modelos, atributos e LightGBM

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 03-02-PLAN.md — AutoARIMA e calibração dos intervalos

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 03-03-PLAN.md — Unidades retomáveis, disputa por temporada e trava

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 03-04-PLAN.md — Notas, tabelas e ensaio de ponta a ponta
- [x] 03-05-PLAN.md — Previsão real do modelo

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 03-06-PLAN.md — Revisão de código, congelamento das regras e início do lote

**Wave 6** *(blocked on Wave 5 completion)*

- [x] 03-07-PLAN.md — Instalação autorizada no mini PC, assim que a escolha estiver travada

**Wave 7** *(blocked on Wave 6 completion)*

- [ ] 03-08-PLAN.md — Backup do modelo, depois da conferência de 2027-01-06
- [ ] 03-09-PLAN.md — Fim do lote, critérios e revisão da usuária

**Dependências:**

- Só MODEL-06 espera o clima dos 92. Os demais requisitos podem avançar só com casos.
- Perder para uma referência é um resultado válido e não impede fechar a fase.

### Phase 4: Resultados, limitações e reprodução

**Goal**: Quem abre o repositório consegue entender o método, ver onde a previsão ajuda ou não e refazer os números; antes da licença, isso vale para a cópia local
**Depends on**: Phase 3
**Requirements**: RES-01, RES-02, RES-03, RES-04, RES-05, RES-06
**Success Criteria** (what must be TRUE):

  1. Uma tabela responde, por horizonte, se o modelo tem WIS menor que a melhor referência e se o intervalo de 90% cobre de 85% a 95% dos casos, mesmo que a resposta seja negativa
  2. A usuária encontra o erro de cada um dos 92 municípios, por faixa de população e por faixa de semanas zeradas, e consegue conferir que as faixas foram definidas antes de ver o erro
  3. A usuária roda um comando e obtém de novo tudo, da base às tabelas de erro
  4. O teste real aparece separado do passado, com o número de semanas avaliadas e o aviso de que o passado pode sair otimista
  5. O README é curto e traz método, resultado, limitações e o aviso de que não é alerta oficial. Dados e resultados ficam só na cópia local até haver licença confirmada e pedido da usuária

**Plans**: 4 plans

Plans:

- [x] 04-01-PLAN.md — Tabelas finais: resposta por horizonte, municípios, faixas e teste real
- [x] 04-02-PLAN.md — Gráficos e versão local com números
- [ ] 04-03-PLAN.md — Comando que refaz tudo e README público sem resultados
- [ ] 04-04-PLAN.md — Resultado de verdade e revisão da usuária, depois do 03-09

**Publicação:**

- A fase pode fechar localmente sem a licença. Nesse caso, RES-06 é atendido por nada ter sido publicado.
- Publicar é um passo separado. Exige a licença confirmada e o pedido da usuária.
- As faixas de RES-02 precisam estar escritas antes do primeiro cálculo de erro, na fase 2. O requisito é entregue aqui.

## Progress

**Execution Order:**
As fases seguem a ordem numérica: 1 → 2 → 3 → 4.

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Base única | 5/5 | Complete    | 2026-12-28 |
| 2. Referências e avaliação no tempo | 7/7 | In Progress|  |
| 3. Modelos com intervalo de incerteza | 7/9 | In Progress|  |
| 4. Resultados, limitações e reprodução | 2/4 | In Progress | - |
