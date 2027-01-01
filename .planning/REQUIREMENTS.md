# Requirements: Previsão de dengue no Rio de Janeiro

**Defined:** 2026-12-28
**Core Value:** Uma avaliação honesta: a previsão de cada data usa só o que se sabia naquela data, dentro do que os dados permitem, e o resultado sai publicado mesmo que o modelo perca para uma referência simples.

"Temporada" vai da SE 41 à SE 40 do ano seguinte. "9 quantis" são 0,025; 0,05; 0,10; 0,25; 0,50; 0,75; 0,90; 0,95; 0,975.

## v1 Requirements

### Dados

- [x] **DADOS-01**: O histórico completo de dengue dos 92 municípios, desde 2010 ou desde quando houver, está baixado em pasta datada, com manifesto. Vem primeiro porque a API sobrescreve e a cópia semanal só cobre os dois anos anteriores
- [x] **DADOS-02**: Um relatório diz, por município, quais anos existem, quantas semanas faltam e se dá para testar 2023-24, 2024-25 e 2025-26. O relatório também compara `casos` (notificados, o alvo do v1) com `casprov` (prováveis) por ano. Se não der para testar as três, o projeto para e a usuária decide
- [x] **DADOS-03**: O clima semanal dos 92 está baixado, em coleta que retoma de onde parou e respeita o limite do Mosqlimate
- [x] **DADOS-04**: Cada município tem população por ano, com a fonte e a regra para anos sem estimativa registradas
- [x] **DADOS-05**: Uma base única tem uma linha por município e semana, com casos, clima e população, inclui a SE 53 e separa "zero" de "semana ausente"
- [x] **DADOS-06**: Uma amostra dos casos foi conferida com o SINAN e uma do clima com o INMET, com as diferenças registradas
- [x] **DADOS-07**: O pedido de licença ao InfoDengue e ao Mosqlimate está redigido para a usuária enviar, e a resposta fica registrada

### Avaliação

- [x] **AVAL-01**: Uma única função devolve o que se sabia numa data, para casos e clima, e serve tanto ao passado quanto às cópias semanais reais
- [x] **AVAL-02**: O atraso de notificação no passado é simulado em três cenários, fixados antes de ver qualquer erro de modelo
- [x] **AVAL-03**: Testes automáticos falham se a previsão usar dado posterior à data dela, com um caso proposital que precisa falhar
- [x] **AVAL-04**: As três referências (última semana, mesma semana do ano anterior e média histórica) geram os 9 quantis para 1 a 4 semanas
- [x] **AVAL-05**: O teste no tempo refaz a previsão semana a semana em 2023-24, 2024-25 e 2025-26, para os 92 municípios
- [x] **AVAL-06**: Cada previsão recebe WIS em casos e em log, e cobertura dos intervalos de 50% e 90%. O WIS relativo é a razão das somas, não a média das razões
- [ ] **AVAL-07**: Toda semana, uma previsão feita com a cópia real daquela data é gravada e nunca sobrescrita, começando pelas referências

### Modelos

- [x] **MODEL-01**: Um LightGBM para o estado todo gera os 9 quantis, sem valor negativo nem quantis cruzados
- [x] **MODEL-02**: Um modelo de séries temporais por município (AutoARIMA) entra na mesma comparação
- [x] **MODEL-03**: Parâmetros e variáveis são escolhidos só com temporadas anteriores à testada
- [x] **MODEL-04**: Os intervalos são calibrados só com erros já observáveis na data da previsão
- [x] **MODEL-05**: O tratamento do atraso das semanas recentes é comparado com não tratar, nos três cenários
- [x] **MODEL-06**: O ganho do clima é medido com e sem ele, usando só o clima disponível na data
- [x] **MODEL-07**: A doença é um parâmetro do código; só a dengue é treinada no v1

### Resultados

- [ ] **RES-01**: Uma tabela responde, por horizonte, se o modelo tem WIS menor que a melhor referência e se o intervalo de 90% cobre de 85% a 95% dos casos. A resposta sai mesmo se for negativa
- [ ] **RES-02**: O erro sai por município, por faixa de população e por faixa de semanas zeradas, com as faixas definidas antes de ver o erro
- [ ] **RES-03**: Um comando refaz tudo, da base às tabelas de erro
- [ ] **RES-04**: O teste real aparece separado do passado, com o número de semanas avaliadas e o aviso de que o passado pode sair otimista
- [ ] **RES-05**: O README é curto e traz método, resultado, limitações e o aviso de que não é alerta oficial
- [ ] **RES-06**: Dados e resultados só vão a público com a licença confirmada e com o pedido da usuária

## v2 Requirements

- **ALERTA-01**: Chance de o município passar do esperado para a semana
- **CHIK-01**: Repetir com chikungunya, com os mesmos critérios, depois que a dengue passar nos dela
- **REDE-01**: Rede neural como desafiante do LightGBM
- **REAL-01**: Avaliação do teste real com uma temporada inteira de cópias semanais

## Out of Scope

| Feature | Reason |
|---------|--------|
| Espírito Santo | Inconsistência nas notificações |
| Painel, site ou API | O público do v1 lê o repositório |
| Treinar com `casos_est`, `Rt`, `nivel` e afins | A API só devolve a versão atual, que não existia na época |
| Comparar números com o desafio Infodengue-Mosqlimate | Horizonte e área diferentes |
| MAPE ou R² como resultado principal | Não avaliam intervalo, e o MAPE quebra com semanas zeradas |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| DADOS-01 | Phase 1 | Complete |
| DADOS-02 | Phase 1 | Complete |
| DADOS-03 | Phase 1 | Complete |
| DADOS-04 | Phase 1 | Complete |
| DADOS-05 | Phase 1 | Complete |
| DADOS-06 | Phase 1 | Complete |
| DADOS-07 | Phase 1 | Complete |
| AVAL-01 | Phase 2 | Complete |
| AVAL-02 | Phase 2 | Complete |
| AVAL-03 | Phase 2 | Complete |
| AVAL-04 | Phase 2 | Complete |
| AVAL-05 | Phase 2 | Complete |
| AVAL-06 | Phase 2 | Complete |
| AVAL-07 | Phase 2 | Pending |
| MODEL-01 | Phase 3 | Complete |
| MODEL-02 | Phase 3 | Complete |
| MODEL-03 | Phase 3 | Complete |
| MODEL-04 | Phase 3 | Complete |
| MODEL-05 | Phase 3 | Complete |
| MODEL-06 | Phase 3 | Complete |
| MODEL-07 | Phase 3 | Complete |
| RES-01 | Phase 4 | Pending |
| RES-02 | Phase 4 | Pending |
| RES-03 | Phase 4 | Pending |
| RES-04 | Phase 4 | Pending |
| RES-05 | Phase 4 | Pending |
| RES-06 | Phase 4 | Pending |

**Coverage:**
- v1 requirements: 27 total
- Mapped to phases: 27
- Unmapped: 0

---
*Requirements defined: 2026-12-28*
*Last updated: 2026-12-28 after roadmap approval*
