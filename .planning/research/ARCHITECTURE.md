# Architecture Research

**Domain:** previsão probabilística semanal de dengue, 92 municípios do RJ, horizontes de 1 a 4 semanas
**Researched:** 2026-12-28
**Confidence:** MÉDIA. Alta para o acesso por versão e o formato das previsões; baixa para o atraso simulado, que depende de premissa.

Marcação: **[V]** verificado, com fonte; **[T]** testado aqui com dados sintéticos; **[S]** suposição ou proposta de desenho.

## Standard Architecture
A decisão central é guardar uma tabela só de casos **com versão** (o "arquivo") e uma função só, `ver_em(t)`, que devolve o que se sabia em `t`. O passado e o teste real diferem no conteúdo do arquivo, não no código. É o desenho do `epi_archive` com `epix_as_of`, do grupo Delphi [V: epiprocess]. O hubverse também recomenda a coluna `as_of` quando a fonte é revisada [V: target-data].

### System Overview
```
┌──────────────────────────────────────────────────────────────────┐
│ COLETA (rede)     baixar.py: historico* | clima* | semanal       │
├──────────────────────────────────────────────────────────────────┤
│ BRUTO (imutável)  dados/brutos/<fonte>/<data_hora>/ + manifesto  │
├──────────────────────────────────────────────────────────────────┤
│ ARQUIVO (versões) arquivo.py: bruto → casos com versao e origem  │
│                   atraso.py: simula versões antes de V0          │
├──────────────────────────────────────────────────────────────────┤
│ CORTE             arquivo.ver_em(t): única porta para os modelos │
├──────────────────────────────────────────────────────────────────┤
│ PREVISÃO          atributos.py → modelos.py ← backtest.py        │
├──────────────────────────────────────────────────────────────────┤
│ SAÍDA             previsões em quantis → metricas.py → relatorio │
└──────────────────────────────────────────────────────────────────┘
  * a criar ou ampliar     V0 = data do download único do histórico
```

### Component Responsibilities
| Component | Responsibility | Typical Implementation |
|-----------|----------------|------------------------|
| `baixar.py` | Única parte com rede. Falta o alvo `historico` e o clima dos 92 | `casos()` já aceita anos e municípios; `clima()` está fixo em 3 municípios e 2 anos [V: baixar.py] |
| `arquivo.py` | Ler pastas com manifesto, conferir hash, montar o arquivo, `ver_em(t)` | pandas |
| `atraso.py` | Gerar o triângulo de notificação simulado | numpy, semente fixa |
| `atributos.py` | Defasagens, sazonalidade, clima e população a partir de uma visão | A mesma função no treino e na previsão |
| `modelos.py` | Referências e LightGBM com a mesma interface | `ajustar(X, y)`, `prever(X)` → quantis |
| `backtest.py` | Percorrer origens, reajustar, gravar previsões | Laço simples; sem métrica aqui |
| `metricas.py` | WIS, cobertura, erro relativo | Lê só previsões e verdade |
| `relatorio.py` | Tabelas e figuras por horizonte, município e faixa de população | Lê só os escores |

## Recommended Project Structure
```
previsao-dengue-rj/
├── baixar.py  medir_*.py      # ficam onde estão: o mini PC já executa baixar.py
├── municipios_rj.csv
├── config.toml                # temporadas, quantis, cenários de atraso, sementes
├── previsao/
│   ├── __main__.py            # python -m previsao tudo
│   └── arquivo.py  atraso.py  atributos.py  modelos.py
│       backtest.py  metricas.py  relatorio.py
├── tests/                     # dados sintéticos; rodam sem rede e sem dados/
└── dados/                     # fora do Git
    ├── brutos/                # imutável
    ├── derivados/             # descartável, refeito pelo comando
    └── previsoes/
        ├── retrospectiva/<cenario>/<modelo>.csv.gz        # refeito
        └── tempo-real/<modelo>/<reference_date>-<modelo>.csv  # nunca sobrescrito
```

### Structure Rationale
- **`baixar.py` na raiz:** mover quebraria a coleta agendada, sem ganho.
- **`derivados/` separado de `previsoes/tempo-real/`:** o primeiro pode ser apagado; o segundo é a prova de que a previsão veio antes do resultado.
- **CSV:** são 2.576 linhas por modelo e origem (92 × 4 × 7 quantis), ou cerca de 402 mil em 156 origens. Não justifica `pyarrow`. Se STACK.md escolher Parquet, muda só a leitura e a gravação.
- **Raiz dos dados configurável:** `infodengue-semanal` ainda não existe em `dados/brutos/` nesta máquina [V: listagem]. As cópias ficam no mini PC e no disco de backup, então o caminho precisa entrar na configuração.

## Architectural Patterns
### Pattern 1: arquivo com versões e uma única função de corte
**What:** uma linha por `geocodigo, doenca, semana, versao`, com `casos` e `origem` (`simulado` ou `real`). `versao` é a data em que o valor ficou disponível.
**When to use:** em todo acesso a casos. Modelos e atributos nunca leem `brutos/`.
**Trade-offs:** mais linhas (cerca de 10 versões por semana); em troca, some o risco de dois caminhos de código divergirem.
```python
def ver_em(arq, t):  # [T] pandas 3.0.5; incluir doenca na chave
    v = arq[arq["versao"] <= t]
    return v.sort_values("versao").groupby(["geocodigo", "semana"], as_index=False).last()
```
Regras que saem daí [S]:
- **Baixar o histórico completo logo.** Uma semana antiga só fica visível a partir da `versao` do seu download. Se o histórico for baixado em fevereiro, as previsões reais de janeiro não terão passado para treinar. A cópia semanal não resolve: ela cobre só do ano `ano-2` em diante [V: baixar.py].
- Em janeiro de 2027 a cópia deixa de trazer 2024; vale a última versão conhecida, e `ver_em` já faz isso.
- Pasta sem `manifesto.json` é coleta incompleta e fica de fora, como `medir_casos.py` já faz [V].
- Clima e população seguem a mesma regra, com `disponivel_em`. No clima medido faltavam os 5 últimos dias [V: PROJECT.md]: usar 7 dias de folga e nunca clima observado da semana prevista.

### Pattern 2: atraso simulado que gera versões, e não um segundo caminho
**What:** cada total revisado é repartido por idade da notificação (multinomial). A soma acumulada vira linhas com `versao`, iguais às reais.
**When to use:** para versões anteriores a V0 e só em semanas maduras em V0 (10 semanas ou mais). De V0 em diante, entram as cópias reais.
**Trade-offs:** não reproduz correções para baixo, digitação em lote nem diferenças entre municípios.
```python
rng = np.random.default_rng([semente, int(geocodigo), semana.toordinal()])  # [T]
casos_por_versao = rng.multinomial(total, np.diff(np.r_[0, acumulado])).cumsum()
```
A semente por município e semana garante o mesmo sorteio com 3 ou 92 municípios [T].

**Ponto de partida:** na cidade do Rio, em 2011-2012, menos de 50% dos casos entravam em 1 semana, menos de 75% em 4 e no máximo 90% em 9. O artigo adota limite de 10 semanas [V: Bastos et al., p. 12]. Três ressalvas:
1. São **tetos**, não estimativas pontuais: usá-los como valores dá um cenário otimista.
2. O atraso ali vai do preenchimento da ficha à digitação, não do início dos sintomas [V]. Não confirmei qual data define `casos` no InfoDengue; se for a dos sintomas, o atraso é maior.
3. É uma cidade só, há mais de dez anos.

Rodar três cenários (sem atraso, base, pessimista) e publicar os três. Trocar a premissa pela medida quando houver umas 10 cópias semanais [S].

### Pattern 3: origem móvel com datas explícitas
**What:** cada origem prevê com o que veio antes dela, e o erro é medido por horizonte [V: Hyndman, tscv].
**When to use:** temporadas 2023-24, 2024-25 e 2025-26, com origens semanais e reajuste a cada 4 semanas para poupar CPU [S].
**Trade-offs:** reajustar menos piora um pouco o modelo, mas não vaza dado.

| Data | Definição proposta [S] |
|------|------------------------|
| `as_of` | Dia da cópia (terça); corta casos, clima e população |
| `reference_date` | Sábado que fecha a última semana epidemiológica completa antes de `as_of` |
| `target_end_date` | `reference_date + 7 × horizon`, fórmula do hubverse [V: tasks] |

Em 28/12 a semana 202651, encerrada no dia 26, ainda não estava na API [V: PROJECT.md]. O horizonte conta a partir de `reference_date`, e não da última semana presente; senão "1 semana" muda de sentido conforme o atraso. A cópia de 29/12 mostrará se a terça já traz a semana fechada.

### Pattern 4: modelo global com treino fiel à versão
**What:** um modelo para os 92 municípios, com população e horizonte como atributos. Métodos globais podem ser mais complexos e ainda generalizar, sem exigir séries parecidas [V: Montero-Manso e Hyndman].
**When to use:** no LightGBM, com `objective="quantile"`, um ajuste por quantil. As referências seguem a mesma interface e também produzem quantis, a partir dos próprios erros passados.
**Trade-offs:** sem escala por população, a capital domina o ajuste; prever incidência ou log ajuda [S].
- Atributos da linha de treino com origem `s` vêm de `ver_em(s)`; o alvo vem de `ver_em(t)` e só entra se a semana estiver madura em `t`. Treinar com semanas completas e prever com semanas incompletas ensina uma relação falsa [S].
- Ordenar os quantis e truncar em zero após prever. Usar `deterministic=true`, que promete resultado estável em CPU com os mesmos dados e parâmetros [V: LightGBM].
- Escolher hiperparâmetros **antes** da primeira temporada de teste.

### Pattern 5: previsões em linhas de quantis
**What:** `reference_date, as_of, horizon, target_end_date, geocodigo, target, output_type, output_type_id, value`. As três colunas `output_type`, `output_type_id` e `value`, e o nome `<data>-<modelo>.csv`, são do hubverse [V: model-output]. `as_of` na previsão é acréscimo deste projeto.
**When to use:** em todos os modelos, inclusive as referências.
**Trade-offs:** é "no estilo" hubverse, não um hub validado. Não vale montar `tasks.json` para um autor só.

Quantis sugeridos: 0,025; 0,1; 0,25; 0,5; 0,75; 0,9; 0,975. Ler `geocodigo` como texto.

## Data Flow
### Request Flow
```
python -m previsao tudo      (sem rede; parte do que já foi baixado)
  brutos → arquivo (real + simulado)
         → para cada origem t: ver_em(t) → atributos → ajustar/prever → quantis
         → verdade madura + quantis → escores → tabelas e figuras
```

### State Management
Não há banco nem estado oculto. Cada etapa lê e grava arquivos; `derivados/execucao.json` guarda commit, V0, hash dos manifestos, versões dos pacotes e semente. A coleta fica fora de `tudo`, porque muda os dados e está sujeita a bloqueio. `tudo --rapido` (poucos municípios e origens) serve para conferir o fluxo.

### Key Data Flows
1. **Retrospectiva:** origens anteriores a V0, versões simuladas, verdade = V0. Limite declarado: os totais já são revisados.
2. **Tempo real:** origem = cada cópia semanal. `python -m previsao prever` grava um arquivo novo e falha se ele já existir (modo `"x"`, como `baixar.py`).
3. **Pontuação:** só semanas com 10 ou mais de idade na versão usada como verdade, com a data dessa versão registrada. Vale também para o fim de 2026 na retrospectiva.
4. **WIS:** aproxima o CRPS e se separa em dispersão, subestimação e superestimação [V: Bracher et al.]. Com quantis simétricos e mediana, é a média de 2 × perda pinball [T: 3 casos conferidos]; dispensa biblioteca. Apresentar também em relação à referência, por município, para a capital não decidir a média.

## Scaling Considerations
| Scale | Architecture Adjustments |
|-------|--------------------------|
| 92 municípios, desde 2010 | Tudo em memória; cerca de 80 mil semanas-município e 800 mil linhas com versões |
| Mais doenças ou estados | `doenca` já está na chave; passar para Parquet |

### Scaling Priorities
1. **Primeiro gargalo, clima dos 92:** com 100 dias por página, 2010-2026 dá umas 62 páginas por município, ou 5.700 pedidos. A 10 pedidos por 62 s, são cerca de 10 horas. Testar se a API aceita `per_page` maior; tornar a coleta retomável, pois hoje uma falha perde a execução.
2. **Segundo gargalo, ajustes no backtest:** 39 reajustes × 7 quantis são 273 ajustes por cenário. Deve caber em CPU, mas não foi medido.

## Anti-Patterns
### Anti-Pattern 1: usar colunas calculadas hoje como se fossem da época
**What people do:** usam `casos_est`, `Rt`, `p_rt1`, `nivel` ou `notif_accum_year` como atributo no passado.
**Why it's wrong:** a API só devolve a versão atual [V: PROJECT.md], então esses valores podem embutir dados posteriores.
**Do this instead:** lista de colunas permitidas (`casos` e chaves). `casos_est` serve só no tempo real, lido da cópia da data, como comparação para a correção de atraso.

### Anti-Pattern 2: avaliar só com dados finais
**What people do:** cortam por semana e ignoram a versão.
**Why it's wrong:** gera estimativas otimistas demais de acerto [V: epipredict, backtesting].
**Do this instead:** cortar por `versao` e mostrar a diferença entre os cenários com e sem atraso.

### Anti-Pattern 3: infraestrutura antes do resultado
**What people do:** Airflow, MLflow, DVC ou banco para um projeto de um autor.
**Why it's wrong:** o fluxo é linear, os dados cabem em memória e nem podem ser versionados em público.
**Do this instead:** `__main__.py` com subcomandos. Rever só se a execução passar de cerca de uma hora.

### Testes que provam ausência de vazamento
| Teste | O que falha se houver vazamento |
|-------|----------------------------------|
| **Envenenamento:** trocar por 10⁶ tudo com `versao > t` | Visão, atributos e previsão em `t` têm de sair idênticos. A visão já passou [T] |
| **Remoção:** apagar tudo com `versao > t` | O mesmo resultado, por outro caminho |
| **Controle positivo:** incluir um atributo que vaza de propósito | O teste de envenenamento **precisa** falhar; senão, não prova nada |
| **Datas do treino** | Todo alvo usado em `t` tem `target_end_date` anterior a `t` e idade mínima |
| **Triângulo** | Simulado nunca decresce e termina no total revisado [T] |
| **Mesma porta** | Só `arquivo.py` lê `brutos/`; dados simulados e reais passam pela mesma `ver_em` |
| **WIS** | Bate com a fórmula por intervalos [T] |

Os testes não provam que os totais históricos são os que se conheciam na época. Isso só o tempo real mostra, e precisa estar no README.

## Integration Points
### External Services
| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| InfoDengue | Só via `baixar.py`, um pedido por vez | Responde 200 mesmo com erro; a checagem já existe [V: baixar.py] |
| Mosqlimate | Clima, com espera de 62 s no 429 | Exige chave; o `.env` nunca é lido por `previsao/` |
| Cópias semanais | Leitura de pasta configurável | O disco de backup pode estar desconectado: avisar qual foi a última cópia lida |

### Internal Boundaries
| Boundary | Communication | Notes |
|----------|---------------|-------|
| bruto ↔ arquivo | Arquivos + manifesto | Hash conferido |
| arquivo ↔ atributos | DataFrame já cortado | Atributos nunca recebem o arquivo inteiro |
| backtest ↔ métricas | Linhas de quantis | Permite pontuar de novo sem reajustar |
| calendário | `data_iniSE` como chave | 2025 tem 53 semanas epidemiológicas: "mesma semana do ano anterior" precisa de regra para a 53 |

### Build Order
1. **Histórico e arquivo:** baixar os 92 já, medir a cobertura, criar `arquivo.py` e `ver_em` com testes. É o ponto de parada se faltarem 3 temporadas. O clima pode baixar em paralelo.
2. **Avaliação com referências:** `atraso.py`, `backtest.py`, `metricas.py` e as três referências, já com quantis. Depende de 1.
3. **Previsão em tempo real das referências:** depende de 2 e deve começar logo, porque semana não prevista a tempo não se recupera.
4. **LightGBM:** primeiro só com casos, depois com clima. Depende de 2; o clima só trava a segunda parte.
5. **Relatório e comando único:** recortes por município e população, limitações. Depende de 2 e 4.

O comando `tudo` nasce na fase 2 e cresce; deixá-lo para o fim costuma revelar passos manuais esquecidos.

### Lacunas
- Data que define `casos` (sintomas ou notificação): a página de documentação da API não informa.
- Atraso real por município e disponibilidade da semana fechada na terça.
- `pop` muda ao longo dos anos ou repete o valor atual? Verificar no histórico.
- LightGBM 4.7.0 não está instalado; o pacote para Windows aceita Python 3.10 ou mais [V: PyPI], mas não foi testado no 3.14.7 desta máquina.

## Sources
Consultadas em 2026-12-28.
- epiprocess, arquivo com versões: https://cmu-delphi.github.io/epiprocess/articles/epi_archive.html
- epipredict, backtest fiel à versão: https://cmu-delphi.github.io/epipredict/articles/backtesting.html
- hubverse: https://docs.hubverse.io/en/latest/user-guide/model-output.html, `/target-data.html` e `/tasks.html`
- Bastos et al. (2019), atraso de notificação, lido o PDF (p. 1-6 e 11-13): https://arxiv.org/pdf/1709.09150
- Bracher et al., WIS (resumo): https://arxiv.org/abs/2005.12881
- Montero-Manso e Hyndman, modelos globais (resumo): https://arxiv.org/abs/2008.00444
- Hyndman e Athanasopoulos, origem móvel: https://otexts.com/fpp3/tscv.html
- LightGBM, parâmetros: https://lightgbm.readthedocs.io/en/latest/Parameters.html
- InfoDengue, documentação da API (não define as colunas): https://info.dengue.mat.br/services/api/doc
- PyPI: https://pypi.org/project/lightgbm/
- Locais: `.planning/PROJECT.md`, `baixar.py`, `medir_casos.py`, cabeçalhos em `dados/brutos/`

---
*Architecture research for: previsão probabilística de dengue no RJ*
*Researched: 2026-12-28*
