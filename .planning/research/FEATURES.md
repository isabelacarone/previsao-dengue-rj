# Feature Research

**Domain:** previsão semanal de dengue por município (92 do RJ, 1 a 4 semanas à frente), publicada como portfólio técnico
**Researched:** 2026-12-28
**Confidence:** MEDIUM-HIGH. Práticas dos hubs e regras do desafio brasileiro: alta. Tratamento de municípios pequenos: média, com pouca literatura direta.

"Feature" aqui é entrega ou elemento de avaliação, não função de aplicativo.
**[V#]** = verificado na fonte de mesmo número, no fim. **[S]** = suposição ou recomendação minha, sem fonte que a comprove.

## Achados que mudam os requisitos

1. **Temporada: SE 41 a SE 40 do ano seguinte.** É o recorte do desafio Infodengue-Mosqlimate [V1] e de um artigo ligado ao InfoDengue, que justifica o início na primavera porque a maioria dos casos ocorre no verão e no outono [V2]. Fecha o item "a definir" do PROJECT.md.
2. **Três temporadas completas para avaliar:** 2023-24, 2024-25 e 2025-26 (encerrada na SE 40/2026). A 2026-27 está em curso e serve ao teste real. [S, derivado de V1]
3. **`casos` e `casprov` não são a mesma coisa.** `casos` são os notificados; `casprov`, os prováveis (notificados menos descartados) [V3]. O desafio de 2026 usa `casprov` [V4]. Na semana consultada no Rio, a API devolveu valores bem diferentes para os dois [V5]. A escolha do alvo muda o problema e precisa ser declarada. Falta medir `casprov` nos 92 e no histórico.
4. **`casos_est` é saída de um modelo de nowcasting** [V3]. A versão baixada hoje não é a que existia na época, então usá-la como variável no passado pode vazar informação. [S]
5. **Os números do desafio não são comparáveis com os daqui.** Lá, os dados param na SE 25 e a previsão cobre a temporada seguinte inteira, com foco em estados [V1]. Aqui são 1 a 4 semanas, por município.

## Feature Landscape

### Table Stakes (Users Expect These)

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Alvo, unidade, horizonte e temporada definidos | EPIFORGE pede finalidade, alvos e horizonte justificados [V6] | LOW | Decidir `casos` ou `casprov` antes de modelar |
| Referência "última semana" com intervalo | A referência do FluSight repete a última semana na mediana, com incerteza em volta [V7] | LOW | Referência principal, denominador do WIS relativo |
| Referências sazonais: mesma semana do ano anterior e média histórica | Dengue é sazonal; superar só a persistência prova pouco [S] | LOW | Também precisam de quantis. A SE 53 existe em 2025 e não tem par em 2024: definir a regra |
| Previsão em quantis | FluSight pede 23 [V8]; o desafio brasileiro, mediana e intervalos de 50, 80, 90 e 95% [V1] | MEDIUM | Usar os 9 do desafio: 0,025; 0,05; 0,10; 0,25; 0,50; 0,75; 0,90; 0,95; 0,975 |
| Quantis válidos: não negativos e sem cruzamento | FluSight exige valores não negativos [V8] | LOW | Teste automático; ordenar os quantis se cruzarem |
| WIS como métrica principal | Usado pelo FluSight [V7] e pelo desafio brasileiro [V1] | LOW | MAE da mediana como apoio para leigos |
| WIS relativo à referência | Abaixo de 1 vence a referência [V7] | LOW | Com todos os modelos prevendo as mesmas linhas, basta a razão dos WIS médios; a versão pareada serve a envios incompletos |
| Cobertura empírica de 50% e 95% | Os dois níveis do FluSight [V7] e do COVID-19 Forecast Hub [V9] | LOW | Mostrar junto com a largura média do intervalo [S] |
| Validação de origem móvel, em 3 temporadas | O desafio usa testes por temporada com corte de dados [V1]; EPIFORGE pede validação justificada [V6] | MEDIUM | Nunca embaralhar semanas. Ajuste de hiperparâmetros só com dados anteriores a cada teste |
| Erro por horizonte e por temporada | No COVID-19 Forecast Hub o erro cresce com o horizonte [V9]; no desafio, o desempenho variou por ano e local [V10] | LOW | Uma média única esconde a temporada atípica de 2023-24 |
| Erro por município e faixa de população | Já é requisito; capital e cidade pequena têm escalas muito diferentes | MEDIUM | Regras na seção de municípios pequenos |
| Rótulo "retrospectivo" ou "prospectivo" em cada resultado | Item 4 do EPIFORGE [V6] | LOW | Nunca juntar os dois na mesma média |
| Limitações e resumo em linguagem simples | Itens 15 e 17 do EPIFORGE [V6] | LOW | Incluir "não é alerta oficial" |
| Um comando que refaz tudo | Código disponível é item do EPIFORGE [V6] | MEDIUM | Dependências fixadas. O dado bruto fica fora, com o motivo (o item 6 aceita isso) |

### Differentiators (Competitive Advantage)

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Teste real com cópias semanais datadas | Usa o dado como estava no dia; a API não permite reconstruir isso depois | MEDIUM | A coleta já existe. Registrar a previsão com data e hash **antes** de o valor sair |
| Resultado publicado mesmo se o modelo perder | É o Core Value. No COVID-19 Forecast Hub, só metade dos modelos superou a referência simples [V9] | LOW | Escrever o critério de sucesso antes de rodar |
| Mapa ou tabela de onde a previsão não ajuda | Poucos estudos mostram os pequenos: um do Paraná só manteve municípios com mais de 20 mil habitantes e mais de 1.000 casos acumulados [V11] | MEDIUM | Contar em quantos dos 92 o modelo vence, por faixa |
| WIS em escala natural e em log(x+1) | O log aproxima erro relativo, e no hub europeu mudou o ranking dos modelos [V12] | LOW | Declarar antes qual é a principal |
| Desempenho separado em subida, pico e queda | No FluSight 2025-26, a cobertura caiu abaixo de 25% perto do pico, no horizonte de 2 semanas [V7] | MEDIUM | Só diagnóstico: escolher semanas pelo valor observado enviesa a comparação [S] |
| Ablação com e sem clima | Num preprint com 5.570 municípios (mensal), o clima ajudou o LightGBM local e piorou a GRU compartilhada [V13] | MEDIUM | Responde se o clima compensa o custo de baixar 89 municípios |
| Simulação do atraso com premissa declarada | Mostra quanto o resultado do passado depende de dado revisado | HIGH | Rodar com atraso baixo, médio e alto; as cópias dirão qual é realista |
| Calibração conforme dos intervalos | Corrige cobertura sem trocar o modelo [S] | MEDIUM | Calibrar só com o passado |

### Anti-Features (Commonly Requested, Often Problematic)

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Painel, site ou API | Parece mais "pronto" | Fora do escopo; não responde se o método é confiável | README com uma figura e uma tabela |
| Rede neural no v1 | Impressiona | Fora do escopo; custa caro antes de haver referência | LightGBM contra as referências |
| Modelo de chikungunya | Os dados já são baixados | Semanas zeradas demais na maioria dos municípios | Doença como parâmetro |
| R², "acurácia" ou MAPE como manchete | Fácil de ler | MAPE divide por zero em semana zerada. R² e acurácia não avaliam intervalo, e série autocorrelacionada dá R² alto até repetindo a última semana [S] | WIS relativo e cobertura |
| Divisão aleatória de treino e teste | Padrão de tutorial | Vaza futuro | Origem móvel |
| Só a média dos 92 | Um número só | A capital domina: 50.464 casos na sonda, contra 263 em Natividade | Faixas, log e contagem de vitórias |
| Excluir municípios pequenos sem avisar | Melhora a métrica | Contraria a decisão do projeto | Mostrar os 92, com a faixa |
| Dizer "tempo real" sobre o teste do passado | Soa forte | O passado usa dado revisado | "Retrospectivo, com atraso simulado" |
| Comparar com o ranking do desafio | Referência conhecida | Horizonte e área diferentes (achado 5) | Citar como contexto, sem comparar números |
| Alerta de surto | Parece útil | Fase 2 da issue 6; risco de parecer orientação oficial | Link para o InfoDengue |

## Regras para municípios pequenos

Não achei estudo que reúna municípios pequenos, contagens semanais e versões reais dos dados. As regras abaixo são recomendação [S], salvo indicação.

- **Faixas fixadas antes de ver o erro.** Sugestão: até 20 mil, 20 a 100 mil, 100 a 500 mil e acima de 500 mil habitantes. Conferir quantos municípios caem em cada uma.
- **Segundo corte por semanas zeradas** (menos de 50%, 50 a 80%, 80% ou mais), calculado só no treino. Contagem por grupo só na cópia local.
- **Somar antes de dividir.** O WIS da referência pode ser zero em município quase sem casos, e a razão individual explode. Calcular a média da faixa e só então a razão.
- **Cobertura alta em série quase zerada não é mérito.** Um intervalo de 0 a 0 acerta quase sempre. Mostrar também a cobertura nas semanas com casos, como diagnóstico.
- **log(x+1) tem limite.** A leitura como erro relativo vale bem para valores acima de 5 [V12]; em cidade com 0 a 2 casos por semana, é só um peso menor.
- **Dúvida do zero.** Um zero pode ser falta de notificação; repetir isso ao lado da tabela.

## Feature Dependencies

```
Alvo (casos ou casprov) + temporada SE 41-40
    └──requires──> Histórico verificado nos 92
                       └──requires──> Base única (casos, clima, população)
                                          └──> Divisão temporal (3 temporadas)
                                                  └──> Referências em quantis
                                                          └──> Módulo de avaliação (WIS, relativo, cobertura)
                                                                  └──> LightGBM ──> Ablação de clima
                                                                          └──> Erro por faixa ──> README

Cópias semanais ──> Medição do atraso ──enhances──> Atraso simulado
Cópias semanais + modelo congelado ──> Teste real

Licença confirmada ──bloqueia──> Publicação de resultados
```

### Dependency Notes

- **Avaliação antes do modelo:** pontuar primeiro as referências testa as métricas com algo simples e fixa o número a bater.
- **Divisão antes das variáveis:** faixas de zeros, médias históricas e calibração dependem do que é passado em cada data.
- **Teste real exige modelo congelado:** mudar o modelo no meio da coleta desfaz a comparação. Marcar a versão com uma tag.

## MVP Definition

### Launch With (v1)

- [ ] Alvo, temporada, faixas, métrica principal e critério de sucesso escritos antes de modelar
- [ ] Base dos 92 e histórico confirmado para 3 temporadas
- [ ] Três referências com 9 quantis
- [ ] Avaliação: WIS, WIS relativo, cobertura de 50% e 95%, largura; por horizonte, temporada e faixa
- [ ] LightGBM em quantis, com e sem clima
- [ ] Atraso simulado, com premissa declarada
- [ ] Erro dos 92 municípios, incluindo onde o modelo perde
- [ ] Um comando que refaz tudo
- [ ] README com resultado, limitações e rótulo "retrospectivo"
- [ ] Teste real com as semanas que houver, sem conclusão estatística

### Add After Validation (v1.x)

- [ ] Teste real ampliado, quando houver semanas suficientes (sugestão: 12 ou mais [S])
- [ ] Atraso simulado refeito com o atraso medido nas cópias
- [ ] Calibração conforme, se a cobertura ficar longe do nominal
- [ ] Desempenho por subida, pico e queda

### Future Consideration (v2+)

- [ ] Alerta "acima do esperado", fase 2 da issue 6
- [ ] Rede neural ou combinação de modelos. No desafio de 2024, nenhum modelo venceu sempre, e isso motivou a combinação [V10]

## Conteúdo do README

O modelo do desafio pede estrutura do repositório, dependências, dados e variáveis, treino, restrição de uso dos dados e cálculo da incerteza [V4]. Para um leitor com poucos minutos, a ordem sugerida é [S]:

1. O que prevê e para quem, em duas frases, com "não é alerta oficial"
2. Resultado principal: uma frase, uma tabela (modelo contra referências) e uma figura, **inclusive se o modelo perder**
3. Onde funciona e onde não funciona, por faixa de população
4. Como foi testado: linha do tempo do treino e teste, e o que o modelo sabia em cada data
5. O que significa WIS relativo e cobertura, em linguagem simples
6. Limitações
7. Como rodar
8. Dados, licença e referências

O item 2 só vai a público depois da licença confirmada.

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Alvo, temporada e critério definidos antes | HIGH | LOW | P1 |
| Referências em quantis | HIGH | LOW | P1 |
| WIS, WIS relativo e cobertura | HIGH | LOW | P1 |
| Origem móvel em 3 temporadas | HIGH | MEDIUM | P1 |
| Erro por município e faixa | HIGH | MEDIUM | P1 |
| README com resultado e limites | HIGH | LOW | P1 |
| Comando único | HIGH | MEDIUM | P1 |
| Ablação de clima | MEDIUM | MEDIUM | P1 |
| Atraso simulado | HIGH | HIGH | P1 |
| WIS em log | MEDIUM | LOW | P2 |
| Teste real ampliado | HIGH | MEDIUM | P2 |

## Competitor Feature Analysis

| Feature | Desafio Infodengue-Mosqlimate | CDC FluSight | Our Approach |
|---------|-------------------------------|--------------|--------------|
| Área | Estados; cidades selecionadas são opcionais [V1] | Estados dos EUA; relatório exclui total nacional e Porto Rico [V7] | 92 municípios, sem exclusão |
| Horizonte | Temporada inteira, SE 41 a 40 [V1] | -1 a 3 semanas da data de referência [V8] | 1 a 4 semanas |
| Quantis | 9 [V1] | 23 [V8] | 9 |
| Métrica | WIS; em 2025, normalizado pelo total de casos [V14] | WIS relativo em escala log e cobertura [V7] | WIS relativo nas duas escalas e cobertura |
| Comparador | Combinação dos modelos, em 2025 [V14] | Última semana com incerteza [V7] | Última semana, ano anterior e média histórica |
| Tipo de teste | Temporadas passadas e previsão futura [V1] | Prospectivo, com envio semanal [V15] | Retrospectivo e prospectivo, separados |

## Lacunas

- O texto completo do artigo do desafio de 2024 não abriu (403); usei só o resumo. Não sei se houve comparação com referência simples.
- O relatório de 2025 do desafio (Zenodo 17516518) não foi lido por dentro.
- O preprint dos 5.570 municípios foi lido só pelo resumo e não passou por revisão por pares.
- Disponibilidade de `casprov` nos 92 municípios desde o início do histórico: não verificada.

## Sources

- **V1** Regras do desafio 2026: https://sprint.mosqlimate.org/instructions/
- **V2** Faixas epidêmicas prováveis de dengue no Brasil: https://pmc.ncbi.nlm.nih.gov/articles/PMC12359213/ (texto lido pelo Europe PMC)
- **V3** Dicionário de colunas: https://api.mosqlimate.org/docs/datastore/GET/infodengue/
- **V4** Modelo de repositório do desafio: https://github.com/Mosqlimate-project/imdc_template_2026
- **V5** Consulta à API em 2026-12-28, geocódigo 3304557, SE 01 a 02/2025: https://info.dengue.mat.br/api/alertcity
- **V6** EPIFORGE 2020, 19 itens: https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.1003793
- **V7** Avaliação FluSight 2025-26: https://www.cdc.gov/flu-forecasting/evaluation/2025-2026-report.html
- **V8** Formato de envio do FluSight: https://github.com/cdcepi/FluSight-forecast-hub/blob/main/model-output/README.md
- **V9** Cramer et al. 2022, COVID-19 Forecast Hub (PNAS): https://par.nsf.gov/servlets/purl/10338216 (resumo e trechos)
- **V10** Desafio de 2024, só o resumo: https://www.medrxiv.org/content/10.1101/2025.05.12.25327419
- **V11** Análise municipal do Paraná, preprint: https://arxiv.org/pdf/2605.06888 (trecho do filtro)
- **V12** Bosse et al. 2023, escalas transformadas: https://pmc.ncbi.nlm.nih.gov/articles/PMC10495027/ (trechos)
- **V13** Preprint dos 5.570 municípios, só o resumo: https://www.preprints.org/manuscript/202609.0499
- **V14** Slides da combinação de 2025: https://media.tghn.org/medialibrary/2025/10/2_Sprint_2025_Ensemble_webinar.pdf
- **V15** Repositório do FluSight: https://github.com/cdcepi/FluSight-forecast-hub

Os números do projeto (zeros, casos, coletas) vêm do PROJECT.md e do README.

---
*Feature research for: previsão semanal de dengue por município*
