# Phase 2: Referências e avaliação no tempo - Context

**Gathered:** 2026-12-29
**Status:** Ready for planning

<domain>
## Phase Boundary

Medir quanto erram três referências simples (última semana, mesma semana do ano anterior e média histórica) quando a previsão só usa o que se sabia na data. A medida é feita no passado, com atraso simulado, e no teste real, com as cópias semanais (AVAL-01 a AVAL-07). LightGBM, AutoARIMA, correção do atraso e ganho do clima ficam para a fase 3. README e tabelas finais ficam para a fase 4.

**Autorização:** a usuária aprovou as decisões abaixo. Isso não inclui push. Mudança no servidor (coleta, agendamento) só na execução da fase.

</domain>

<decisions>
## Implementation Decisions

### Alvo
- **D-01:** O alvo é `casos` (notificados). `casprov` não entra como alvo nem como atributo. A decisão fecha a pendência deixada pela fase 1. Declarar a limitação: os arquivos públicos do SINAN não trazem descartados, então o alvo não foi conferido contra eles.

### Atraso simulado (AVAL-02)
- **D-02:** Três curvas de atraso: rápida, central e lenta. As mesmas curvas valem para os 92 municípios. O resultado com dados revisados sai junto, marcado como otimista, e não conta como um dos três cenários.
- **D-03:** A curva central dá o número principal. As outras duas saem ao lado, sempre.
- **D-04:** As curvas são premissa e não mudam quando as cópias semanais mostrarem o atraso real. O atraso medido é publicado à parte, a partir de umas 10 cópias.
- **D-05:** Curvas, premissas, sementes, faixas (D-09 e D-10) e escala principal (D-07) vão para um arquivo versionado no Git, com commit anterior ao primeiro cálculo de erro.

### Horizonte
- **D-06:** A previsão sai na terça. "1 semana à frente" é a semana em andamento, que termina no sábado seguinte. O horizonte conta do sábado da última semana completa, mesmo que ela ainda não esteja na API. A regra é a mesma no passado e no teste real.

### Métricas e faixas (AVAL-06, prepara RES-02)
- **D-07:** O resumo dos 92 usa o WIS em `log(casos + 1)`. O WIS em casos sai ao lado, com e sem a capital.
- **D-08:** O WIS relativo é a razão das somas, com "última semana" no denominador.
- **D-09:** Faixas de população: até 20 mil; 20 a 100 mil; 100 a 500 mil; mais de 500 mil habitantes. A última tem poucos municípios, e a tabela precisa dizer quantos.
- **D-10:** Faixas de semanas zeradas: menos de 20%; 20% a 50%; 50% a 80%; 80% ou mais. O percentual é medido em 2020-21, 2021-22 e 2022-23, antes das temporadas de teste.

### Referências (AVAL-04)
- **D-11:** A média histórica usa todas as temporadas anteriores à data da previsão.
- **D-12:** Na SE 53, "mesma semana do ano anterior" é a SE 52. Declarar a regra.

### Teste real (AVAL-07)
- **D-13:** A previsão semanal roda no mini PC, depois da coleta de terça. Uma falha na previsão não pode prejudicar a coleta.
- **D-14:** Semana sem previsão gravada na hora fica registrada como lacuna. Não é refeita depois.
- **D-15:** Uma semana só recebe nota no teste real 10 semanas depois. O prazo é provisório, até as cópias mostrarem quanto os números ainda mudam.
- **D-16:** Uma cópia semanal do clima dos 92 começa nesta fase, no mini PC, em pasta datada e nunca sobrescrita. As referências não usam clima; a cópia serve ao modelo da fase 3.

### Respostas ao checkpoint do 02-01
Respondidas pela usuária em 2026-12-29, antes do commit do protocolo. A numeração é a do checkpoint.
1. **Curvas de atraso:** aprovada a tabela proposta em `02-RESEARCH.md`, "Valores propostos". Os valores continuam sendo premissa (D-04).
2. **Última semana ausente:** simulada só no cenário lento. Se a ausência for comum nas coletas reais, o número principal sai otimista; declarar.
3. **Mediana das referências:** igual ao número visto na data, sem corrigir o atraso.
4. **Push do protocolo:** não. A data do commit fica sendo só a da máquina local.

### Claude's Discretion
A usuária não foi perguntada sobre estes pontos e pode mudar qualquer um:
- Forma do sorteio do atraso. A pesquisa sugere casos vistos que nunca diminuem com a idade da semana e variação extra entre semanas.
- Número de sementes.
- Como cada referência gera os 9 quantis. Só podem entrar erros e casos já conhecidos na data da previsão. Quantis não podem ser negativos nem se cruzar.
- Limite das faixas: cada uma inclui o valor de baixo e exclui o de cima. A população é a última publicada antes do início de 2023-24.
- Organização dos módulos, formato dos arquivos e forma de instalar o projeto no mini PC.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Escopo e decisões
- `.planning/PROJECT.md`: restrições de publicação, segurança, Git e ambiente
- `.planning/REQUIREMENTS.md`: AVAL-01 a AVAL-07, RES-02 e a lista dos 9 quantis
- `.planning/ROADMAP.md`, Phase 2: critérios de sucesso e dependências
- `.planning/phases/01-base-nica/01-CONTEXT.md`: decisões da base, da população e da coleta
- `.planning/phases/01-base-nica/01-DECISAO.md`: a fonte preenche com zero as semanas sem registro
- `.planning/phases/01-base-nica/01-VERIFICATION.md`: defeitos conhecidos em `baixar.py`, `baixar_clima.py` e `base.py`

### Pesquisa
- `.planning/research/SUMMARY.md`: contradições entre as pesquisas e resolução proposta
- `.planning/research/PITFALLS.md`, pitfalls 1 a 7: vazamento, números publicados de atraso, agregação e cobertura em contagens
- `.planning/research/ARCHITECTURE.md`: `ver_em(t)`, versões simuladas, `reference_date` e formato das previsões
- `.planning/research/FEATURES.md`: referências, faixas e métricas
- `.planning/research/STACK.md`: versões das bibliotecas e cuidados com o `uv`

As decisões acima valem mais que a pesquisa quando houver diferença.

### Locais, fora do Git
- `dados/notas-locais.md`: caminhos, acesso ao mini PC e números que esperam a licença. Não copiar o conteúdo para `.planning/`

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `previsao/calendario.py`: `semana_de`, `grade`, `temporada`, `semanas_da_temporada`. Já trata a SE 53
- `previsao/regra.py`: `TEMPORADAS_TESTE` e `TEMPORADAS_TREINO`; as de treino são as mesmas de D-10
- `previsao/base.py`: gera `dados/derivados/base/base.parquet`, com `versao_casos`, `pop_publicada_em` e as marcas de ausência
- `previsao/relatorio_dados.py`: `ler_serie` e `ultima_semana_completa`
- `previsao/clima.py`: `pasta_completa` e `carregar`
- `baixar.py`: `salvar()` grava com modo `x`, útil para a previsão semanal que não pode ser sobrescrita

### Established Patterns
- Downloads em pasta datada; sem `manifesto.json`, a pasta está incompleta e fica de fora
- Derivados em `dados/derivados/`, fora do Git
- Módulos executados com `python -m previsao.<nome>` e testes em `tests/`

### Integration Points
- A base tem uma versão só dos casos. AVAL-01 precisa também ler as cópias semanais, que cobrem do penúltimo ano em diante; o passado mais antigo vem do histórico
- As cópias semanais estão no mini PC e no disco de backup. O caminho precisa ser configurável
- `baixar_clima.py` responde "completo" depois da primeira coleta e não começa outra. D-16 exige mudar isso
- A primeira coleta automática rodou em 2026-12-29 às 12h, com manifesto e os 92 municípios. A semana encerrada no sábado anterior ainda não estava nela. É uma cópia só, em semana de feriado, mas as referências e o atraso simulado precisam funcionar quando a última semana completa está ausente. Ausente não é zero
- O mini PC tem `uv` em `~/.local/bin`
- `baixar.py` não tenta de novo quando a conexão cai durante a leitura
- `base.json` grava o `HEAD` mesmo com mudança não commitada. O registro da avaliação não deve repetir esse defeito

</code_context>

<specifics>
## Specific Ideas

- O leitor é quem abre o repositório e decide se confia no método. Precisa conseguir conferir no Git que as regras vieram antes dos erros.
- O passado simulado nunca é chamado de tempo real.
- Nenhum erro medido, contagem ou tabela de resultado entra em `.planning/` ou no Git enquanto a licença não for confirmada.
- O teste real deve começar assim que as referências funcionarem.

</specifics>

<deferred>
## Deferred Ideas

- Refazer o passado com o atraso medido nas cópias: não faz parte do v1, por D-04.

</deferred>

---

*Phase: 2-Referências e avaliação no tempo*
*Context gathered: 2026-12-29*
