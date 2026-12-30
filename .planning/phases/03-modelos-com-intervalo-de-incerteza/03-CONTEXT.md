# Phase 3: Modelos com intervalo de incerteza - Context

**Gathered:** 2026-12-29
**Status:** Ready for planning

<domain>
## Phase Boundary

Comparar LightGBM e AutoARIMA com as três referências da fase 2, com a mesma avaliação, e medir se tratar o atraso e usar o clima reduz o erro (MODEL-01 a MODEL-07). Tabelas finais por município e por faixa, README e o comando que refaz tudo ficam para a fase 4.

**Autorização:** a usuária aprovou as decisões abaixo. Push não está incluído. Instalar o modelo no mini PC exige autorização dela na execução.

</domain>

<decisions>
## Implementation Decisions

### Modelo escolhido
- **D-01:** LightGBM e AutoARIMA disputam nas temporadas anteriores ao teste, e o vencedor é "o modelo escolhido" daquela temporada. A versão (com ou sem clima, com ou sem tratamento do atraso) também é escolhida ali. O escolhido pode mudar de uma temporada para outra.
- **D-02:** A tabela do teste mostra os dois modelos e as três referências, mesmo que o escolhido perca. Escolher pelo resultado do teste é proibido.

### Escolha de parâmetros e variáveis (MODEL-03)
- **D-03:** A escolha é refeita para cada temporada de teste, com as três temporadas anteriores e só com o que se sabia na data. Para 2024-25, são 2021-22, 2022-23 e 2023-24. Um registro mostra o que foi usado em cada uma.

### Atraso (MODEL-05)
- **D-04:** O tratamento supõe sempre a curva central, nos três cenários. Esse é o resultado que conta, comparado com não tratar.
- **D-05:** Ao lado sai o tratamento que conhece a curva certa de cada cenário, marcado como limite otimista. Ele só precisa de rodadas extras nos cenários rápido e lento, porque no central os dois são iguais. Não entra na disputa de D-01 nem no critério de D-07.
- **D-06:** Declarar: no cenário central, que dá o número principal, o tratamento acerta a curva da simulação. O ganho medido ali é otimista.

### Critério de "ajuda" (MODEL-05 e MODEL-06)
- **D-07:** Clima ou tratamento do atraso "ajuda" só se o erro (WIS em log) cair nas três temporadas, no cenário central. Se cair em uma ou duas, o texto diz "inconclusivo". Se não cair em nenhuma, "não ajudou".

### Uso do teste
- **D-08:** O primeiro resultado do teste vale, mesmo negativo. Depois dele, só se corrige defeito de código, com registro. Uma melhoria sai como versão posterior, ao lado da primeira.

### Simulações
- **D-09:** O modelo escolhido roda com as 10 sementes do protocolo. O outro modelo e as comparações de clima e de atraso rodam com 3. Toda comparação usa as mesmas sementes dos dois lados.
- **D-10:** A forma do AutoARIMA é escolhida uma vez por temporada e município. Os dados novos entram toda semana.

### Teste real
- **D-11:** O modelo escolhido entra na previsão semanal do mini PC nesta fase, assim que for congelado. Grava em arquivo separado, e uma falha dele não pode afetar a coleta nem as referências. Semana perdida é lacuna e não se refaz.

### Padrões informados à usuária e aceitos
- **D-12:** As regras dos modelos vão para um arquivo novo, versionado, com commit anterior ao primeiro erro calculado no teste. `protocolo.toml` não muda. Sem push, a data do commit é a da máquina local.
- **D-13:** A cobertura dos intervalos sai antes e depois da calibração, que só usa erros já observáveis na data (MODEL-04).
- **D-14:** Só entra clima observado, com a folga de 14 dias já aplicada no código. Previsão do tempo fica fora. Declarar que o clima antigo só existe na versão atual.
- **D-15:** A doença é parâmetro (MODEL-07). Pedir chikungunya produz um aviso de que não há modelo treinado.
- **D-16:** A fase avança enquanto a fase 2 espera as conferências de 2027-01-05 e 2027-01-12.
- **D-17:** Seguem valendo as decisões da fase 2: alvo `casos`, cenário central como principal, WIS em log com o WIS em casos ao lado, WIS relativo pela razão das somas e nenhum resultado no Git antes da licença.

### Claude's Discretion
A usuária não foi perguntada sobre estes pontos e pode mudar qualquer um:
- Atributos, defasagens, escala do alvo no treino e grade de parâmetros do LightGBM.
- Frequência de reajuste do LightGBM. A pesquisa sugere 4 semanas.
- Método de tratamento do atraso. A divisão pela fração vista foi só um exemplo didático na conversa.
- Método e agrupamento da calibração.
- Quais 3 sementes usar, fixadas antes da rodada, e quantas usar na disputa de D-01. O critério da disputa também precisa ser fixado antes; o padrão é o WIS em log no cenário central.
- Como corrigir valores negativos e quantis cruzados.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Escopo e decisões
- `.planning/PROJECT.md`: restrições de publicação, segurança, Git e ambiente
- `.planning/REQUIREMENTS.md`: MODEL-01 a MODEL-07 e RES-01
- `.planning/ROADMAP.md`, Phase 3: critérios de sucesso e dependências
- `.planning/phases/01-base-nica/01-CONTEXT.md`: decisões da base, da população e do clima
- `.planning/phases/02-refer-ncias-e-avalia-o-no-tempo/02-CONTEXT.md`: alvo, atraso, horizonte, métricas e teste real
- `.planning/phases/02-refer-ncias-e-avalia-o-no-tempo/02-VERIFICATION.md`: o que foi verificado e o que está pendente
- `protocolo.toml`: regras congeladas da avaliação

### Pesquisa
- `.planning/research/SUMMARY.md`: contradições 5, 9, 14, 15 e 17, sobre modelos e versões
- `.planning/research/STACK.md`: LightGBM, StatsForecast, pandas 2.3.3, calibração e cuidados com o `uv`
- `.planning/research/PITFALLS.md`: vazamento, colunas proibidas, cobertura em contagens e custo dos reajustes
- `.planning/research/ARCHITECTURE.md`: interface dos modelos e atributos por data

As decisões acima valem mais que a pesquisa quando houver diferença.

### Locais, fora do Git
- `dados/notas-locais.md`: caminhos, acesso ao mini PC e instalação. Não copiar o conteúdo para `.planning/`

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `previsao/arquivo.py`: `Arquivo.valor`, `serie` e `clima` dão o que se sabia em `t`; `com()` troca cenário e semente sem reler os arquivos. `total` serve só para pontuar
- `previsao/atraso.py`: `curva(protocolo, cenario)` dá a fração vista em cada idade
- `previsao/referencias.py`: `Referencias.prever` devolve linhas com ponto e 9 quantis, formato que os modelos podem seguir
- `previsao/metricas.py`: WIS, cobertura e razão das somas
- `previsao/avaliar.py`: datas por alvo, rodadas em vários processos e gravação só no fim
- `tests/test_vazamento.py`: base para o teste de vazamento dos modelos

### Established Patterns
- O código atual usa biblioteca padrão e DuckDB. LightGBM, StatsForecast, NumPy e pandas são dependências novas, e a instalação conjunta no Python 3.14 não foi testada
- `UV_PROJECT_ENVIRONMENT=.venv` antes de qualquer comando `uv`
- Saída com proveniência; código não commitado é recusado
- Resultados em `dados/`, fora do Git

### Integration Points
- `previsao/avaliar.py` depende de `NOMES`: só pontua o caso em que as três referências têm previsão. Incluir modelos não pode mudar os números das referências
- `avaliar.py` aceita as temporadas de teste. A disputa de D-01 precisa de avaliação também em temporadas anteriores, a partir de 2020-21
- `previsao/protocolo.py`: `VIGIADOS` precisa incluir o novo arquivo de regras, e a proveniência precisa registrar commit e hash dele
- `previsao/arquivo.py` lê só dengue, com prefixo fixo. D-15 passa por aí
- `previsao/prever.py` grava o teste real das referências. O modelo precisa de caminho separado (D-11)
- O mini PC usa um clone próprio do código. Mudanças locais não chegam lá sozinhas. A glibc para LightGBM não foi conferida
- As referências completas levaram 548 s em 6 processos. O tempo dos modelos não foi medido: medir uma origem e poucos municípios antes da rodada inteira

</code_context>

<specifics>
## Specific Ideas

- A usuária está aprendendo sobre árvores de decisão, LightGBM e AutoARIMA. Resumos e pontos de revisão devem explicar os termos com exemplos curtos.
- Ela se interessou por escolher o melhor modelo e por conhecer o ganho máximo da correção do atraso. D-01 e D-05 atendem às duas ideias sem usar o teste na escolha.
- Uma árvore tem dificuldade para prever valores muito acima dos vistos no treino. Observar isso na temporada 2023-24.
- As tabelas de erro da fase 2 não foram abertas nesta discussão. Pesquisa e planejamento também não devem usá-las para escolher parâmetros.

</specifics>

<deferred>
## Deferred Ideas

None. A discussão ficou dentro do escopo da fase.

</deferred>

---

*Phase: 3-Modelos com intervalo de incerteza*
*Context gathered: 2026-12-29*
