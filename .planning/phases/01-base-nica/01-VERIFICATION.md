---
phase: 01-base-nica
verified: 2026-12-28T22:11:48Z
status: passed
score: 5/5 must-haves verified
overrides_applied: 0
---

# Fase 1, Base única: relatório de verificação

**Objetivo:** a usuária sabe se há dados para testar as três temporadas e tem uma base única e conferida dos 92 municípios.
**Status:** passed
**Reverificação:** não, é a primeira.

A verificação não usou rede. A base foi comparada com os arquivos brutos por scripts próprios, sem os leitores do projeto. Os relatórios derivados ficam fora do Git, e nenhum valor medido de casos ou clima é repetido aqui.

## Critérios de sucesso

| # | Critério | Status | Evidência |
|---|---|---|---|
| 1 | Histórico dos 92, em pasta datada com manifesto | VERIFIED | 92 arquivos, todos com sha256 igual ao manifesto; `falhas.json` vazio; 92 códigos iguais aos de `municipios_rj.csv`; série semanal contínua desde a primeira semana de 2010, sem chave repetida |
| 2 | Relatório por município e decisão registrada | VERIFIED | 92 municípios no `relatorio.md`; somas anuais de `casos` e `casprov` recalculadas do bruto, sem diferença; coluna `passa` recalculada, sem diferença; lista de anos na coluna `anos` de `municipios.csv`; `01-DECISAO.md` registra "seguir" |
| 3 | Base única, coleta que retoma, população com fonte e regra | VERIFIED | Ver a seção seguinte |
| 4 | Diferenças com SINAN e INMET legíveis | VERIFIED | `sinan.md` e `inmet.md` existem; duas contagens do SINAN e as métricas de temperatura e chuva de uma estação do INMET foram refeitas e bateram; a usuária respondeu "Diferenças ok" (registro em `01-05-SUMMARY.md`) |
| 5 | Pedido de licença pronto e resposta registrada | VERIFIED | Dois rascunhos em `dados/licenca/`, cada um com três permissões separadas; `01-LICENCA.md` tem as seis linhas como "não enviado" e "sem resposta" |

## Base, conferida contra o bruto

| Verificação | Resultado |
|---|---|
| Linhas | 92 municípios x 886 semanas = 81.512; nenhum par repetido; semanas contínuas |
| SE 53 (2014, 2020, 2025) | presente para os 92, com casos e clima |
| `casos` contra o CSV bruto | todas as linhas iguais, inclusive o número da SE |
| Ausente e zero | `casos` nulo se e somente se `ausente`; só a última semana está ausente, como previsto |
| Clima contra as páginas brutas | todas as colunas iguais; só as duas últimas semanas estão ausentes, como previsto; `faltas.json` sem semana faltando |
| Semana do clima contra o diário (3 municípios) | agregados recalculados dentro da tolerância nas sete colunas |
| População contra o JSON do IBGE | valor, ano de referência e data de publicação conferem em todas as linhas; nenhuma usa publicação posterior à semana; nenhuma nula |
| `passa_d01` e `versao_casos` | iguais à regra recalculada e à data da coleta |
| Hashes das coletas de clima, IBGE, SINAN e INMET | todos conferem |

"Zero contra ausente" vale na estrutura, mas a fonte de casos não tem semana faltando no histórico: semana sem registro chega como zero, e a base não consegue distinguir. Isso está dito em `01-DECISAO.md` e precisa continuar valendo na leitura dos erros (RES-02).

## Artefatos e ligações

| Artefato | Status | Ligação conferida |
|---|---|---|
| `previsao/calendario.py`, `previsao/regra.py` | VERIFIED | usados pelo relatório e pela base |
| `baixar.py` (modos `historico` e `populacao`) | VERIFIED | saídas em `dados/brutos/` com manifesto |
| `previsao/relatorio_dados.py` | VERIFIED | gera o `municipios.csv` que a base lê |
| `baixar_clima.py`, `previsao/clima.py` | VERIFIED | coleta completa lida pela base |
| `previsao/populacao.py`, `previsao/base.py` | VERIFIED | `base.parquet` e `base.json` com dados reais |
| `previsao/conferir_sinan.py`, `previsao/conferir_inmet.py` | VERIFIED | leem `base.parquet` e gravam os relatórios |

**Testes:** `uv run --locked pytest -q`: 72 passaram. Não há marcador `TBD`, `FIXME`, `XXX`, `TODO` ou `HACK` no código.

## Requisitos

DADOS-01 a DADOS-07: todos SATISFIED, pelas evidências acima. Nenhum requisito órfão. DADOS-07 está atendido com o pedido redigido e a falta de resposta registrada; o envio é da usuária e não foi informado.

## Ressalvas (não bloqueiam a fase)

1. **O alvo `casos` não foi conferido contra o SINAN.** Os arquivos públicos não trazem descartados, então a comparação só vale para `casprov`, que a base não tem. Rever o alvo antes do primeiro cálculo de erro, na fase 2.
2. **Antes de enviar os pedidos de licença:** o texto diz que dados e resultados ainda não foram publicados, mas o `README.md`, já em `origin/main`, traz contagens agregadas da sonda para três municípios. Ajustar a frase ou o README é decisão da usuária.
3. **README desatualizado:** ainda diz que a etapa é a sonda e que o clima não foi comparado com o INMET. O README final é da fase 4.

## Defeitos e limites no código

| Onde | O que acontece | Gravidade |
|---|---|---|
| `previsao/base.py:88` | `base.json` grava o `HEAD` sem olhar se há mudança não commitada. O `commit` gravado hoje é anterior ao que trouxe `base.py`, então não identifica o código que montou a base. O conteúdo confere com o bruto | aviso |
| `baixar.py:44` | `buscar()` só repete em `URLError` e `TimeoutError`. Conexão derrubada durante a leitura (`ConnectionResetError`, `IncompleteRead`) interrompe o download sem nova tentativa | aviso |
| `baixar_clima.py:64` | Depois de uma coleta completa, o coletor responde "completo" e não começa outra. Atualizar o clima exigirá mudança (fase 2) | informação |
| `baixar_clima.py:133` | A janela de terça só é checada no início; uma coleta iniciada antes das 11h30 pode atravessá-la | informação |
| `previsao/populacao.py:38` | Ano de referência novo na resposta do IBGE sem linha em `populacao_publicacoes.csv` dá `KeyError`. Falha visível, sem dado errado | informação |

## Não verificado

- Que a coleta do clima rodou no servidor, que os hashes de lá conferem e que a cópia semanal continua agendada (sem SSH).
- Retomada da coleta em uma interrupção real; só os testes automáticos.
- URLs e datas de publicação do IBGE, endereços de e-mail e termos de licença nas fontes (sem rede).
- SINAN e INMET foram refeitos por amostra, não em todas as combinações.
- Nenhum `.env` foi aberto.

## Verificação humana

Nenhuma pendente. As aprovações pedidas nos planos já foram dadas ("Seguir" e "Diferenças ok").

---

_Verificador: Claude (gsd-verifier)_
