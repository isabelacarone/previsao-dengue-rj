# Fase 2: Referências e avaliação no tempo - Pesquisa

**Pesquisado em:** 2026-12-29
**Domínio:** avaliação fiel à versão de previsões em quantis, atraso de notificação simulado, teste real semanal
**Confiança:** MÉDIA. Alta para código, calendário e métricas; baixa para as curvas de atraso, que são premissa.

Marcação: **[VERIFIED]** conferido nesta sessão no código, em execução ou na fonte; **[CITED]** lido na página ou no PDF indicado; **[ASSUMED]** premissa ou julgamento, sem prova.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Alvo
- **D-01:** O alvo é `casos` (notificados). `casprov` não entra como alvo nem como atributo. A decisão fecha a pendência deixada pela fase 1. Declarar a limitação: os arquivos públicos do SINAN não trazem descartados, então o alvo não foi conferido contra eles.

#### Atraso simulado (AVAL-02)
- **D-02:** Três curvas de atraso: rápida, central e lenta. As mesmas curvas valem para os 92 municípios. O resultado com dados revisados sai junto, marcado como otimista, e não conta como um dos três cenários.
- **D-03:** A curva central dá o número principal. As outras duas saem ao lado, sempre.
- **D-04:** As curvas são premissa e não mudam quando as cópias semanais mostrarem o atraso real. O atraso medido é publicado à parte, a partir de umas 10 cópias.
- **D-05:** Curvas, premissas, sementes, faixas (D-09 e D-10) e escala principal (D-07) vão para um arquivo versionado no Git, com commit anterior ao primeiro cálculo de erro.

#### Horizonte
- **D-06:** A previsão sai na terça. "1 semana à frente" é a semana em andamento, que termina no sábado seguinte. O horizonte conta do sábado da última semana completa, mesmo que ela ainda não esteja na API. A regra é a mesma no passado e no teste real.

#### Métricas e faixas (AVAL-06, prepara RES-02)
- **D-07:** O resumo dos 92 usa o WIS em `log(casos + 1)`. O WIS em casos sai ao lado, com e sem a capital.
- **D-08:** O WIS relativo é a razão das somas, com "última semana" no denominador.
- **D-09:** Faixas de população: até 20 mil; 20 a 100 mil; 100 a 500 mil; mais de 500 mil habitantes. A última tem poucos municípios, e a tabela precisa dizer quantos.
- **D-10:** Faixas de semanas zeradas: menos de 20%; 20% a 50%; 50% a 80%; 80% ou mais. O percentual é medido em 2020-21, 2021-22 e 2022-23, antes das temporadas de teste.

#### Referências (AVAL-04)
- **D-11:** A média histórica usa todas as temporadas anteriores à data da previsão.
- **D-12:** Na SE 53, "mesma semana do ano anterior" é a SE 52. Declarar a regra.

#### Teste real (AVAL-07)
- **D-13:** A previsão semanal roda no mini PC, depois da coleta de terça. Uma falha na previsão não pode prejudicar a coleta.
- **D-14:** Semana sem previsão gravada na hora fica registrada como lacuna. Não é refeita depois.
- **D-15:** Uma semana só recebe nota no teste real 10 semanas depois. O prazo é provisório, até as cópias mostrarem quanto os números ainda mudam.
- **D-16:** Uma cópia semanal do clima dos 92 começa nesta fase, no mini PC, em pasta datada e nunca sobrescrita. As referências não usam clima; a cópia serve ao modelo da fase 3.

### Claude's Discretion
A usuária não foi perguntada sobre estes pontos e pode mudar qualquer um:
- Valores das três curvas, dentro das faixas publicadas, e forma do sorteio. A pesquisa sugere casos vistos que nunca diminuem com a idade da semana e variação extra entre semanas.
- Número de sementes.
- Como cada referência gera os 9 quantis. Só podem entrar erros e casos já conhecidos na data da previsão. Quantis não podem ser negativos nem se cruzar.
- Limite das faixas: cada uma inclui o valor de baixo e exclui o de cima. A população é a última publicada antes do início de 2023-24.
- Organização dos módulos, formato dos arquivos e forma de instalar o projeto no mini PC.

### Deferred Ideas (OUT OF SCOPE)
- Refazer o passado com o atraso medido nas cópias: não faz parte do v1, por D-04.

Também valem, das "Specific Ideas": o passado simulado nunca é chamado de tempo real; nenhum erro medido, contagem ou tabela de resultado entra em `.planning/` ou no Git enquanto a licença não for confirmada; o teste real começa assim que as referências funcionarem. A aprovação não inclui push.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Descrição (REQUIREMENTS.md) | O que nesta pesquisa resolve |
|----|------------------------------|------------------------------|
| AVAL-01 | Uma função devolve o que se sabia numa data, casos e clima, passado e cópias reais | Padrão 2 |
| AVAL-02 | Atraso simulado em três cenários, fixados antes de ver erro | "Curvas de atraso", Padrões 1 e 6 |
| AVAL-03 | Testes falham com dado posterior à data, com caso proposital | Padrão 7 |
| AVAL-04 | Três referências com 9 quantis, 1 a 4 semanas | Padrão 3 |
| AVAL-05 | Teste semana a semana em 2023-24, 2024-25 e 2025-26, 92 municípios | Padrões 3 e 4 |
| AVAL-06 | WIS em casos e em log, cobertura 50/90, razão das somas | Padrão 5 |
| AVAL-07 | Previsão semanal com a cópia real, nunca sobrescrita | Padrão 8 |
</phase_requirements>

## Project Constraints (from CLAUDE.md e PROJECT.md)

- Antes de qualquer `uv`: `export UV_PROJECT_ENVIRONMENT=.venv` (Bash) ou `$env:UV_PROJECT_ENVIRONMENT = '.venv'` (PowerShell). Sem isso o `uv` altera o ambiente de outro projeto.
- Commits em Conventional Commits, só no nome da usuária, sem `Co-Authored-By`. Um commit por tarefa. Push só a pedido dela.
- `.planning/` é público: sem caminho pessoal, chave nem número medido.
- `dados/` fica fora do Git; pastas brutas são datadas e nunca sobrescritas. `.env` não se lê nem se copia.
- Texto em português para gente ler passa pela skill `humanizador-ptbr`.
- Respeitar o 429 do Mosqlimate e não pesar no InfoDengue.

## Summary

A fase inteira cabe na biblioteca padrão do Python. Os leitores que já existem (`ler_serie`, `clima.carregar`, `populacao.carregar`, `calendario`) não importam nada de fora [VERIFIED: código], os 9 quantis saem de `statistics.quantiles(n=40)`, o sorteio do atraso usa `random` e o WIS são poucas linhas. Isso dispensa NumPy e pandas, e o mini PC não precisa instalar nada para prever.

O desenho é um só caminho de dados: uma função `ver_em(t)` que devolve versões simuladas antes da primeira cópia real e as cópias depois dela, e três referências que leem apenas essa função. Como a média histórica e o ano anterior olham para semanas antigas, o atraso simulado muda quase só a referência "última semana" (e, de leve, os erros usados nos intervalos das outras duas). O atraso vai pesar de verdade nos modelos da fase 3.

Três achados mudam o planejamento. (1) Os números "25% em 1 semana, 95% em 9, 80% em 4,9" que a pesquisa do projeto atribui a Koplewitz et al. são de outro artigo, Mizzi et al. (arXiv 2112.12101). (2) Há uma fonte mais recente (cidade do Rio, 2017-2019, a partir do início dos sintomas) com cauda mais longa. (3) `relatorio_dados.ler_historico` aplicada a uma cópia semanal deixaria a chikungunya sobrescrever a dengue, porque indexa só pelo geocódigo.

**Recomendação principal:** commitar `protocolo.toml` sozinho antes de escrever `metricas.py`; implementar `ver_em`, atraso, referências, WIS e previsão semanal em módulos pequenos sem dependência nova.

## Architectural Responsibility Map

| Capacidade | Onde | Apoio | Motivo |
|------------|------|-------|--------|
| Coleta de casos e clima | Mini PC (`baixar.py`, `baixar_clima.py`) | — | Única parte com rede |
| Corte por data (`ver_em`) e atraso | Biblioteca `previsao/` | — | Mesmo código no passado e no teste real |
| Backtest e métricas | PC | — | Roda uma vez, refaz quando quiser |
| Previsão semanal | Mini PC, agendamento próprio | PC copia os arquivos | Separada da coleta (D-13) |
| Armazenamento | Arquivos em `dados/` | Disco de backup | Fora do Git |

## Standard Stack

| Necessidade | Usar (stdlib) |
|-------------|---------------|
| Quantis por interpolação linear | `statistics.quantiles(x, n=40, method="inclusive")`: os 9 níveis são os cortes 1, 2, 4, 10, 20, 30, 36, 38, 39 [VERIFIED: execução em 3.14.7] |
| Sorteio do atraso | `random.Random(chave_str)`, `gammavariate`, `binomialvariate` (existe desde o Python 3.12) [VERIFIED: execução] |
| Protocolo | `tomllib` |
| Saídas | `csv`, `gzip`, `json`, `hashlib`, `os.link` |
| Testes | `pytest==9.2.0`, já no projeto |

**Nenhuma dependência nova**, então não há auditoria de pacotes a fazer. `duckdb` continua só na base da fase 1; o código da fase 2 não deve importá-lo (nem `previsao.base`), para o mini PC rodar `python3 -m previsao.prever` sem `uv sync`.

**Tamanho** [VERIFIED: calendário; tempo é ASSUMED]: as temporadas de teste têm 52, 52 e 53 semanas, 157 alvos. São 157 × 92 × 4 = 57.776 previsões por referência, cenário e semente. A conta toda (3 referências, 3 cenários, 10 sementes) fica na casa de 5 milhões de linhas pequenas. Mantendo os erros em lista ordenada com `bisect.insort`, o esperado é rodar em minutos. Medir com uma semente e um cenário antes de rodar tudo.

## Curvas de atraso (AVAL-02)

### O que as fontes medem

| Fonte | Intervalo medido | Local e período | Números |
|-------|------------------|-----------------|---------|
| Bastos et al., arXiv 1709.09150 (Stat Med 2019), seção 4.1 [CITED, PDF lido] | Notificação até digitação | Cidade do Rio, 2011-2012 | menos de 50% em 1 semana, menos de 75% em 4, no máximo 90% em 9; adotam máximo de 10 semanas |
| Mizzi et al., arXiv 2112.12101 (preprint, 2021) [CITED, PDF lido] | Notificação até entrada no sistema | Cidade do Rio, jan/2012 a jul/2016 | cerca de 25% após 1 semana, menos de 50% após 2; em média 9 semanas até 95%; até 80% em média 4,9 semanas (jan/2012 a mai/2015), 2 (jun a dez/2015), 4,6 (jan a jul/2016) |
| G. dos Santos, dissertação UFRJ 2023, seção 3.2.1 e tabela 3.5 [CITED, PDF lido] | **Início dos sintomas** até o registro | Cidade do Rio (o texto também diz "estado" uma vez), 2017-2019 | média 4,3 e mediana 2 semanas; acumulado: 76,4% em 5, 89,4% em 10, 94,9% em 15, 97,5% em 20 |

Fontes: <https://arxiv.org/pdf/1709.09150>, <https://arxiv.org/pdf/2112.12101>, <https://pantheon.ufrj.br/bitstream/11422/26731/1/GSantos.pdf>.

**Correção de citação:** `PITFALLS.md` (pitfall 4, fonte V6) chama Mizzi et al. de "Koplewitz et al.". O artigo de Koplewitz (PLOS NTD 2022, PMC8824328) não traz essas medidas [CITED: leitura da página, exceto os últimos 5 mil caracteres]. O protocolo e o README precisam citar o autor certo.

**Não confirmado:** se o `casos` do InfoDengue é contado pela semana de início dos sintomas ou de notificação. A documentação da API não define o campo [CITED: info.dengue.mat.br/services/api/doc]. Nada foi medido fora da capital nem depois de 2019.

### Valores propostos [ASSUMED]

`idade` = semanas entre o sábado da semana e o sábado de referência da previsão. Idade 0 é a última semana completa, vista na terça. Igualar a idade `a` ao "em `a+1` semanas" da literatura é premissa.

| Idade | 0 | 1 | 3 | 4 | 8 | 9 | 14 | 19 |
|-------|---|---|---|---|---|---|----|----|
| Rápida | 0,50 | 0,80 | 0,90 | (interp.) | (interp.) | 1,00 | 1,00 | 1,00 |
| Central | 0,35 | 0,52 | 0,72 | 0,77 | 0,89 | 0,91 | 0,95 | 1,00 |
| Lenta | 0,25 | 0,45 | 0,65 | 0,72 | 0,85 | 0,87 | 0,94 | 1,00 |

A rápida tem também 0,95 na idade 5. Entre os pontos, interpolação linear.

De onde vem cada uma:
- **Rápida:** 0,50 é o teto de Bastos para 1 semana; 0,80 em 2 semanas é o período rápido de Mizzi (jun a dez/2015). A cauda é premissa pura e passa do teto de Bastos para 9 semanas.
- **Central:** fica entre Bastos (respeita os três tetos), Mizzi (perto de 80% em 5 semanas) e Santos (77, 91 e 95% nas idades 4, 9 e 14, contra 76, 89 e 95%).
- **Lenta:** 0,25 e 0,45 são os números de Mizzi; o resto fica um pouco abaixo de Santos e Mizzi. É extrapolação prudente.

Divergência a declarar: Mizzi dá 95% em cerca de 9 semanas; Santos, só em 15.

### Sorteio

Por cenário e semente:
1. **Variação entre semanas:** para cada semana, as parcelas por idade vêm de uma Dirichlet de parâmetros `kappa × Δp`, com `kappa = 20` [ASSUMED]. A mesma parcela vale para os 92, porque atraso de digitação tende a ser comum [ASSUMED].
2. **Por município:** o total final é repartido em binomiais sucessivas (multinomial). O acumulado nunca diminui e termina no total final.

Testado nesta sessão com as três curvas: acumulado sempre não decrescente, fecha no total, média da idade 0 igual à da curva, zero continua zero. Na central, a fração da idade 0 fica entre cerca de 0,19 e 0,53 em 90% dos sorteios.

```python
def fracoes(curva, kappa, rng):  # curva = [p(0), ..., p(D)] = 1.0
    return [rng.gammavariate(kappa * (b - a), 1) if b > a else 0.0 for a, b in zip([0] + curva, curva)]

def vistos(total, g, rng):
    resto, massa, acc, saida = total, sum(g), 0, []
    for i, x in enumerate(g):
        n = resto if i == len(g) - 1 else rng.binomialvariate(resto, min(1.0, x / massa) if massa else 1.0)
        acc, resto, massa = acc + n, resto - n, massa - x
        saida.append(acc)
    return saida

# g = fracoes(curva, 20, random.Random(f"{semente}|{cenario}|{domingo}"))
# v = vistos(total, g, random.Random(f"{semente}|{cenario}|{geocodigo}|{domingo}"))
```

Semente em texto é estável entre execuções (não depende de `PYTHONHASHSEED`). Só `random()` tem sequência garantida entre versões do Python, então gravar a versão junto do resultado [ASSUMED]. Sementes: **0 a 9**. Publicar a média e o mínimo e máximo entre elas.

### Última semana ausente

A primeira cópia automática, feita na terça 29/12, não trazia a semana encerrada no sábado 26/12 (CONTEXT.md). É uma observação só, em semana de feriado. Ausente significa linha inexistente, nunca zero.

Proposta [ASSUMED]: rápida e central têm a última semana presente; **na lenta ela fica sempre ausente**. Muda o resultado, então está nas perguntas à usuária. Em todos os casos as referências têm de funcionar com a semana ausente, com teste próprio.

## Architecture Patterns

### Fluxo

```
baixar.py semanal ─┐                          protocolo.toml (commitado antes)
histórico (V0) ────┼─> ver_em(t) ─> referências ─> quantis ─> métricas (com a verdade) ─> tabelas
clima semanal ─────┘      ^                         │
              atraso.py (só para t < primeira cópia)└─> teste real: arquivo exclusivo no mini PC
```

### Estrutura

```
protocolo.toml       # curvas, kappa, sementes, ausência, faixas, escala, M=10, regra SE 53, quantis, fontes
previsao/
  atraso.py          # curvas e sorteio
  arquivo.py         # ver_em(t): única porta de leitura para as referências
  referencias.py     # ponto e 9 quantis
  metricas.py        # WIS, cobertura, somas
  avaliar.py         # backtest e pontuação do teste real
  prever.py          # previsão semanal (stdlib)
dados/previsoes/retrospectiva/        # refeito
dados/previsoes/tempo-real/<sabado_ref>.csv   # nunca sobrescrito
```

### Padrão 1: datas do horizonte (D-06)

`as_of` = terça; `ref` = sábado da última semana completa antes de `as_of`; `alvo = ref + 7·h`.

```python
ref = as_of - timedelta(days=(as_of.weekday() - 5) % 7)   # para as_of na terça
```

Conferido com `previsao.calendario` [VERIFIED]:

| `as_of` (terça) | `ref` | h=1 (semana em andamento) | h=2 | h=3 | h=4 |
|---|---|---|---|---|---|
| 2023-10-10 | 2023-10-07, SE 202340 | 10-14, SE 202341 | 10-21, 202342 | 10-28, 202343 | 11-04, 202344 |
| 2025-12-30 | 2025-12-27, SE 202552 | 2026-01-03, **SE 202553** | 01-10, 202601 | 01-17, 202602 | 01-24, 202603 |
| 2026-12-29 | 2026-12-26, SE 202651 | 2027-01-02, SE 202652 | 01-09, 202701 | 01-16, 202702 | 01-23, 202703 |

**AVAL-05:** escolher as origens pelo alvo [ASSUMED]: para cada semana-alvo das temporadas de teste e cada `h`, `ref = sábado_alvo − 7h` e `as_of = ref + 3 dias`. Assim todo horizonte é avaliado nos mesmos 157 alvos.

### Padrão 2: `ver_em(t)` (AVAL-01)

Devolve `{"casos": {geo: {domingo: valor}}, "clima": {(geo, domingo): valores}}`, só com semanas cujo sábado é anterior a `t`.

**Casos, com `t` anterior à primeira cópia real (simulado):** cada semana com sábado até `ref(t)` aparece com `vistos[min(idade, D)]`, sorteado uma vez por chave (cenário, semente, município, semana). Assim, datas diferentes enxergam a mesma história. O total "final" é o do histórico baixado em V0 (28/12/2026). No modo "revisado", `vistos` é o total final.

**Casos, com `t` a partir da primeira cópia real:** pegar a cópia completa mais recente com data até `t`. Dentro da janela dela (ano atual menos 2 em diante) vale só a cópia; semana que não está lá fica ausente, sem buscar no histórico. Antes da janela vale o histórico, que já era conhecido (V0 ≤ `t`). Nenhum dado revisado depois de `t` entra, porque nenhuma versão posterior a `t` é lida.

Cuidados [VERIFIED: código e listagem das cópias]:
- A cópia semanal traz `dengue_*` **e** `chikungunya_*`. `relatorio_dados.ler_historico` indexa pelo geocódigo do fim do nome, então uma doença sobrescreve a outra. Ler só os itens do manifesto que começam com `dengue_` (com conferência de sha256).
- Pasta sem `manifesto.json` é incompleta.
- A raiz das cópias precisa ser configurável (mini PC, disco de backup).
- Em 2027 a cópia deixa de trazer 2024; o histórico V0 cobre.

**Clima:** mesma regra. Antes da primeira cópia semanal com data até `t`, usar o histórico V0 cortado em `sábado ≤ t − 14 dias` (a `MARGEM` de `clima.py`); depois, a cópia mais recente até `t`, com a mesma margem. `clima.carregar` hoje pega sempre a pasta mais nova [VERIFIED]: separar uma `carregar_pasta(pasta)`. A versão de uma cópia do clima é o maior `baixado_em` do manifesto, não o nome da pasta, porque uma coleta retomada dias depois guarda o nome do dia em que começou. O clima de 3 municípios já baixado serve para teste; o dos 92 está nesta máquina.

### Padrão 3: as três referências (AVAL-04)

Receita única [ASSUMED], no estilo da referência do FluSight (mediana no último valor, diferenças passadas e seus negativos, corte em zero) [CITED: cdcepi/FluSight-forecast-hub, FluSight-baseline.yml]:

```
q(τ) = max(0, expm1( log1p(ponto) + Qτ({e} ∪ {−e}) ))       e = log1p(observado) − log1p(ponto)
```

A mediana é o próprio ponto; os quantis não se cruzam porque vêm de uma só amostra ordenada; arredondar a 6 casas para o erro de ponto flutuante não mudar a cobertura na borda.

| Referência | Ponto |
|---|---|
| Última semana | Valor visto da última semana **presente** até `ref`. Se faltam `g` semanas, a distância até o alvo é `h+g` |
| Mesmo período do ano anterior | Semana de mesma SE no ano epidemiológico anterior ao do alvo; SE 53 usa SE 52 (D-12). Se ausente, a semana presente anterior [ASSUMED] |
| Média histórica | Média dos valores de mesma SE em todas as semanas até `ref`, dos anos anteriores; SE 53 usa a SE 52 [ASSUMED] |

**Erros usados na data `t`** (um conjunto por município, referência e horizonte):
- origens passadas `r` cujo alvo `r+h` tem pelo menos `M = 10` semanas de idade em `ref(t)`;
- o ponto em `r` é recalculado com o que se via em `r` (a mesma `ver_em`), com a mesma lacuna `g` da previsão atual;
- o "observado" é o valor do alvo **na idade 10**. Usar o valor final num cenário em que ele ainda não era conhecido em `t` seria vazamento.

Cada erro, uma vez disponível, não muda mais. Dá para acrescentar em ordem, sem refazer. Se isso for implementado por atalho (sem chamar `ver_em(r)` a cada origem), um teste tem de mostrar que o resultado é idêntico ao do caminho lento.

Início de temporada não pede regra especial: os erros vêm desde 2011. Série toda zerada gera quantis zero, o que é válido.

No teste real, os pontos de origens anteriores às cópias são simulados pela curva **central, semente 0** [ASSUMED], e esse arquivo de previsão é um só (não há três cenários no teste real). Gravar isso no protocolo.

**Consequência a declarar:** com a mediana no número cru, "última semana" subestima enquanto há atraso, e o intervalo simétrico fica largo. É a referência ingênua padrão. A alternativa (quantis dos erros com sinal) já corrige o viés e vira um nowcast; não recomendada.

### Padrão 4: verdade e amadurecimento

- Passado: verdade = total do histórico V0. O alvo mais recente (SE 202640) tem 11 semanas no V0 [VERIFIED: calendário], mas pela curva lenta ainda estaria incompleto. Declarar.
- Teste real (D-15): a verdade é a **primeira** cópia em que o alvo tem 10 semanas ou mais; gravar o nome dessa cópia junto da nota.
- Alvo ausente na verdade: não pontua e é contado.
- Todas as referências são somadas sobre o mesmo conjunto de (município, alvo, h).

### Padrão 5: métricas (AVAL-06)

Com mediana e 4 intervalos (α = 0,05; 0,1; 0,2; 0,5):

`WIS = (1/4,5) · (0,5·|y − m| + Σ (α/2)·IS_α)`, com `IS_α = (u − l) + (2/α)(l − y)₊ + (2/α)(y − u)₊`

É igual a `2/9` da soma das perdas pinball dos 9 quantis, e é a convenção do `scoringutils` (`K + 1/2`, `count_median_twice = FALSE`) [CITED: epiforecasts.io/scoringutils/reference/wis.html].

```python
NIVEIS = (0.025, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.975)

def wis(q, y):
    return 2 / 9 * sum(max(t * (y - v), (t - 1) * (y - v)) for t, v in zip(NIVEIS, q))
# log: wis([log1p(v) for v in q], log1p(y))
```

Log natural com deslocamento 1, igual a `log_shift(offset = 1)` do `scoringutils` [CITED].

Cobertura, com limites inclusivos como no `scoringutils` (`observed >= lower & observed <= upper`) [CITED: código-fonte]: 50% é `[q0,25, q0,75]`; 90% é `[q0,05, q0,95]`.

WIS relativo = `Σ WIS(ref) / Σ WIS(última semana)`, somando municípios, alvos e sementes antes de dividir; escala principal é o log (D-07). Denominador zero: mostrar "sem valor", nunca `inf`.

**Valores para teste** (calculados à mão e conferidos em execução), com `q = [1,2,3,4,5,6,7,8,9]`:

| y | WIS em casos | WIS em log |
|---|---|---|
| 5 | 1,4 / 4,5 = 0,311111 | 0,055244 |
| 12 | 22,9 / 4,5 = 5,088889 | 0,526629 |
| 0 | 13,9 / 4,5 = 3,088889 | 1,318216 |

E `q` todo zero: `y = 10` dá 10,0; `y = 0` dá 0.

**Faixas:** população por `populacao.vigente(linhas, geo, date(2023,10,8))`, o domingo que abre 2023-24. Zeros: fração sobre as semanas **presentes** de 2020-21 a 2022-23, no histórico V0. Limite inferior inclusivo.

**Saída:** uma linha de nota por (referência, cenário, semente, município, alvo, h); quantis completos só da semente 0 (e de todas as referências), em CSV gzip. Tabelas: por horizonte × temporada × cenário, com e sem a capital (geocódigo 3304557), mais o cenário "revisado" rotulado como otimista. O passado sai rotulado como "atraso simulado".

### Padrão 6: prova no Git (D-05)

1. Commit só com `protocolo.toml` (e o carregador, se quiser), **antes** de existir `metricas.py` no repositório. O leitor confere a ordem no histórico.
2. `avaliar.py` e `prever.py` recusam rodar com código ou protocolo não commitado: `git status --porcelain --untracked-files=all -- previsao protocolo.toml baixar.py` tem de sair vazio. Isso evita o defeito de `base.json`, que grava o `HEAD` sem olhar o estado [VERIFIED: base.py].
3. Cada saída grava: commit do código, commit que criou o protocolo (`git log --format=%H -- protocolo.toml`), sha256 do protocolo, nomes e hashes dos manifestos lidos e versão do Python. Se o protocolo tiver mais de um commit, o relatório diz.

Limite honesto: datas de commit são declaradas pela própria máquina. Uma marca de tempo externa só existe com push, que depende de pedido da usuária.

### Padrão 7: teste de vazamento (AVAL-03)

Um verificador que recebe a função de previsão:

```python
def verificar_sem_vazamento(prever, arquivo, t):
    esperado = prever(arquivo, t)
    envenenado = envenenar(arquivo, depois_de=t)  # total final de semanas com sábado > ref(t),
    assert prever(envenenado, t) == esperado      # cópias com data > t e clima posterior viram 10**6

def test_referencias_nao_vazam(): ...             # passa
def test_controle_positivo():                     # referência que lê de propósito a semana seguinte
    with pytest.raises(AssertionError):
        verificar_sem_vazamento(prever_com_vazamento, arquivo, t)
```

Mudar o total de uma semana já encerrada **pode** mudar o que a simulação mostra; é a premissa, não vazamento. Somar testes para: cópia posterior a `t`; alvo de todo erro com sábado ≤ `ref − 10 semanas`; acumulado simulado não decrescente; última semana ausente não vira zero; 9 quantis não negativos e ordenados; SE 53; fontes `dengue_` apenas. Dados sintéticos, sem rede.

### Padrão 8: teste real no mini PC (AVAL-07, D-13, D-14, D-16)

**Agendamento separado**, sem tocar no da coleta: previsão na terça às 14h [ASSUMED]. É mais seguro que `OnSuccess=`, que exige editar a unidade da coleta. Se a máquina usa systemd ou cron não foi verificado; a execução olha antes. Em systemd, `OnCalendar=Tue 14:00` **sem** `Persistent=true`, para não refazer semana perdida.

`prever.py`:
- exige cópia completa **datada de hoje**; sem ela, sai com erro e grava o registro de lacuna;
- não aceita data de previsão por argumento;
- grava de forma atômica e exclusiva: escrever em temporário e `os.link(tmp, destino)`, que falha se o destino existir;
- o relatório também deriva lacunas pelo calendário (toda terça desde o início sem arquivo), o que cobre máquina desligada;
- "na hora" = na própria terça [ASSUMED].

A primeira terça possível depois desta pesquisa é 05/01/2027. Cada terça sem o agendamento ativo é uma lacuna definitiva, então esta parte vem logo depois das referências.

**Instalação sem push** [ASSUMED]: levar o repositório por `git bundle`, o que mantém os hashes dos commits, e copiar a pasta do histórico V0 (conferindo o manifesto). O mini PC precisa do histórico; se ele já está lá, se a pasta é um clone e qual é a versão do Python não foram verificados. Nada deve sobrescrever `dados/`. Os arquivos de previsão precisam entrar na cópia diária para o backup, que hoje pega as coletas.

**Clima semanal (D-16):** `abrir_pasta` devolve "completo" para sempre depois da primeira coleta [VERIFIED]. Mudança mínima: só considerar completa se `plano["end"] >= epiweek(agora.date() - timedelta(days=7))`; senão, pasta nova. O teste atual, que chama duas vezes na mesma data, continua válido [VERIFIED: leitura de `tests/test_clima.py`].
- Coletar o período inteiro, na mesma pasta de fonte, para `base.py` continuar funcionando.
- Agendar depois das 12h30 (o script recusa rodar de 11h30 a 12h30 na terça); o 429 já é tratado em `buscar`.
- Código de saída 3 (tempo esgotado) pede nova execução.
- Pasta incompleta de semana antiga: não retomar, começar outra [ASSUMED].
- Precisa da chave no `.env` do mini PC; a coleta anterior já rodou lá.
- Falha do clima não pode afetar casos nem previsão: unidade própria.

**Correção junto** (recomendada): `baixar.buscar` não repete em conexão derrubada durante a leitura [VERIFIED: 01-VERIFICATION]. Uma queda perde a cópia da semana inteira e, com ela, a previsão. Acrescentar `ConnectionError` e `http.client.IncompleteRead` ao `except`.

## Don't Hand-Roll

| Problema | Não fazer | Usar |
|---|---|---|
| Calendário, SE 53, temporada | Contas novas de data | `previsao.calendario` |
| Leitura e conferência de CSV | Novo parser | `relatorio_dados.ler_serie` |
| População vigente | Junção própria | `populacao.carregar` e `vigente` |
| Interpolação de quantil | Ordenar e interpolar à mão | `statistics.quantiles` |
| Sorteio multinomial | Laço caso a caso | `binomialvariate` |
| Gravação sem sobrescrever | `if not existe` | `os.link` ou modo `x` |

Sobre o WIS: poucas linhas próprias com valores conferidos à mão bastam. `scoringrules` traria NumPy só para teste; dispensar.

## Common Pitfalls

| Armadilha | O que acontece | Como evitar | Sinal |
|---|---|---|---|
| Chikungunya na cópia semanal | Série de dengue trocada sem erro | Filtrar `dengue_` | Teste com as duas doenças |
| Erro calculado contra o valor final | Intervalos usam o que não se sabia | Observado na idade 10 | Teste de envenenamento |
| Erros sem atraso, ponto com atraso | Intervalo estreito demais em h=1 | Recalcular o ponto com `ver_em(r)` | Cobertura muito baixa só em h=1 |
| Ausente como zero | "Última semana" prevê zero | Última semana **presente** | Previsão zero em município grande |
| Sorteio refeito a cada origem | Casos diminuem entre uma terça e outra | Semente por chave, não por origem | Teste de monotonia entre datas |
| Horizonte contado da última presente | "1 semana" muda de sentido | Sempre de `ref` | Alvos diferentes por município |
| Coleta retomada datada pelo nome | Clima posterior entra no passado | Versão pelo `baixado_em` | — |
| `Persistent=true` | Lacuna refeita depois | Não usar; exigir cópia do dia | Arquivo com data fora de terça |
| Ajuste depois de ver o erro | Protocolo perde o valor | Commit antes; qualquer mudança é declarada | Mais de um commit no protocolo |
| Número medido no Git | Publica sem licença | Saídas só em `dados/` | Revisar o diff |

## State of the Art

Quantis, WIS, referência simples e corte por versão (`as_of`) são o padrão dos hubs de previsão; ver `.planning/research/`. Nada a acrescentar.

## Security Domain

Sem servidor, login nem entrada de usuário. Vale só V5 (validar entrada) e V6 (integridade): conferir cabeçalho e sha256 das cópias, como o código já faz; `prever.py` não lê `.env`; a chave do Mosqlimate continua só no cabeçalho HTTP; nenhum arquivo de `dados/` vai ao Git.

## Environment Availability

| Dependência | Para quê | Disponível | Versão | Alternativa |
|---|---|---|---|---|
| Python no PC | Tudo | sim | 3.14.7 [VERIFIED] | — |
| `uv` no PC | Testes | sim | 0.12.23 [VERIFIED] | — |
| Histórico V0 no PC | Backtest | sim | 2026-12-28 | — |
| Clima dos 92 no PC | `ver_em` | sim | 2026-12-28 | — |
| Cópias reais de casos no PC | Teste de `ver_em` real | sim, via backup (duas pastas de 28/12; uma é a sonda de 3 municípios) | — | mini PC |
| Python no mini PC | Previsão | não verificado; precisa ser 3.12 ou mais | — | `uv` (há `uv` lá, segundo o CONTEXT) |
| Git e histórico V0 no mini PC | Previsão | não verificado | — | `git bundle` e cópia da pasta |

O mini PC não foi acessado, por instrução.

## Assumptions Log

| # | Premissa | Risco se estiver errada |
|---|---|---|
| A1 | Valores das três curvas e idade `a` = "`a+1` semanas" da literatura | Número principal otimista ou pessimista; por isso há três |
| A2 | `kappa = 20` e parcela semanal comum aos 92 | Variação maior ou menor que a real |
| A3 | Sementes 0 a 9 | Pouco: publica-se a faixa |
| A4 | Última semana ausente só na lenta | Central otimista se a ausência for comum |
| A5 | Quantis simétricos em log, erros desde 2011 | Muda o denominador do WIS relativo |
| A6 | `M = 10` para erros e valor do alvo na idade 10 | Erros um pouco menores que os finais |
| A7 | SE 53 também vira SE 52 na média histórica; ano anterior ausente usa a semana anterior | Caso raro |
| A8 | Origens escolhidas pela semana-alvo | Muda o conjunto avaliado |
| A9 | Teste real usa curva central, semente 0, nos erros antigos | Intervalo dos primeiros meses depende de premissa |
| A10 | Previsão às 14h de terça, válida só no dia; instalação por bundle | Ajuste na execução |

## Open Questions (RESOLVED)

Resolvidas para o planejamento; a usuária ainda não respondeu a nenhuma.

1. **Curvas:** aprova a tabela proposta? Elas ficam congeladas no primeiro commit do protocolo. *A decidir no checkpoint do 02-01, recomendação "a tabela proposta" como padrão proposto.*
2. **Semana ausente:** ausente só no cenário lento (recomendado), ou também no central? *A decidir no checkpoint do 02-01, recomendação "ausente só no cenário lento" como padrão proposto.*
3. **Referências:** mediana igual ao número cru, sem corrigir o atraso (recomendado)? *A decidir no checkpoint do 02-01, recomendação "mediana igual ao número cru" como padrão proposto.*
4. **Push do protocolo:** quer enviar ao GitHub depois do commit do protocolo, para ter data registrada fora da sua máquina? Sem push a ordem só aparece no histórico local. *Perguntada no mesmo checkpoint; padrão sem push.*

A verificar na execução: agendador, versão do Python, estado do Git e presença do histórico no mini PC; se a segunda terça também chega sem a semana anterior.

## Sources

### Primárias (lidas nesta sessão)
- Bastos et al.: <https://arxiv.org/pdf/1709.09150> (seção 4.1)
- Mizzi et al.: <https://arxiv.org/pdf/2112.12101>
- Santos, UFRJ: <https://pantheon.ufrj.br/bitstream/11422/26731/1/GSantos.pdf>
- scoringutils: <https://epiforecasts.io/scoringutils/reference/wis.html>, `/log_shift.html` e `R/metrics-quantile.R`
- FluSight baseline: <https://raw.githubusercontent.com/cdcepi/FluSight-forecast-hub/main/model-metadata/FluSight-baseline.yml>
- InfoDengue, API: <https://info.dengue.mat.br/services/api/doc>
- Código, testes e listagem das cópias deste repositório

### Secundárias
- Koplewitz et al.: <https://pmc.ncbi.nlm.nih.gov/articles/PMC8824328> (lido por ferramenta que resume)
- `.planning/research/` (não reaberta nas fontes, salvo o atraso)

## Metadata

- Pilha: ALTA (stdlib, executada). Arquitetura: MÉDIA-ALTA. Curvas de atraso: BAIXA (só capital, 2011 a 2019). Teste real no mini PC: MÉDIA (servidor não inspecionado).
- Válida por 30 dias.
