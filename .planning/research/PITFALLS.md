# Pitfalls Research
**Domain:** previsão semanal de dengue por município (92 do RJ, 1 a 4 semanas à frente)
**Researched:** 2026-12-28
**Confidence:** MEDIUM. Alta para definições de campos, semana 53, anos de população e licenças lidas; baixa para o tamanho atual do atraso no RJ.

**Marcação:** [V] = verificado na fonte citada (número em Sources). [L] = medido localmente pelo projeto. [C] = calculado aqui. [S] = suposição ou recomendação desta pesquisa. As páginas foram lidas por ferramenta que resume o texto; confira a redação original antes de citar em público.

**Fases:** 1 base; 2 referências e validação no tempo; 3 modelos probabilísticos e atraso; 4 resultados e reprodução.

## Critical Pitfalls
### Pitfall 1: Vazamento por contagens revisadas
**What goes wrong:** o modelo recebe como "última semana" um número que só ficou completo meses depois. O erro do passado sai melhor do que seria na vida real. **Why it happens:** `casos` é atualizado retroativamente toda semana [V1], e a API só devolve a versão atual [L]. Em previsão de COVID-19 nos EUA, avaliar com alvo em tempo real ou com alvo estável mudou o MAE em 9,6, em média [V2]. Não achei medida equivalente para o InfoDengue.

**How to avoid:**
- Montar atributos por uma única função `como_era_em(data_origem)`. No passado, ela aplica o atraso simulado; no teste real, lê a cópia daquela data.
- Publicar o passado em dois cenários, "dados revisados" (otimista) e "atraso simulado". Nunca chamar nenhum dos dois de tempo real.
- Aplicar a mesma visão às referências: "última semana" também usa o número incompleto.
- Congelar e identificar por hash a cópia usada como verdade. No teste real, só pontuar semanas já maduras.

**Warning signs:** erro de 1 semana muito baixo; resultado igual com e sem atraso; código que lê a base final sem data de origem. **Phase to address:** 1 (guardar a data da versão), 2 (função de corte), 3 (atraso).

### Pitfall 2: Vazamento pelas colunas derivadas do InfoDengue
**What goes wrong:** `casos_est`, `Rt`, `p_rt1`, `p_inc100k`, `nivel`, `nivel_inc` e `transmissao` entram como atributos e trazem informação posterior. **Why it happens:** elas parecem prontas para uso. `casos_est` sai do modelo de nowcasting; as demais são estimativas de incidência, transmissão ou alerta [V1]. A documentação não diz se as semanas antigas são recalculadas. Como a API só mostra a versão atual, não há como provar que o valor é o da época, e isso basta para excluir [S].

**How to avoid:**
- Lista de permissão, não de bloqueio: da API, usar só data, SE, geocódigo e `casos`.
- Excluir também `casprov*`, `casconf` (dependem de encerramento posterior [S]), `notif_accum_year`, `receptivo` e `versao_modelo`.
- Recalcular incidência a partir de `casos` já cortado e da população conhecida.
- `casos_est` só pode entrar no teste real, lido da cópia da data de origem.

**Warning signs:** coluna derivada no topo da importância; teste que falha ao embaralhar valores posteriores à origem. **Phase to address:** 1.

### Pitfall 3: Usar clima que ainda não existia
**What goes wrong:** o clima da semana-alvo, ou da própria semana de origem, entra como atributo. **Why it happens:** no passado a série está completa. Na prática, o ERA5 sai com cerca de 5 dias de atraso; a versão inicial (ERA5T) pode diferir da final, publicada 2 a 3 meses depois [V3]. No download do projeto faltavam os 5 últimos dias [L].

**How to avoid:**
- Usar só semanas climáticas completas até a origem menos 1 semana. Os efeitos esperados têm defasagem maior, então o custo deve ser pequeno [S].
- Proibir clima observado da semana-alvo. Se algum dia usar previsão climática, usar a emitida até a origem; a climatologia calculada só com o passado é uma alternativa segura.
- Declarar que o clima histórico é a versão final. Incluir o clima na cópia semanal, se o limite de pedidos permitir.
- O Mosqlimate informa um erro, já corrigido, nas variáveis de precipitação; `precip_fixed` é `true` por padrão [V4]. Registrar o parâmetro explicitamente e não misturar downloads antigos.
- A documentação cita **ERA5-Land** [V4], enquanto o README do projeto diz "ERA5". Corrigir a descrição e a citação. Não achei a latência específica do ERA5-Land na página lida.

**Warning signs:** atributo com data maior que a origem; ganho do clima que some ao atrasá-lo 1 semana. **Phase to address:** 1 e 2.

### Pitfall 4: Inventar o atraso de notificação
**What goes wrong:** o atraso é ignorado ou simulado com um número único, e o resultado parece mais certo do que é.

**What the sources say (só a cidade do Rio, dados de 2011 a 2016):**

| Fonte | Medida |
|---|---|
| Bastos et al., 2011-2012 [V5] | menos de 50% em 1 semana; menos de 75% em 4; não mais de 90% em 9 |
| Mizzi et al. (arXiv 2112.12101) [V6] | cerca de 25% após 1 semana; menos de 50% após 2; em média 9 semanas até 95% |
| Mizzi et al. (arXiv 2112.12101), por período [V6] | tempo médio até 80%: 4,9 semanas (jan/2012 a mai/2015), cerca de 2 (jun a dez/2015), 4,6 (jan a jul/2016) |

As fontes divergem e o atraso muda no tempo. Bastos et al. dizem que ele piora em surtos [V5]. Nada disso mede os outros 91 municípios nem 2026.

**How to avoid [S]:**
1. Para a semana `s` vista na origem `t`, com idade `d = t - s`, sortear `casos_vistos ~ BetaBinomial(casos_final, p_d)`. A variação extra evita um atraso regular demais.
2. Rodar três curvas `p_d` (rápida, central, lenta), escolhidas dentro das faixas acima e fixadas antes de ver o erro. Incluir uma variante mais lenta em pico epidêmico.
3. Repetir com várias sementes e publicar a sensibilidade, não só o cenário central.
4. Com duas ou mais cópias semanais, estimar a razão entre versões por idade, juntando municípios por porte. As primeiras cópias vêm de uma só época do ano; dizer isso.
5. Em zeros finais, a simulação devolve zero. Ela não reproduz correções para baixo, duplicatas ou casos movidos de município; medir isso nas cópias.
6. Comparar três tratamentos: ignorar, descartar as últimas `k` semanas e corrigir pela curva.

**Horizonte:** em 2026-12-28, a SE 202651 (encerrada em 26/12) ainda não estava na API [L]. Definir se "1 semana à frente" conta da data de origem ou da última semana publicada, e usar a mesma regra em tudo.

**Warning signs:** queda artificial no fim de toda série; conclusão que muda com a curva; semana ausente tratada como zero. **Phase to address:** 3, com a regra de horizonte fixada na 2.

### Pitfall 5: Escolher o modelo olhando as temporadas de teste
**What goes wrong:** atributos, hiperparâmetros, `k` ou transformação são escolhidos pelo melhor erro em 2023-24 e 2025-26, e esse mesmo erro é publicado. **Why it happens:** há poucas temporadas, e a validação cruzada aleatória mistura semanas vizinhas e municípios da mesma epidemia.

**How to avoid:**
- Origem móvel com janela crescente. Na origem `t`, só treinar com linhas cujo **alvo** já era conhecido em `t`, não apenas os atributos.
- Escolhas feitas em temporadas anteriores a cada teste. Proposta [S]: ajustar em 2018-19 a 2021-22 e testar em 2022-23 a 2025-26, se o histórico dos 92 permitir.
- Como referência, o desafio Infodengue-Mosqlimate testa 2022-23, 2023-24, 2024-25 e 2025-26, sempre com treino até a SE 25 do ano inicial [V7]. O alvo dele é a temporada inteira por estado; os números não são comparáveis aos daqui.
- Registrar o protocolo no Git antes da primeira rodada de teste e anotar toda rodada extra.
- Calibração de intervalo (conformal, por exemplo) também usa só resíduos anteriores.
- Normalização, agrupamento e codificação de município ajustados dentro de cada corte.

**Warning signs:** `KFold` ou `shuffle=True`; protocolo alterado depois do resultado; validação muito melhor que o teste real. **Phase to address:** 2.

### Pitfall 6: Uma média que só mostra as cidades grandes
**What goes wrong:** o WIS médio vira a nota da capital. O WIS relativo por município explode onde a referência erra quase zero. **Why it happens:** na escala natural, observações grandes dominam a média, e a avaliação fica pouco confiável com valores zero ou muito pequenos [V8]. Bracher et al. apontam o mesmo domínio de estados grandes e semanas de pico no erro absoluto [V9].

**How to avoid:**
- Publicar juntos: WIS em casos, WIS em `log(casos + 1)` e tabela por faixa de população. A constante somada muda notas e posições [V8]; fixar 1 antes e testar outra como sensibilidade.
- Skill = **razão das somas** (`ΣWIS_modelo / ΣWIS_referência`) por faixa, nunca média de razões por município. O FluSight usa contagens em log e média geométrica de razões entre modelos [V10]; com WIS zero isso falha.
- Por município, mostrar também a diferença absoluta e marcar "sem casos suficientes" por regra fixada antes. O município continua na tabela.
- Informar em quantos municípios o modelo vence, e a incerteza por blocos de temporada ou semana. Semanas vizinhas não são independentes.
- Mostrar o resultado com e sem a capital.

**Warning signs:** `inf` ou `NaN` na tabela; um município decide a classificação; "melhora média" sem dizer a escala. **Phase to address:** 2 (métrica), 4 (tabelas).

### Pitfall 7: 2024 domina o ajuste e a conclusão
**What goes wrong:** o modelo aprende o tamanho da epidemia de 2024 e superestima depois; ou a nota total reflete só 2023-24. **Why it happens:** 2024 foi recorde nacional, com 6,65 milhões de casos prováveis segundo a imprensa, que cita o Ministério [V11]. Não achei total anual confirmado para o RJ. Perdas em casos dão mais peso às semanas enormes.

**How to avoid:**
- Modelar em log ou com verossimilhança de contagem e população como offset; comparar com e sem 2023-24 no treino dos testes seguintes.
- Relatar **cada temporada separadamente** e a média com peso igual por temporada.
- Não remover 2024 como outlier. Ao testar 2023-24, o treino não pode contê-la.
- Árvores não extrapolam além do alvo visto [S]: prever variação em relação ao nível recente e verificar cobertura no pico.
- Média histórica: comparar média e mediana, pois 2024 distorce a primeira.

**Warning signs:** viés positivo em 2024-25 e 2025-26; cobertura baixa só nos picos. **Phase to address:** 2 e 3.

## Moderate Pitfalls
| Pitfall | O que dá errado | Prevenção | Sinal | Fase |
|---|---|---|---|---|
| Zero que é falta de notificação | A API não diferencia [L]; o modelo aprende silêncio como ausência de doença | Separar `ausente` de `zero`; não imputar. Marcar sequências longas de zero onde vizinhos ou o próprio histórico indicam casos; repetir a nota sem elas. É indício, não prova | Zeros seguidos de salto; zeros simultâneos em muitos municípios | 1 e 4 |
| Muitos zeros em municípios pequenos | parte relevante dos 92 tem ao menos 50% de zeros [L]; prever sempre zero parece ótimo em MAE | Incluir "sempre zero" como referência; modelo conjunto dos 92 com binomial negativa ou quantis; só usar zero-inflado se ganhar na validação [S] | Mediana sempre zero e intervalo sem casos | 2 e 3 |
| Temporada por ano civil | Corta a epidemia ao meio | Usar **SE 41 a SE 40**, definição do desafio Infodengue-Mosqlimate [V7]; uma só função e um só teste | Pico dividido entre "temporadas" | 1 |
| Semana 53 | `SE + 1`, `lag 52` ou 52 semanas fixas desalinham as séries | Chave = `data_iniSE` (domingo); defasagem em dias. Anos com 53 semanas desde 2009: **2014, 2020 e 2025** [C]; o Ministério confirma 2020 [V12] e 2025 [V13]. A SE 53/2025 cai em 2025-26, temporada de teste obrigatória, que tem 53 semanas. Para "ano anterior" da SE 53, usar a SE 52 e declarar | Linhas perdidas na junção; temporada com 52 linhas em 2025-26 | 1 e 2 |
| Cobertura em contagens | Com valores inteiros a cobertura nominal não é atingível. Exemplo: Poisson(0,5) exata tem 91,0% no intervalo central de 50% e 98,6% no de 95% [C] | Limites inclusivos e regra única de arredondamento; cobertura por faixa de contagem, junto da largura; PIT randomizado para calibração [S]. Não estreitar o intervalo só para bater 95% | Cobertura global boa, com sobra nos pequenos e falta nos grandes | 3 e 4 |
| População do ano errado | `pop` atual aplicada a 2010 altera incidência; há ainda quebra entre estimativas antigas e Censo 2022 | A tabela 6579 do IBGE não tem 2007, 2010, 2022 e 2023 [V14]. Usar Censo em 2010 e 2022 e interpolar 2023, com aviso. Alternativa pronta: arquivo municipal 2001-2025 do desafio, atribuído a SVS/DATASUS [V15], com licença não informada. Interpolar usa dado futuro: para uma visão estrita, repetir a última população publicada | Salto de incidência em janeiro; `pop` constante na série | 1 |
| Quantis incoerentes | Quantis cruzados ou negativos com um modelo por quantil | Ordenar, cortar em zero e testar antes de pontuar | `q10 > q50` | 3 |

## Technical Debt Patterns
| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Avaliar só com dados revisados | Rápido | Nota otimista | Só como cenário rotulado |
| Curva de atraso da capital para todos | Usa a literatura | Pode ser falsa nos pequenos | Até haver cópias; com sensibilidade |
| Preencher semana ausente com zero | Junção sem falhas | Inventa ausência de doença | Nunca |
| Ajustar olhando o teste "só uma vez" | Melhora a tabela | Invalida a conclusão | Nunca |

## Integration Gotchas
| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| InfoDengue | Confiar no HTTP 200 ou misturar downloads de datas diferentes | Manter a validação de cabeçalho de `baixar.py`; uma cópia por execução, com hash |
| Cópia semanal | Supor que cobre o treino: ela só guarda o ano atual e os dois anteriores | Baixar o histórico longo à parte, datado; monitorar se a tarefa de terça rodou, pois semana perdida não volta |
| Mosqlimate | Perder dias por paginação ou 429 | Conferir dias por município contra o calendário antes de agregar |
| IBGE | Juntar por nome | Juntar por geocódigo de 7 dígitos |

## Performance Traps
| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Reajustar por origem, horizonte, quantil, cenário e semente | Rodada de horas em CPU | Modelo conjunto; reajuste mensal ou por temporada, com a mesma regra para todos; medir uma origem antes | 4 temporadas x 52 origens x 4 horizontes x 9 quantis já somam 7.488 ajustes [C] |
| Baixar clima dos 92 com 429 após cerca de 10 pedidos | Coleta longa ou incompleta | Retomada por arquivo e cache; medir o volume antes | Histórico desde 2010 |

## Security Mistakes
| Mistake | Risk | Prevention |
|---------|------|------------|
| Chave do Mosqlimate em log, manifesto ou commit | Uso indevido da conta | Manter no cabeçalho e no `.env`; busca por segredo antes do push |
| Publicar dado, base derivada ou resultado sem licença clara | Violação de termos | Portão explícito na fase 4 (tabela abaixo) |

### Licenças: o que foi encontrado
| Fonte | Termos encontrados | Efeito prático |
|---|---|---|
| InfoDengue (API) | **Nenhuma licença encontrada** na documentação da API nem na página "Sobre"; esta sugere citação de artigo de 2018 [V16] | Não republicar; pedir confirmação por escrito |
| Mosqlimate (API) | **Nenhuma licença de dados encontrada** na documentação [V1, V4] ou no repositório. GPL-3.0 cobre o código [V17]. O artigo da plataforma diz só oferecer dados "already in the public domain" [V18], o que não é uma licença | Idem |
| Dataset do sprint 2024 (Zenodo 13328231) | CC BY 4.0 [V19] | Pode ser reutilizado com atribuição; não estende a licença à API |
| SINAN (dadosabertos.saude.gov.br) | O rodapé declara o conteúdo do site sob **CC Atribuição-SemDerivações 3.0**; a página do dataset não tem campo próprio de licença [V20] | "SemDerivações" é um alerta para publicar base derivada. Não ficou claro se alcança os arquivos; confirmar |
| Copernicus ERA5 e ERA5-Land | CC-BY; citar os DOIs 10.24381/cds.adbb2d47 e 10.24381/cds.e2161bac [V3, V21] | Dado direto do CDS pode ser reutilizado com atribuição; o processamento do Mosqlimate segue sem termo |

Isto é leitura das páginas, não parecer jurídico. Próximo passo sugerido: a usuária perguntar às equipes se pode publicar (a) métricas e gráficos e (b) base agregada. Fazer isso já na fase 1, porque a resposta pode demorar e trava a 4.

## UX Pitfalls
| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| Abrir com um único número de melhora | Leitor não sabe onde o modelo falha | Mostrar referência, temporada, horizonte e faixa de população |
| Chamar o passado simulado de "tempo real" | Quebra a confiança | Rotular as duas avaliações em toda tabela |
| Esconder derrota para a referência | Contraria o valor central | Publicar a derrota no início dos resultados |

## "Looks Done But Isn't" Checklist
- [ ] **Base:** ausência separada de zero; 92 municípios em todas as datas; SE 53 de 2014, 2020 e 2025 presente
- [ ] **Corte temporal:** alterar todos os valores posteriores à origem não muda nenhum atributo nem previsão
- [ ] **Referências:** usam a mesma visão atrasada e também têm intervalos, senão a comparação de WIS é injusta
- [ ] **Atraso:** três curvas e várias sementes publicadas
- [ ] **Cobertura:** por horizonte, temporada e faixa de contagem, com a largura
- [ ] **Teste real:** previsão salva com data antes de o alvo ser observado; número de semanas informado
- [ ] **Reprodução:** o comando parte de cópia identificada por hash; baixar de novo pode mudar os números
- [ ] **Licença:** resposta registrada antes de publicar

## Recovery Strategies
| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Vazamento achado tarde | HIGH | Corrigir a função de corte, refazer tudo e registrar a mudança do resultado |
| Teste usado para ajuste | HIGH | Declarar a temporada como validação; usar as próximas cópias como teste |
| Curva de atraso errada | MEDIUM | Reestimar com as cópias e refazer só o cenário simulado |
| Cópia semanal perdida | Irrecuperável | Registrar a lacuna; não reconstruir com a versão atual |

## Pitfall-to-Phase Mapping
| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| 1. Contagens revisadas | 1 a 3 | Teste de perturbação do futuro passa |
| 2. Colunas derivadas | 1 | Base só contém colunas da lista de permissão |
| 3. Clima futuro | 1 e 2 | Data máxima do clima respeita a defasagem |
| 4. Atraso | 3 | Sensibilidade às três curvas publicada |
| 5. Ajuste no teste | 2 | Commit do protocolo anterior ao primeiro teste |
| 6. Agregação | 2 e 4 | Tabelas em duas escalas, por faixa e sem a capital |
| 7. Domínio de 2024 | 2 e 3 | Nota por temporada e teste sem 2023-24 no treino |
| Zeros, temporada, SE 53, população | 1 | Testes de calendário e relatório de zeros |
| Cobertura discreta | 3 e 4 | Cobertura por faixa de contagem |
| Licença | Pedido na 1, portão na 4 | Resposta arquivada |

## Lacunas
- Atraso atual no RJ fora da capital: não encontrado. As cópias semanais são a melhor fonte.
- Frequência e tamanho das revisões do InfoDengue após 10 semanas: não encontrados.
- Acesso bloqueado (403 ou verificação) ao artigo original do InfoDengue no bioRxiv e ao de nowcasting com Google Trends (PMC12373277); ambos podem trazer números de atraso.

## Sources
- V1: https://api.mosqlimate.org/docs/datastore/GET/infodengue/
- V2: Back2Future, https://ar5iv.labs.arxiv.org/html/2106.04420
- V3: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=overview
- V4: https://api.mosqlimate.org/docs/datastore/GET/climate/
- V5: Bastos et al. (2019), https://ar5iv.labs.arxiv.org/html/1709.09150
- V6: Mizzi et al. (arXiv 2112.12101), https://ar5iv.labs.arxiv.org/html/2112.12101
- V7: https://sprint.mosqlimate.org/instructions/ e https://sprint.mosqlimate.org/calendar/
- V8: Bosse et al. (2023), https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1011393
- V9: Bracher et al., https://ar5iv.labs.arxiv.org/html/2005.12881
- V10: https://www.cdc.gov/flu-forecasting/evaluation/2024-2025-report.html
- V11 (imprensa, só trecho da busca): https://www.infobae.com/america/agencias/2025/01/03/brasil-termino-2024-con-records-en-los-casos-de-dengue-y-en-las-muertes-por-la-enfermedad/
- V12 (só trecho da busca): https://www.gov.br/saude/pt-br/centrais-de-conteudo/publicacoes/boletins/epidemiologicos/edicoes/2021/boletim_epidemiologico_svs_3.pdf
- V13 (só trecho da busca): https://www.gov.br/saude/pt-br/assuntos/saude-de-a-a-z/c/covid-19/atualizacao-de-casos/informe-se-53-de-2025.pdf
- V14: https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos
- V15: https://sprint.mosqlimate.org/data
- V16: https://info.dengue.mat.br/services/api/doc e https://info.dengue.mat.br/informacoes/
- V17: https://github.com/Mosqlimate-project/Data-platform
- V18: https://arxiv.org/html/2410.18945v1
- V19: https://zenodo.org/records/13328231
- V20: https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue
- V21: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land?tab=overview
- [L]: `PROJECT.md`, `README.md` e `baixar.py` do projeto

---
*Pitfalls research for: previsão semanal de dengue nos municípios do RJ*
*Researched: 2026-12-28*
