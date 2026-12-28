# Phase 1: Base única - Context

**Gathered:** 2026-12-28
**Status:** Ready for planning

<domain>
## Phase Boundary

Dizer se há dados para testar 2023-24, 2024-25 e 2025-26 e entregar uma base única e conferida dos 92 municípios, com casos, clima e população por semana (DADOS-01 a DADOS-07). Atraso simulado, referências, métricas e modelos ficam para as fases 2 e 3.

**Autorização:** a usuária aprovou a discussão e o planejamento. Executar e iniciar qualquer download dependem de novo pedido dela. Push também.

</domain>

<decisions>
## Implementation Decisions

### Seguir ou parar (DADOS-02)
- **D-01:** O projeto segue se pelo menos 83 dos 92 municípios (90%) passarem. Um município passa quando tem 2023-24, 2024-25 e 2025-26 com até 2 semanas ausentes em cada uma e também 2020-21, 2021-22 e 2022-23, para treinar, com a mesma tolerância. As temporadas de treino foram confirmadas pela usuária em 2026-12-28, antes do relatório. O corte é escolha do projeto, sem referência externa.
- **D-02:** Quem não passar continua na base, marcado. Não é excluído.
- **D-03:** Se menos de 83 passarem, o trabalho para e a usuária decide. O critério não muda depois de ver o relatório.
- **D-04:** O relatório sai antes de começar o clima, a população e a conferência. O pedido de licença não precisa esperar.

### Coleta do clima (DADOS-03)
- **D-05:** A coleta roda no mini PC (acesso em `dados/notas-locais.md`), não neste computador.
- **D-06:** O `.env` com a chave já está no mini PC desde 2026-12-28, colocado a pedido da usuária. O agente não exibe a chave nem a grava em log, manifesto ou commit.
- **D-07:** A coleta é do clima semanal (`climate-weekly`), escolha da usuária em 2026-12-28 no lugar do diário. Ela retoma de onde parou, espera 62 s no 429 e não pode atrapalhar a cópia semanal de terça às 12h.
- **D-08:** O período é o mesmo do histórico de casos, desde 2010.

### Conferência com outras fontes (DADOS-06)
- **D-09:** Casos: Rio de Janeiro, Volta Redonda e Natividade, em 2024 e 2025, contra o SINAN.
- **D-10:** Clima: os mesmos municípios e anos, comparados por semana, contra a estação do INMET mais próxima que tenha dados. Registrar qual estação e a distância. Não foi verificado se há estação em cada município.
- **D-11:** A conferência registra as diferenças. Ela não corrige a base nem para o projeto sozinha; diferença grande vai para a usuária decidir.

### Pedido de licença (DADOS-07)
- **D-12:** Duas mensagens, uma para o InfoDengue e outra para o Mosqlimate, cada uma pedindo três permissões separadas: (a) tabelas de erro e gráficos; (b) base derivada; (c) dados brutos. A resposta pode ser diferente para cada item.
- **D-13:** O agente redige; a usuária revisa e envia. Nenhum envio pelo agente. O texto passa pela skill `humanizador-ptbr`.

### Claude's Discretion
Escolhas propostas por Claude, com base na pesquisa. A usuária não foi perguntada sobre elas e pode mudar qualquer uma:
- Semana ausente fica vazia e marcada, nunca vira zero. Zero informado continua zero, com o aviso de que pode ser falta de notificação.
- Chave da base: código IBGE e `data_iniSE`. A SE 53 aparece em 2014, 2020 e 2025.
- População: estimativas e Censo do IBGE. Cada semana usa a última população publicada até aquela data, sem interpolar com dado futuro. A coluna `pop` do InfoDengue serve só para conferir.
- Da API de casos, a base usa `casos`. `casprov` entra só no relatório, para comparar por ano. `casos_est`, `Rt`, `nivel` e afins ficam fora.
- O histórico entra como modo novo do `baixar.py`, sem mudar o modo `semanal`, que o mini PC executa.
- Relatório e base ficam em `dados/`, fora do Git.
- O caminho das cópias semanais é configurável, porque elas estão no mini PC e no disco de backup, não em `dados/brutos/` do computador de trabalho.
- Bibliotecas, formato dos arquivos e organização dos módulos: seguir a síntese da pesquisa.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Escopo e decisões
- `.planning/PROJECT.md`: restrições, fatos medidos e suposições
- `.planning/REQUIREMENTS.md`: DADOS-01 a DADOS-07
- `.planning/ROADMAP.md`, Phase 1: critérios de sucesso, ordem e ponto de decisão
- Issue 6: https://github.com/isabelacarone/isabelacarone.github.io/issues/6 (origem do escopo; a parte da fila está vencida)

### Pesquisa
- `.planning/research/SUMMARY.md`: contradições entre as pesquisas e resolução proposta
- `.planning/research/PITFALLS.md`: colunas proibidas, SE 53, anos sem população no IBGE e licenças encontradas
- `.planning/research/ARCHITECTURE.md`: tabela com versões, estrutura de pastas e estimativa da coleta de clima
- `.planning/research/STACK.md`: versões das bibliotecas e cuidados com o `uv`

### Código
- `baixar.py`, `medir_casos.py`, `medir_clima.py`, `municipios_rj.csv`
- `README.md`: o que já foi dito em público sobre os dados

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `baixar.py`, `casos()`: já aceita anos e lista de municípios. Hoje baixa dengue e chikungunya juntas
- `baixar.py`, `buscar()`: tentativas, intervalo entre pedidos e espera de 62 s no 429
- `baixar.py`, `salvar()`: grava com modo `x` e devolve hash e horário para o manifesto
- `municipios_rj.csv`: os 92 códigos e nomes

### Established Patterns
- Cada download cria uma pasta datada, e nada é sobrescrito
- Pasta sem `manifesto.json` é download incompleto e fica de fora
- A API do InfoDengue responde 200 mesmo com erro; a checagem do cabeçalho já existe
- Os scripts atuais usam só a biblioteca padrão

### Integration Points
- `clima()` está fixa em 3 municípios e 2 anos, e uma falha perde a execução inteira. Precisa ser ampliada para D-05 a D-08
- O mini PC tem só `baixar.py`, `municipios_rj.csv` e `dados/`. Rodava Python 3.14.4 em 2026-12-28
- O agendamento `previsao-dengue-semanal.timer` usa o `baixar.py` do mini PC. Atualizar esse arquivo não pode quebrar a coleta
- As coletas de clima feitas no mini PC precisam chegar ao computador de trabalho. A tarefa atual do Windows copia só `infodengue-semanal`

</code_context>

<specifics>
## Specific Ideas

- O histórico de casos é urgente: a API sobrescreve, e a cópia semanal só cobre do penúltimo ano em diante.
- O clima semanal pede cerca de 280 páginas, ou meia hora no limite observado (cálculo, não medido). O endpoint não informa o dia de início da semana nem quantos dias entraram em cada uma. O clima diário de 3 municípios, já baixado pela sonda, serve para conferir isso.
- Conferir na documentação original se o clima é ERA5 ou ERA5-Land, antes de repetir o nome no README.

</specifics>

<deferred>
## Deferred Ideas

- Atualizar o clima toda semana pelo mini PC: útil para o teste real, a decidir na fase 2.
- Clima diário dos 92 municípios (cerca de 10 horas): trocado pelo semanal.
- Conferir o total anual dos 92 municípios com o SINAN: opção não escolhida nesta fase.

</deferred>

---

*Phase: 1-Base única*
*Context gathered: 2026-12-28*
