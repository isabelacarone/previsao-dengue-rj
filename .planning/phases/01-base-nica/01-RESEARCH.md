# Phase 1: Base única - Research

**Researched:** 2026-12-28
**Domain:** coleta, conferência e consolidação de dados (dengue, clima, população) dos 92 municípios do RJ
**Confidence:** MEDIUM. Alta para APIs e calendário; baixa para estações do INMET, datas de publicação do IBGE e o critério de contagem do InfoDengue.

Marcação: `[CITED: url]` lido na página citada (lida por ferramenta que resume); `[VERIFIED]` conferido no código, nos cabeçalhos dos arquivos locais ou por cálculo; `[ASSUMED]` não verificado. Nenhum endpoint de dados foi chamado e nada foi instalado.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
**Autorização:** a usuária aprovou só a discussão. Planejar, executar e iniciar qualquer download dependem de novo pedido dela. Push também.

**Seguir ou parar (DADOS-02)**
- **D-01:** O projeto segue se pelo menos 83 dos 92 municípios (90%) passarem. Um município passa quando tem 2023-24, 2024-25 e 2025-26 com até 2 semanas ausentes em cada uma e mais 3 temporadas anteriores para treinar. O corte é escolha do projeto, sem referência externa.
- **D-02:** Quem não passar continua na base, marcado. Não é excluído.
- **D-03:** Se menos de 83 passarem, o trabalho para e a usuária decide. O critério não muda depois de ver o relatório.
- **D-04:** O relatório sai antes de começar o clima, a população e a conferência. O pedido de licença não precisa esperar.

**Coleta do clima (DADOS-03)**
- **D-05:** A coleta roda no mini PC (acesso em `dados/notas-locais.md`), não neste computador.
- **D-06:** O `.env` com a chave já está no mini PC desde 2026-12-28, colocado a pedido da usuária. O agente não exibe a chave nem a grava em log, manifesto ou commit.
- **D-07:** A coleta retoma de onde parou, espera 62 s no 429 e não pode atrapalhar a cópia semanal de terça às 12h.
- **D-08:** O período é o mesmo do histórico de casos, desde 2010.

**Conferência com outras fontes (DADOS-06)**
- **D-09:** Casos: Rio de Janeiro, Volta Redonda e Natividade, em 2024 e 2025, contra o SINAN.
- **D-10:** Clima: os mesmos municípios e anos, contra a estação do INMET mais próxima que tenha dados. Registrar qual estação e a distância. Não foi verificado se há estação em cada município.
- **D-11:** A conferência registra as diferenças. Ela não corrige a base nem para o projeto sozinha; diferença grande vai para a usuária decidir.

**Pedido de licença (DADOS-07)**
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

### Deferred Ideas (OUT OF SCOPE)
- Atualizar o clima toda semana pelo mini PC: útil para o teste real, a decidir na fase 2.
- Conferir o total anual dos 92 municípios com o SINAN: opção não escolhida nesta fase.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Descrição (resumo) | Apoio nesta pesquisa |
|----|--------------------|----------------------|
| DADOS-01 | Histórico de dengue dos 92, desde 2010, datado e com manifesto | Modo `historico`, pasta própria, parâmetros da API |
| DADOS-02 | Relatório por município e decisão de seguir | Calendário, temporadas, regra de D-01 |
| DADOS-03 | Clima diário dos 92, retomável | Endpoint, limites, desenho da coleta |
| DADOS-04 | População por ano, fonte e regra | Tabelas do IBGE, datas de publicação |
| DADOS-05 | Base única por município e semana | Grade de semanas, DuckDB, testes |
| DADOS-06 | Conferência com SINAN e INMET | Campos, combinações a testar, estações |
| DADOS-07 | Pedido de licença e registro | Canais públicos, termos encontrados |
</phase_requirements>

## Atualização de 2026-12-28 (vale sobre o texto abaixo)

O clima é semanal (D-07), pelo endpoint `climate-weekly`, em execução retomável dentro do plano 01-03. O desenho diário, a estimativa de horas e a unidade do systemd descritos em "Pattern 3" não valem mais. As temporadas de treino de D-01 foram confirmadas.

## Summary

A coleta continua só com a biblioteca padrão. A consolidação usa DuckDB e os testes usam pytest. O clima diário aceita no máximo `per_page=100` `[CITED: https://api.mosqlimate.org/docs/datastore/GET/climate/]`, então a estimativa de cerca de 10 horas se mantém. Existe um endpoint semanal com `per_page` até 300 `[CITED: https://api.mosqlimate.org/docs/datastore/GET/climate-weekly/]`, que reduziria a coleta a minutos, mas DADOS-03 pede clima diário: só trocar se a usuária mudar o requisito.

Na conferência com o SINAN não dá para assumir qual data e qual município o InfoDengue usa. O código público aponta município de **notificação** e, por padrão, semana de **notificação**, mas a configuração de produção não foi confirmada. A conferência deve calcular as combinações e relatar qual reproduz melhor `casos` e `casprov`.

**Primary recommendation:** planos nesta ordem: (1) histórico de casos, relatório e ponto de parada; em paralelo, rascunho do pedido de licença; (2) coletor de clima retomável e população; (3) base e testes; (4) conferência SINAN e INMET. Cada download precisa de um checkpoint com autorização da usuária.

## Project Constraints (from CLAUDE.md)

- Menor mudança que resolve, verificada, sem escopo extra. Commits atômicos com mensagem que diz o porquê.
- Antes de qualquer `uv`: `UV_PROJECT_ENVIRONMENT=.venv`.
- Texto em português para gente ler (README, e-mail) passa pela skill `humanizador-ptbr`.
- Marcar o que é comprovado e o que é suposição; mandar perguntas numeradas e de uma vez.
- `.planning/` é público: sem caminhos pessoais, nomes de máquina, chaves ou números medidos fora do README.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|--------------|----------------|-----------|
| Histórico de casos | Coleta no computador de trabalho | — | 92 pedidos, rápido |
| Clima dos 92 | Coleta no mini PC | Cópia de volta e conferência de hash | D-05 |
| População | Coleta no computador de trabalho | — | Poucos pedidos |
| Relatório e base | Processamento local, sem rede | `dados/` | Refazível a partir dos brutos |
| SINAN e INMET | Download autorizado + processamento local | — | Arquivos grandes, leitura em fluxo |
| Licença | Usuária envia | Agente redige | D-13 |

## Standard Stack

| Biblioteca | Versão | Uso | Observação |
|------------|--------|-----|------------|
| Biblioteca padrão (`urllib`, `csv`, `json`, `zipfile`, `hashlib`) | Python 3.14 | Coleta, SINAN, INMET, distâncias | Nada a instalar no mini PC (3.14.4 em 2026-12-28, segundo o CONTEXT) |
| `duckdb` | 2.0.1 | Base, junções, Parquet | Versão da pesquisa anterior `[ASSUMED]` |
| `pytest` (grupo dev) | 9.2.0 | Testes | Idem `[ASSUMED]` |

pandas, NumPy, LightGBM e StatsForecast ficam para as fases 2 e 3. Só a biblioteca padrão também daria conta do volume (dezenas de milhares de linhas); DuckDB segue a síntese da pesquisa.

```bash
export UV_PROJECT_ENVIRONMENT=.venv
uv init --bare --python 3.14
uv add "duckdb==2.0.1"
uv add --dev "pytest==9.2.0"
```

## Package Legitimacy Audit

`slopcheck` não foi executado (instalar pacotes não estava autorizado). Os dois ficam `[ASSUMED]`; o planner põe um `checkpoint:human-verify` antes do primeiro `uv add`.

| Package | Registry | Source Repo | slopcheck | Disposition |
|---------|----------|-------------|-----------|-------------|
| duckdb | PyPI | github.com/duckdb/duckdb `[ASSUMED]` | não rodado | Checkpoint |
| pytest | PyPI | github.com/pytest-dev/pytest `[ASSUMED]` | não rodado | Checkpoint |

Idade e downloads não foram consultados.

## Architecture Patterns

### Fluxo

```
InfoDengue --baixar.py historico--> dados/brutos/infodengue-historico/<data>/
   --> relatorio (grade de semanas) --> >= 83 passam? --não--> parar (D-03)
                                              | sim
Mosqlimate --coletor no mini PC--> brutos/mosqlimate-clima-92/<data>/ --cópia + hash--+
IBGE -------------------------> brutos/ibge-populacao/<data>/ ------------------------+--> base.parquet
SINAN, INMET (autorizados) --> brutos/ --> conferência (lê a base, não a altera)
```

### Estrutura

```
baixar.py            # ganha "historico" (e "populacao"); "semanal" intocado
baixar_clima.py      # novo; importa buscar/chave de baixar.py
previsao/            # calendario.py, relatorio_dados.py, base.py, conferir.py
tests/               # dados sintéticos; sem rede e sem dados/
dados/brutos|derivados/
```

Arquivo separado para o clima evita mexer no `baixar.py` que o agendamento semanal executa.

### Pattern 1: histórico de casos (DADOS-01)
- Parâmetros: `geocode, disease, format=csv, ew_start=1, ew_end=53, ey_start=2010, ey_end=<ano atual>`; `ew` vai de 1 a 53 `[CITED: https://info.dengue.mat.br/services/api/doc]`.
- `casos()` baixa dengue e chikungunya: acrescentar um argumento de doenças com o padrão atual, e o histórico passa só dengue. Um pedido por vez.
- `casos` = notificados por semana, atualizados retroativamente; `casprov` = casos menos descartados; `data_iniSE` = primeiro dia da semana `[CITED: https://api.mosqlimate.org/docs/datastore/GET/infodengue/]`.
- O CSV local já traz `casos`, `casprov`, `casconf` e `pop` `[VERIFIED: cabeçalho local]`, então o relatório não precisa de outra coleta.
- A data dessa pasta é a "versão" do histórico para a fase 2. Registrar no manifesto.

### Pattern 2: calendário e temporadas (DADOS-02, DADOS-05)
Semana de domingo a sábado; a SE 1 é a que contém 4 de janeiro (equivale a ter 4 dias ou mais em janeiro) `[ASSUMED]`. O cálculo com essa regra dá SE 53 em 2014, 2020 e 2025 `[VERIFIED]`, e a SE 53/2025 vai de 28/12/2025 a 03/01/2026 `[CITED: https://portal.saude.sp.gov.br/resources/cve-centro-de-vigilancia-epidemiologica/publicacoes/se2025.pdf]`.

```python
def inicio_se1(ano):                      # domingo da SE 1
    j = date(ano, 1, 4)
    return j - timedelta((j.weekday() + 1) % 7)
```

| Temporada (SE 41 a SE 40) | Início | Fim | Semanas |
|---|---|---|---|
| 2020-21 | 2020-10-04 | 2021-10-09 | 53 |
| 2021-22 | 2021-10-10 | 2022-10-08 | 52 |
| 2022-23 | 2022-10-09 | 2023-10-07 | 52 |
| 2023-24 | 2023-10-08 | 2024-10-05 | 52 |
| 2024-25 | 2024-10-06 | 2025-10-04 | 52 |
| 2025-26 | 2025-10-05 | 2026-10-10 | 53 |

`[VERIFIED: cálculo]` A grade vai de 2010-01-03 até a última SE completa; 2009 não entra. Semana ausente = linha da grade sem linha na API.

**Ambiguidade em D-01, a fechar antes de rodar o relatório:** "mais 3 temporadas anteriores" não diz quais nem com que tolerância. Recomendação: 2020-21, 2021-22 e 2022-23, com até 2 ausentes cada (o mesmo corte). Fixar em código e teste antes do download, por causa de D-03. Um repositório de terceiro, visto só no resumo de busca, diz que 2021 está quase vazio na fonte `[ASSUMED]`; o relatório deve mostrar ausentes e zeradas por temporada, para isso aparecer.

O relatório traz, por município: anos existentes; semanas esperadas, presentes, ausentes e zeradas por temporada; `casos` e `casprov` somados por ano da SE; `passa` (sim/não) com o motivo; no topo, a contagem e a decisão. Lista de municípios sem resposta válida aparece como reprovados, nunca some da tabela.

### Pattern 3: clima retomável (DADOS-03)

Endpoint `https://api.mosqlimate.org/api/datastore/climate/` `[VERIFIED: baixar.py]`:

| Item | Valor |
|---|---|
| Parâmetros | `page`, `per_page` (até 100), `start`, `end` (AAAA-MM-DD), `geocode`, `uf`, `precip_fixed` (padrão `true`) `[CITED]` |
| Campos | `date`, `geocodigo`, `temp_{min,med,max}` (°C), `precip_{min,med,max,tot}` (mm), `pressao_{min,med,max}` (atm), `umid_{min,med,max}` (%) `[CITED]`; a resposta também traz `epiweek` `[VERIFIED: arquivo local]` |
| Limite de período e de pedidos | A página não informa `[CITED]`. O projeto observou bloqueio após cerca de 10 pedidos `[VERIFIED: baixar.py]` |
| Fonte | A página nomeia ERA5-Land, e a introdução dela fala em "Copernicus ERA5" `[CITED: https://api.mosqlimate.org/docs/datastore/GET/climate/]` |
| Precipitação | Houve erro de ETL; `precip_fixed=true` devolve o corrigido; após 2026-08-01 os dois modos coincidem `[CITED]` |

Volume: cerca de 6.200 dias desde 2010, 63 páginas por município, cerca de 5.800 pedidos; a 10 por 62 s, cerca de 10 horas `[ASSUMED]` (depende do limite observado). `uf=RJ` não reduz o número de páginas.

O endpoint semanal (`climate-weekly`, `start`/`end` em AAAASS, `precip_tot_sum`, médias de temperatura, umidade; sem pressão na lista lida) daria umas 280 páginas `[CITED + cálculo]`. Não informa o dia de início da semana nem quantos dias entraram em cada uma.

Desenho:
1. Na primeira execução, gravar `plano.json` na pasta datada: `start`, `end` (um sábado com 7 dias ou mais de idade), `per_page`, `precip_fixed=true` e municípios. Retomar sempre com o plano gravado; `end` móvel desloca a paginação.
2. Começar pelos 3 municípios da conferência.
3. Cada página: baixar, validar (JSON, `items`, `pagination.total_pages`), gravar em `.tmp`, renomear (sem sobrescrever) e anexar url, bytes, sha256 e horário a `parcial.jsonl`. Página sem registro é baixada de novo.
4. `manifesto.json` só no fim, depois de conferir por município: linhas = `total_items`, datas únicas, dias faltantes listados. Sem manifesto, o resto do projeto ignora a pasta (padrão atual).
5. Ao reiniciar, procurar a pasta com `plano.json` e sem manifesto.
6. Pasta de fonte nova (`mosqlimate-clima-92`), para não mudar o que `medir_clima.py` lê. Vale o mesmo para `infodengue-historico`.

Convivência com a cópia semanal: os hosts são diferentes (`info.dengue.mat.br` e `api.mosqlimate.org`), então não há disputa de limite esperada `[ASSUMED]`. Por segurança, o coletor dorme na terça entre 11h30 e 12h30, no fuso do servidor (conferir qual é). Atualizar arquivos no servidor sem editar o `baixar.py` em uso, se possível.

Execução `[ASSUMED]`, conferir no servidor:
```bash
loginctl show-user "$USER" -p Linger   # precisa ser yes
systemd-run --user --unit=coleta-clima --working-directory="<pasta do projeto>" \
  -p Restart=on-failure -p RestartSec=300 python3 baixar_clima.py
journalctl --user -u coleta-clima -f
```
Unidade transitória não volta após reboot; rodar o comando de novo retoma.

Volta dos resultados: a tarefa diária existente copia só `infodengue-semanal`. Ao terminar, copiar a pasta com `scp -r` para `dados/brutos/` e rodar uma checagem de sha256 contra o manifesto. Copiar só pasta com manifesto. O `.env` nunca vem junto.

### Pattern 4: população (DADOS-04)

| Dado | Onde | Confiança |
|---|---|---|
| Estimativas anuais | Agregado 6579, variável 9324. Sem 2007, 2010, 2022 e 2023 `[CITED: https://sidra.ibge.gov.br/pesquisa/estimapop]` | tabela MEDIUM, variável LOW |
| Censo 2022 | Agregado 4714, variável 93 `[CITED: https://apisidra.ibge.gov.br/values/t/4714/n6/all/v/93/p/2022]` | MEDIUM |
| Censo 2010 | Agregado 202 (ou 1378/1309), variável e totais a confirmar nos metadados `[ASSUMED]` | LOW |

Forma da URL `[ASSUMED]` para município do RJ (documentação oficial respondeu 403):
```
https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/2009|2011-2021|2024-2026/variaveis/9324?localidades=N6[N3[33]]
```
Codificar `|`, `[` e `]`. Metadados em `/agregados/<id>/metadados` e `/periodos`.

Regra: tabela versionada no Git `ano_referencia, tipo, publicado_em, url_fonte` (datas, não valores de casos). Cada semana usa a publicação mais recente com `publicado_em <= data_iniSE`. A estimativa de **2009 é obrigatória**, porque cobre 2010 até sair o Censo.

| Publicação | Data | Estado |
|---|---|---|
| Censo 2022, primeiros resultados | 28/06/2023 | `[CITED: https://www.ibge.gov.br/novo-portal-destaques/37016-ibge-divulgara-em-28-de-junho-os-primeiros-resultados-de-populacao-e-domicilios-do-censo-demografico-2022.html]` |
| Lista municipal de 2023 (base no Censo, com ajustes) | 31/08/2023 | resumo de busca; ver https://biblioteca.ibge.gov.br/visualizacao/livros/liv102024.pdf `[ASSUMED]` |
| Estimativas 2026 | 28/08/2026 | `[CITED: https://sintse.tse.jus.br/documentos/2026/Ago/28/diario-oficial-da-uniao-secao-1/ibge-portaria-no-1-649-de-27-de-agosto-de-2026-divulga-as-estimativas-da-populacao-para-estados-e]` |
| Estimativas 2009, 2011-2021, 2024, 2025 e Censo 2010 | em geral fim de agosto; Censo 2010 em novembro de 2010 | `[ASSUMED]`: a tarefa precisa confirmar cada data no DOU ou no IBGE |

Revisões: a API devolve o valor atual, que pode ter sido retificado depois da publicação `[ASSUMED]`. Guardar o download datado e declarar isso. A lista de 2023 não está na tabela 6579; decidir se entra (recomendação: não, manter o Censo 2022 até a estimativa de 2024, e declarar).

### Pattern 5: base (DADOS-05)
Uma linha por `geocodigo` × semana da grade (92 × grade), com `LEFT JOIN`. Colunas: `geocodigo, data_iniSE, se, temporada, casos (nulo se ausente), ausente, passa_d01, temp_*, precip_tot, umid_*, dias_clima, pop, pop_ano_ref, pop_publicada_em`. Agregação semanal: média para temperatura e umidade, soma para chuva; com menos de 7 dias, clima nulo e `dias_clima` registrado (escolha do projeto). Conferir a semana calculada contra `epiweek` do clima e `SE` dos casos. Gravar Parquet em `dados/derivados/`, recriado a cada execução.

### Pattern 6: conferência de casos com o SINAN

- Fonte: https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue, atualizada semanalmente, arquivos anuais nacionais; licença CC BY-ND 3.0 no rodapé `[CITED]`.
- URL direta em `https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/`, com `json/DENGBR11.json.zip` e `xml/DENGBR18.xml.zip` vistos no portal `[CITED]`; o CSV seria `csv/DENGBR24.csv.zip` `[ASSUMED]`.
- Tamanhos relatados por terceiro em 11/2026: 24 = 187 MB, 25 = 42 MB, 26 = 16 MB compactados (https://github.com/luigi-gasparetti/sentinela-sp/issues/37) `[ASSUMED]`. Pela semana de sintomas, casos do fim de 2025 notificados em 2026 estão no arquivo 26.
- Dicionário: `.../SINAN/Dengue/dic_dados_dengue.pdf`. `DT_NOTIFIC`/`SEM_NOT` (notificação), `DT_SIN_PRI`/`SEM_PRI` (primeiros sintomas), `ID_MUNICIP` (unidade notificadora), `ID_MN_RESI` (residência, 6 dígitos) `[CITED: https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/dic_dados_dengue.pdf]`. Comparar os 6 primeiros dígitos do geocódigo.
- Descartado: `CLASSI_FIN = 5` no dicionário do Sinan Online de 2015 (https://portalsinan.saude.gov.br/images/documentos/Agravos/Dengue/DIC_DADOS_ONLINE.pdf) e no código do InfoDengue `[CITED]`. O dicionário mais novo lista "2 Descartado" nesse campo, o que conflita: contar os valores distintos antes de filtrar.
- **Manter os descartados**: `casos` inclui todos os notificados; `casprov` os tira.
- O InfoDengue grava `ID_MUNICIP` como município do caso `[CITED: https://raw.githubusercontent.com/AlertaDengue/AlertaDengue/main/AlertaDengue/ingestion/sinan_specs.py]`, e o AlertTools usa por padrão a semana de notificação, com opção por sintomas `[CITED: https://raw.githubusercontent.com/AlertaDengue/AlertTools/master/R/alert_functions.R e .../R/get_timeseries.R]`. Não confirmado que a produção roda assim.
- Fazer: ler o zip em fluxo, filtrar os 3 municípios nos dois campos, e tabelar por semana as 4 combinações (notificação ou sintomas × `ID_MUNICIP` ou `ID_MN_RESI`), com e sem descartados. Relatar diferença total, erro absoluto médio semanal e a combinação mais próxima, com a data das duas cópias.
- O SINAN não entra na base.

### Pattern 7: conferência do clima com o INMET

- Fonte: https://portal.inmet.gov.br/dadoshistoricos, um ZIP por ano (`/uploads/dadoshistoricos/AAAA.zip`), estações automáticas, 2000 a 2026; a página não traz licença `[CITED]`.
- Horários em UTC; lacunas como 9999, "Null" ou vazio `[CITED: https://portal.inmet.gov.br/noticias/saiba-como-acessar-os-dados-meteorol%C3%B3gicos-dispon%C3%ADveis-no-site-do-inmet]`. Dados automáticos são brutos.
- Formato interno `[ASSUMED]`: um CSV por estação, `latin-1`, separador `;`, vírgula decimal, cabeçalho com UF, código, latitude e longitude, ausente também como -9999.
- Lista oficial: https://portal.inmet.gov.br/paginas/catalogoaut (tabela não veio na leitura).

Candidatas, com distância em linha reta a partir de um ponto aproximado da sede `[ASSUMED]`:

| Município | Candidata | Distância aprox. | Ressalva |
|---|---|---|---|
| Rio de Janeiro | A652 Forte de Copacabana (-22,988; -43,191) | 9 km | A627 Niterói fica a distância parecida, mas em outro município |
| Volta Redonda | A609 Resende (-22,451; -44,445) | 36 km | A626 Rio Claro pode ser mais próxima; sem coordenadas |
| Natividade | A604 Cambuci (-21,588; -41,958) | 61 km | Pode haver estação mais próxima não listada |

Coordenadas do catálogo via resumo de busca `[ASSUMED]`. **Não fixar estação no código**: ler latitude e longitude dos cabeçalhos do próprio ZIP, ordenar por haversine e pegar a mais próxima com cobertura suficiente (por exemplo, 80% dos dias). No Rio, preferir estação dentro do município.

Agregação: dia em UTC (o fuso do diário do Mosqlimate não é informado) `[ASSUMED]`; chuva somada, temperatura e umidade por média; dia válido com 20 horas ou mais (escolha do projeto). Comparar diário e semanal: viés, erro absoluto médio, correlação. Pressão fica fora (unidades e altitude diferentes). Anos civis 2024 e 2025. ERA5-Land é média de grade e a estação é um ponto; diferença não é erro por si.

### Pedido de licença (DADOS-07)

| Destino | Canal público | Fonte |
|---|---|---|
| InfoDengue | alerta_dengue@fiocruz.br | material InfoDengue na TGHN, https://media.tghn.org/medialibrary/2026/01/Pathfinder_InfoDengue.pdf `[CITED, resumo de busca]`; a página https://info.dengue.mat.br/informacoes/ convida a escrever à equipe, sem endereço |
| Mosqlimate | mosqlimate@gmail.com (há também Discord) | `[CITED: https://sprint.mosqlimate.org/instructions/]` |

Termos: nenhuma licença de dados nas páginas do InfoDengue e da API do Mosqlimate `[CITED]`. O "CC BY 4.0" no topo de https://arxiv.org/html/2410.18945 é do artigo, não dos dados. Citação sugerida pelo InfoDengue: DOI 10.1016/j.respe.2018.05.408.

Entregáveis: dois rascunhos em `dados/licenca/` (podem levar assinatura); um registro público curto com data de envio e, por item (a), (b), (c), "sim", "não" ou "sem resposta". Opcional, a critério da usuária: perguntar ao InfoDengue qual data e qual município definem `casos`.

## Don't Hand-Roll

| Problema | Não construir | Usar |
|---|---|---|
| Junção e Parquet | Junções em dicionários | DuckDB |
| Retentativas e 429 | Outro cliente HTTP | `buscar()` atual |
| Manifesto e gravação imutável | Novo formato | `salvar()` e `manifesto.json` |
| Ler SINAN grande | Carregar tudo em memória | `zipfile` + `csv` em fluxo |
| Agendador próprio | Laço residente com cron caseiro | `systemd-run --user` |

## Common Pitfalls

1. **HTTP 200 com erro no InfoDengue.** Manter a checagem de cabeçalho `[VERIFIED: baixar.py]`; conferir também o geocódigo pedido e datas únicas.
2. **Falha no meio das 10 horas.** `buscar()` não trata `ConnectionResetError` nem leitura incompleta `[VERIFIED: baixar.py]`; a retomada e `Restart=on-failure` cobrem.
3. **Chave.** Só no cabeçalho HTTP; nunca em URL, log, `plano.json` ou manifesto. Teste que procura o valor falso da chave nos arquivos gravados.
4. **Zero x ausente.** `COALESCE(casos, 0)` é proibido.
5. **Semana 53.** Nada de `SE + 1` ou 52 semanas fixas; 2025-26 tem 53.
6. **`pop` do InfoDengue** e colunas derivadas entrando na base. Usar lista de colunas permitidas.
7. **População do futuro.** Semana antes da data de publicação não vê o número.
8. **Mudar o que já roda.** Não alterar o modo `semanal`; testar `baixar.py semanal` com `buscar` simulado antes de copiar ao servidor.
9. **Afirmar "ERA5" no README.** Trocar por "ERA5-Land, segundo a documentação do Mosqlimate".
10. **Critério ajustado depois do relatório** (D-03). Commit da regra antes do download.

## Code Examples

```python
# gravação retomável: só conta a página renomeada E registrada
def gravar_pagina(pasta, nome, url, corpo, feitos):
    tmp = pasta / (nome + ".tmp")
    tmp.write_bytes(corpo)
    destino = pasta / nome
    if destino.exists() and nome in feitos:
        raise FileExistsError(destino)
    tmp.replace(destino)                  # substitui só órfão sem registro
    with open(pasta / "parcial.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"arquivo": nome, "url": url, "bytes": len(corpo),
                            "sha256": hashlib.sha256(corpo).hexdigest()}) + "\n")
```

```sql
-- população vigente em cada semana (DuckDB)
SELECT g.geocodigo, g.data_iniSE, p.pop, p.ano_ref, p.publicado_em
FROM grade g ASOF LEFT JOIN populacao p
  ON g.geocodigo = p.geocodigo AND g.data_iniSE >= p.publicado_em;
```

Testes (pytest, sem rede e sem `dados/`; arquivos sintéticos em `tmp_path`, `buscar` substituído por função falsa): calendário (SE 53, limites das temporadas); regra de D-01 nas bordas (2 e 3 ausentes; 82 e 83 aprovados); zero x ausente; retomada após exceção na página N, sem pedir de novo as N-1; plano congelado; chave fora dos arquivos; população antes e depois da publicação; contagem SINAN em um zip sintético; agregação INMET com lacunas.
Comando: `uv run --locked pytest -q`.

## State of the Art

| Antes | Agora |
|---|---|
| Precipitação do Mosqlimate calculada com erro | Corrigida; `precip_fixed=true` por padrão `[CITED]` |
| Projeto diz "ERA5" | Documentação do endpoint diz ERA5-Land `[CITED]` |

## Environment Availability

| Dependência | Para | Situação | Fallback |
|---|---|---|---|
| Python 3.14 no computador de trabalho | tudo | disponível `[VERIFIED]` | — |
| Python 3.14 no mini PC | clima | 3.14.4 segundo o CONTEXT; não reconferido | — |
| uv | ambiente e testes | não conferido | `unittest` e `sqlite3` |
| systemd user e linger | coleta longa | não conferido | `nohup` |
| Acesso ao mini PC e chave | clima | relatado no CONTEXT | nenhum |
| Autorização de download | DADOS-01, 03, 04, 06 | **pendente** | nenhum: bloqueia |

## Security Domain

| ASVS | Aplica | Controle |
|---|---|---|
| V2/V3/V4 (autenticação, sessão, acesso) | não | sem serviço exposto |
| V5 (validação de entrada) | sim | validar cabeçalho/JSON; ler ZIP sem `extractall`; arquivos baixados são dados, nunca código |
| V6 (criptografia) | parcial | `hashlib` sha256 para integridade; HTTPS |

Ameaças: chave vazando em log ou commit (mitigar como no pitfall 3 e conferir o diff antes de qualquer push); dado sem licença publicado (`dados/` no `.gitignore`); ZIP com caminho malicioso (não extrair por nome).

## Medir na execução

- Cobertura por município e temporada; semanas ausentes e zeradas em 2020-22.
- Tempo e tamanho do histórico; pedidos até o 429; duração real do clima; dias faltantes por município.
- Tamanhos e separador dos CSV do SINAN; valores de `CLASSI_FIN`.
- Estações do INMET: coordenadas, cobertura 2024-25, distâncias.
- Variáveis e períodos do IBGE nos metadados; datas de publicação.
- Fuso e linger do servidor.

## Assumptions Log

| # | Suposição | Risco se errada |
|---|---|---|
| A1 | SE 1 contém 4 de janeiro | Grade desalinhada; conferir com `SE`/`data_iniSE` |
| A2 | Temporadas de treino = 2020-21 a 2022-23, até 2 ausentes | Muda o resultado de D-01; **usuária confirma** |
| A3 | Datas de publicação do IBGE não citadas | Vazamento ou população errada em algumas semanas |
| A4 | Tabela e variável do Censo 2010 e sintaxe da URL | Pedido falha; ver metadados |
| A5 | Coordenadas e candidatas do INMET | Estação errada; o código calcula pelos cabeçalhos |
| A6 | Formato dos CSV do INMET e do SINAN; nome e tamanho dos ZIP | Ajuste do leitor |
| A7 | Cerca de 10 pedidos por 62 s | Coleta mais lenta ou mais rápida |
| A8 | Comandos systemd | Coleta não sobe ou morre ao sair da sessão |
| A9 | Versões de duckdb e pytest | `uv lock` falha |

## Open Questions (RESOLVED)

1. **Quais as 3 temporadas de treino de D-01?** RESOLVIDO: 2020-21 a 2022-23, até 2 semanas ausentes em cada (usuária, 2026-12-28).
2. **Manter clima diário (cerca de 10 h) ou aceitar o semanal (minutos)?** RESOLVIDO: semanal (usuária, 2026-12-28). DADOS-03 e D-07 mudaram; o desenho do clima diário neste arquivo não vale mais.
3. **A lista municipal de 2023 entra na população?** RESOLVIDO: não entra; o plano 01-04 declara isso.
4. **Como o InfoDengue define `casos`?** RESOLVIDO para o planejamento: o plano 01-05 testa as combinações do SINAN e registra a mais próxima.

## Sources

Os URLs estão junto de cada afirmação. Primárias: documentação das APIs do Mosqlimate e do InfoDengue, portal de dados abertos do SUS e dicionários do SINAN, INMET, código público do InfoDengue, `baixar.py` e cabeçalhos locais. Secundárias ou só resumo de busca: tamanhos do SINAN, coordenadas do INMET, detalhes do IBGE e o e-mail do InfoDengue.

## Metadata

**Confidence:** Standard stack MEDIUM (não instalado); Architecture HIGH para o padrão de coleta, MEDIUM para IBGE; Pitfalls HIGH.
**Valid until:** 2027-01-27 (APIs e portais podem mudar).
