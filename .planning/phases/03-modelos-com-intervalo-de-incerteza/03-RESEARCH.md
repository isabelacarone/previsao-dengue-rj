# Phase 3: Modelos com intervalo de incerteza - Research

**Researched:** 2026-12-30
**Domain:** previsão semanal em quantis (LightGBM e AutoARIMA), avaliação no tempo sem vazamento, calibração de intervalos
**Confidence:** MEDIUM. O que é biblioteca foi conferido no código, na documentação ou em experimento com dados sintéticos. Atributos, grade e calibração são escolhas de desenho, sem teste nos dados reais (de propósito).

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Modelo escolhido
- **D-01:** LightGBM e AutoARIMA disputam nas temporadas anteriores ao teste, e o vencedor é "o modelo escolhido" daquela temporada. A versão (com ou sem clima, com ou sem tratamento do atraso) também é escolhida ali. O escolhido pode mudar de uma temporada para outra.
- **D-02:** A tabela do teste mostra os dois modelos e as três referências, mesmo que o escolhido perca. Escolher pelo resultado do teste é proibido.

#### Escolha de parâmetros e variáveis (MODEL-03)
- **D-03:** A escolha é refeita para cada temporada de teste, com as três temporadas anteriores e só com o que se sabia na data. Para 2024-25, são 2021-22, 2022-23 e 2023-24. Um registro mostra o que foi usado em cada uma.

#### Atraso (MODEL-05)
- **D-04:** O tratamento supõe sempre a curva central, nos três cenários. Esse é o resultado que conta, comparado com não tratar.
- **D-05:** Ao lado sai o tratamento que conhece a curva certa de cada cenário, marcado como limite otimista. Ele só precisa de rodadas extras nos cenários rápido e lento, porque no central os dois são iguais. Não entra na disputa de D-01 nem no critério de D-07.
- **D-06:** Declarar: no cenário central, que dá o número principal, o tratamento acerta a curva da simulação. O ganho medido ali é otimista.

#### Critério de "ajuda" (MODEL-05 e MODEL-06)
- **D-07:** Clima ou tratamento do atraso "ajuda" só se o erro (WIS em log) cair nas três temporadas, no cenário central. Se cair em uma ou duas, o texto diz "inconclusivo". Se não cair em nenhuma, "não ajudou".

#### Uso do teste
- **D-08:** O primeiro resultado do teste vale, mesmo negativo. Depois dele, só se corrige defeito de código, com registro. Uma melhoria sai como versão posterior, ao lado da primeira.

#### Simulações
- **D-09:** O modelo escolhido roda com as 10 sementes do protocolo. O outro modelo e as comparações de clima e de atraso rodam com 3. Toda comparação usa as mesmas sementes dos dois lados.
- **D-10:** A forma do AutoARIMA é escolhida uma vez por temporada e município. Os dados novos entram toda semana.

#### Teste real
- **D-11:** O modelo escolhido entra na previsão semanal do mini PC nesta fase, assim que for congelado. Grava em arquivo separado, e uma falha dele não pode afetar a coleta nem as referências. Semana perdida é lacuna e não se refaz.

#### Padrões informados à usuária e aceitos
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

### Deferred Ideas (OUT OF SCOPE)
None. A discussão ficou dentro do escopo da fase.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| MODEL-01 | LightGBM para o estado todo, 9 quantis, sem negativo nem cruzamento | Padrões 2 e 5 |
| MODEL-02 | AutoARIMA por município na mesma comparação | Padrão 3 |
| MODEL-03 | Parâmetros e variáveis só com temporadas anteriores | Padrão 6 (disputa) e orçamento |
| MODEL-04 | Intervalos calibrados só com erros já observáveis | Padrão 4 |
| MODEL-05 | Tratar contra não tratar o atraso, nos três cenários | Padrão 1 |
| MODEL-06 | Ganho do clima, só com clima disponível na data | Padrões 2 e 3 (clima defasado 6 semanas) |
| MODEL-07 | Doença como parâmetro, só dengue treinada | Padrão 8 |
</phase_requirements>

## Summary

A fase cabe nas bibliotecas já testadas (LightGBM 4.7.0, StatsForecast 2.1.1, pandas 2.3.3, NumPy 2.5.5, Python 3.14). O trabalho difícil é organizar muitas rodadas sem vazamento e sem olhar o teste. A unidade de trabalho deve ser **(configuração, cenário, semente, temporada)**, gravada em disco e nunca recalculada. Disputa, teste e calibração leem as mesmas unidades.

Três achados mudam o desenho:

1. **Dividir as defasagens pela fração vista não muda nada numa árvore.** Com uma curva única, `log1p(v / p(k))` só reescala cada coluna sem mudar a ordem, e o LightGBM deu previsão idêntica em dado sintético (diferença máxima 0,0). O tratamento só tem efeito por atributos que misturam semanas (média recente, variação) e pelo alvo relativo a essa média. Por isso o alvo relativo é obrigatório aqui.
2. **O AutoARIMA pode "congelar" um município.** Se no dia da escolha a série está parada, ele devolve um modelo que prevê zero para sempre, mesmo que os casos subam. Precisa de regra de reserva.
3. **A escolha para a previsão real de 2026-27 é uma quarta disputa** (2023-24 a 2025-26), que não estava na conta.

**Primary recommendation:** reajuste do LightGBM a cada 8 semanas, 200 árvores, 1 thread por processo e 6 processos. São cerca de 15 h de LightGBM no pior caso provável e algumas horas de AutoARIMA (calculado), em duas noites, com retomada. Commitar `modelos.toml` antes de calcular qualquer erro.

## Project Constraints (from CLAUDE.md)

Não há `CLAUDE.md` no repositório. Valem os das pastas acima e o global:

- `export UV_PROJECT_ENVIRONMENT=.venv` antes de **todo** comando `uv`. A variável padrão aponta para o ambiente de outro projeto.
- Commits atômicos, com o porquê. Sem push sem pedido.
- Texto em português para gente ler (README, por exemplo) passa pela skill `humanizador-ptbr`. Não vale para código, commit nem dado.
- Marcar o que é comprovado e o que é suposição.
- Nunca ler `.env` nem chaves. Não usar conteúdo da pasta `elo`.
- Do projeto: nenhum erro, contagem ou tabela de resultado em `.planning/` ou no Git antes da licença. Isso vale para os SUMMARY da execução.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| O que se sabia na data | `previsao/arquivo.py` | — | Único caminho de leitura. Modelos não abrem arquivo direto |
| Atributos e tratamento do atraso | módulo de atributos (novo) | `atraso.py` | Transformação pura sobre o que `Arquivo` devolve |
| Treino e previsão | módulos LightGBM e ARIMA (novos) | — | Só recebem matrizes |
| Calibração, disputa, notas | módulos novos sobre os quantis gravados | `metricas.py` | Não precisam reajustar modelo |
| Previsão semanal | módulo novo, pasta própria | systemd no mini PC | Falha isolada (D-11) |
| Resultados | `dados/`, fora do Git | — | Licença |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| lightgbm | 4.7.0 (publicada em 2026-07-18) | 9 modelos quantílicos | `objective="quantile"`, NaN nativo, `deterministic` [CITED: lightgbm.readthedocs.io/en/v4.7.0/Parameters.html] |
| statsforecast | 2.1.1 (2026-07-16) | `AutoARIMA` por município | `fit`, `forward` e `level` [VERIFIED: código instalado, `models.py`] |
| numpy | 2.5.5 | matrizes, calibração | Já testada no Windows e no mini PC (CONTEXT) |
| pandas | 2.3.3 | dependência do StatsForecast (`<3.0.0`) | [VERIFIED: metadados do pacote]. O código novo não precisa usar |

Já existentes: duckdb 2.0.1 (ler as notas das referências) e pytest 9.2.0.

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Calibração própria (CQR) | MAPIE | Traz scikit-learn para uma função de 20 linhas |
| `AutoARIMA.forward` | `cross_validation(refit=...)` | Recebe uma tabela só, não representa o que se via em cada data |

**Installation** (grupo separado, para que coleta e referências não dependam dele):
```bash
export UV_PROJECT_ENVIRONMENT=.venv
uv add --group modelos "lightgbm==4.7.0" "statsforecast==2.1.1" "pandas==2.3.3" "numpy==2.5.5"
uv run --locked --group modelos pytest
```
Os módulos atuais não podem importar as bibliotecas novas. Que `uv run` sem o grupo não desinstala os pacotes dele é [ASSUMED]; por isso o mini PC usa ambiente separado.

## Package Legitimacy Audit

O `slopcheck` **não foi rodado** (não está instalado). Pela regra, os quatro ficam como `[ASSUMED]` e o planner põe um `checkpoint:human-verify` antes do `uv add`. São os mesmos que já foram instalados no teste de viabilidade.

| Package | Registry | Age | Downloads | Source Repo | slopcheck | Disposition |
|---------|----------|-----|-----------|-------------|-----------|-------------|
| lightgbm | PyPI | desde 2017 | não conferido | github.com/lightgbm-org/LightGBM | não rodado | [ASSUMED], checkpoint |
| statsforecast | PyPI | desde 2021 | não conferido | github.com/Nixtla/statsforecast | não rodado | [ASSUMED], checkpoint |
| pandas | PyPI | desde 2009 | não conferido | github.com/pandas-dev/pandas [ASSUMED] | não rodado | [ASSUMED], checkpoint |
| numpy | PyPI | desde 2006 | não conferido | github.com/numpy/numpy [ASSUMED] | não rodado | [ASSUMED], checkpoint |

**Removidos:** nenhum. **Suspeitos:** nenhum.

## Orçamento de computação (pergunta 1)

### Custos usados

| Item | Valor | Origem |
|---|---|---|
| 9 quantis, 300 árvores, 4 threads, dado real | 60 s no PC, 35 s no mini PC | medido (CONTEXT) |
| 9 quantis, 300 árvores, 4 threads, 234 mil x 21 sintéticas | 56,5 s | medido aqui (bate com o de cima) |
| 9 quantis, 200 árvores, 31 folhas, 4 threads | 31 a 33 s | medido aqui, sintético |
| O mesmo, por ajuste, com 3 processos x 2 threads | 24 s | calculado de 67 s / 3 |
| O mesmo, com 6 processos x 1 thread | 19,5 s | calculado de 117 s / 6 |
| 5 processos x 2 threads, sem `OMP_WAIT_POLICY` | 23 s | calculado de 116 s / 5 |
| Valor adotado na conta | **25 s** | folga sobre os medidos |
| AutoARIMA: escolher a forma, 92 municípios, sem clima | cerca de 3 min | medido (CONTEXT) |
| AutoARIMA: `forward`, por município e data | cerca de 5 ms | medido aqui, sintético |

O computador tem 12 processadores lógicos (medido). Paralelismo rende pouco, cerca de 1,5x sobre um processo com 4 threads.

### Unidade de trabalho

Uma temporada tem cerca de 55 datas de previsão. Com reajuste a cada 8 semanas são **7 ajustes por unidade**: cerca de 3 min de LightGBM (calculado) e 3,5 min de AutoARIMA em um processo (calculado).

### Rodadas exigidas

Grade: LightGBM com 2 tamanhos x clima (2) x tratamento (2) = 8 configurações. AutoARIMA com Fourier (0 ou 2) x clima x tratamento = 8. Disputa com as sementes 0, 1 e 2, só no cenário central.

Contagem em unidades, para o LightGBM, supondo que ele seja o escolhido nas três temporadas com a mesma configuração (c = clima, a = tratamento da vencedora):

| Bloco | Conta | Unidades | Novas |
|---|---|---|---|
| Disputa, 2020-21 a 2024-25 (D-01, D-03) | 8 x 3 sementes x 5 temporadas | 120 | 120 |
| Escolhida (c, a): 3 cenários x 10 sementes x 2022-23 a 2025-26 | 3 x 10 x 4 | 120 | 111 |
| Trocar o tratamento (MODEL-05), 3 cenários x 3 sementes | 3 x 3 x 4 | 36 | 27 |
| Trocar o clima (MODEL-06), central x 3 sementes | 3 x 4 | 12 | 3 |
| Limite otimista (D-05), rápido e lento x 3 sementes | 2 x 3 x 4 | 24 | 24 |
| Revisado, 1 semente | 1 x 4 | 4 | 4 |
| Disputa de 2026-27: 2025-26 das outras 5 configurações | 5 x 3 | 15 | 15 |
| **Total** | | | **304** |

2022-23 entra nos blocos de teste como **aquecimento** da calibração (os erros que 2023-24 usa). O que a disputa já calculou (central, sementes 0 a 2, até 2024-25) é reaproveitado. As três janelas de disputa se sobrepõem: somam 9 temporadas, mas são 5 distintas.

| Cenário de custo (tudo calculado) | Unidades | LightGBM |
|---|---|---|
| Recomendado: 8 semanas, 200 árvores, 25 s | 304 | 14,8 h |
| AutoARIMA escolhido (LightGBM só com 3 sementes) | 220 | 10,7 h |
| Configuração vencedora muda entre temporadas (aquecimento duplicado) | até cerca de 390 | até 19 h |
| Plano B: reajuste a cada 13 semanas (5 ajustes) | 304 | 10,6 h |
| Referência: 4 semanas (14 ajustes), 300 árvores, 60 s | 304 | 71 h |

AutoARIMA com a mesma estrutura: até 304 x 3,5 min = 18 h em um processo (calculado), ou 4 a 6 h com 6 processos (suposição de ganho 3 a 4x; o tempo com clima e Fourier não foi medido nos dados reais).

### Recomendação

- Reajuste a cada **8 semanas**, contado da primeira data de cada temporada. A mesma regra na disputa, no teste e no teste real.
- 200 árvores, `max_bin=63`, `num_threads=1`, 6 processos, `OMP_WAIT_POLICY=PASSIVE`.
- D-09 fica intacto: 10 sementes para o escolhido, 3 para o resto.
- Antes de commitar `modelos.toml`, um **piloto de tempo** (unidades de 2020-21, sem calcular erro). Se a projeção passar de 24 h, mudar para 13 semanas antes do commit.
- Gravar cada unidade de forma atômica, com o hash das regras e o commit, para retomar. Se o código vigiado mudar, a unidade é refeita.
- Rodar o AutoARIMA com 10 sementes só nas temporadas em que ele for o escolhido (mesma regra do LightGBM).
- Não usar o mini PC no lote: os resultados entre máquinas não foram comparados.

## Architecture Patterns

### System Architecture Diagram

```
dados/brutos ──> Arquivo.valor / clima (o que se sabia em r)
                        │
                        v
             atributos por (cenário, semente): uma vez por data r
                        │            (tratamento: divide pela curva)
             ┌──────────┴───────────┐
             v                      v
     LightGBM (ajuste a         AutoARIMA (forma em t_S,
     cada 8 semanas)            forward toda semana)
             └──────────┬───────────┘
                        v
        quantis brutos, ordenados, >= 0  ──> unidade em disco
                        │
                        v
          calibração (só erros maduros em t) ──> quantis calibrados
                        │
          ┌─────────────┼──────────────────┐
          v             v                  v
   disputa por S   notas do teste     cobertura antes/depois
   (verdade como   (verdade = total,
    vista em t_S)   mesmos casos das referências)
          v
   selecao.json ──> previsão semanal (2026-27), pasta própria
```

### Recommended Project Structure
```
modelos.toml                  # regras congeladas (D-12)
previsao/atributos.py         # o que se sabia em r, com e sem tratamento
previsao/modelo_lgbm.py
previsao/modelo_arima.py
previsao/calibrar.py
previsao/experimento.py       # unidades, disputa, notas, tabelas
previsao/prever_modelo.py     # teste real
tests/test_vazamento_modelos.py
dados/previsoes/modelos/      # unidades
dados/previsoes/tempo-real-modelo/
dados/derivados/modelos/      # selecao.json, tabelas, erros usados
```

### Pattern 1: tratamento do atraso (pergunta 4)

**O que é:** se na idade 0 só se vê 35% dos casos, 7 casos vistos viram 7 / 0,35 = 20 esperados.

```python
p = atraso.curva(protocolo, curva_suposta)      # "central" sempre (D-04)
idade = (sabado_ref(t) - sabado_da_semana) // SEMANA
corrigido = visto / p[min(idade, len(p) - 1)]   # sem tratar: corrigido = visto
```

- **Divisão por zero:** impossível. A menor fração é 0,35 na central e 0,25 na lenta [VERIFIED: protocolo.toml].
- **Zero continua zero.** A correção não inventa casos onde nada foi visto. Declarar.
- **Contagem pequena:** 1 caso vira 2,9. A transformação `log1p` segura o salto; não arredondar.
- **Semana 0 ausente (lento):** fica NaN. Não dividir e não preencher com zero.
- **Cenário errado de propósito:** tratar com a central no rápido superestima (vê 50%, supõe 35%); no lento subestima. É o que D-04 quer medir.
- **Limite otimista (D-05):** `curva_suposta = cenário`. Só nas rodadas rápida e lenta, fora da disputa e do veredito.
- **Revisado:** não há atraso; `p = 1` e existe uma versão só.
- **Teste real:** curva central.

Dizer no texto que, no LightGBM, o modelo já aprende parte da correção sozinho (vê o passado parcial e o alvo completo). Um ganho pequeno ali é esperado pelo desenho.

### Pattern 2: LightGBM (pergunta 3)

**Alinhamento treino e previsão.** Os atributos da origem r saem de `Arquivo.valor(geo, d, r)`, ou seja, parciais como na época. Calculados **uma vez** por (cenário, semente) e reaproveitados em todas as configurações e reajustes.

**Alvo do treino.** `y = Arquivo.valor(geo, semana_alvo, t_ajuste)`, só com `sabado_alvo <= sabado_ref(t_ajuste) - 10 semanas`. Nunca `Arquivo.total`. O valor "como visto no ajuste" é mais completo que o da idade 10 para semanas antigas e continua honesto.

**Escala.** Seja `w_k` o valor de k semanas antes do sábado de referência (corrigido ou não) e `b = log1p(média de w_0..w_3 presentes)`. O alvo é `z = log1p(y) - b`. Os quantis voltam com `expm1(b + q_z)`. Como a árvore não passa dos valores de `z` vistos no treino, mas `b` acompanha o nível atual, o nível previsto pode passar do máximo histórico. Uma subida **mais rápida** que todas as vistas continua fora de alcance: observar 2023-24 e declarar.

**Atributos** (lista fechada, [ASSUMED] como escolha):

| Grupo | Atributos |
|---|---|
| Recente | `log1p(w_k) - b`, k = 0..5 |
| Nível | `b`; incidência `log1p(média x 100 mil / pop)`; `log(pop)` publicada até a data |
| Ano anterior | semana `alvo - 52` e média de `alvo - 54..alvo - 50`, ambas menos `b` |
| Calendário | seno e cosseno da semana-alvo; `h` |
| Estado | soma dos 92 recente menos a de 4 semanas antes, em `log1p` |
| Clima (só na versão com) | `temp_med`, `umid_med`, `precip_tot`: média das 4 semanas até `s - 2 semanas` e das 4 anteriores, onde `s = sabado_ref(r)` |

Um modelo só para os 4 horizontes, com `h` como atributo. Sem geocódigo como categoria e sem ano.

**Clima disponível.** Em `t = s + 3 dias`, o corte `t - 14` deixa como última semana a de `s - 14 dias`. Ler por `Arquivo.clima(r)`, que aplica a folga. Semana faltando: NaN.

**Parâmetros:**
```python
base = dict(objective="quantile", alpha=a, learning_rate=0.05, max_bin=63,
            deterministic=True, force_col_wise=True, seed=0, num_threads=1, verbosity=-1)
grade = {"pequeno": dict(num_leaves=15, min_data_in_leaf=200),
         "grande":  dict(num_leaves=63, min_data_in_leaf=100)}
# 200 árvores; sem bagging nem feature_fraction (nada aleatório)
```

- Dois treinos deram a mesma previsão, e 1 thread igual a 4 threads [VERIFIED: experimento sintético]. A documentação promete isso só para os mesmos dados, parâmetros, binário e sistema [CITED: Parameters, `deterministic`]. Entre Windows e mini PC não foi conferido.
- `monotone_constraints` **não funciona** com `quantile` (erro fatal) [VERIFIED: experimento e `gbdt.cpp`]. `linear_tree` é aceito, mas não usar: extrapola sem controle.
- Quantis cruzam: 2,2% das linhas no teste sintético. Sempre `np.sort` e depois `max(0, ...)`.

**Teste real:** reajuste nas mesmas datas do calendário. Na terça, achar a última data de ajuste `<= t` e treinar com o que se sabia nela. Não guardar arquivo de modelo.

### Pattern 3: AutoARIMA (pergunta 5)

```python
# Source: statsforecast 2.1.1, models.py e arima.py (lidos) + experimento sintético
m = AutoARIMA(season_length=1, seasonal=False, max_d=1)
m.fit(y_em_tS, X=X_em_tS)                        # forma e coeficientes, uma vez (D-10)
r = m.forward(y_em_t, h=4, X=X_em_t, X_future=X_futuro, level=[50, 80, 90, 95])
# 9 quantis: lo-95, lo-90, lo-80, lo-50, mean, hi-50, hi-80, hi-90, hi-95  -> expm1, >= 0
```

- **Transformação:** `y = log1p(corrigido ou visto)`, série inteira desde 2010 como se via na data. Quantis passam pela volta `expm1` sem ajuste de viés.
- **Forma:** em `t_S`, a primeira data da temporada, por município, cenário, semente e versão. Nas semanas seguintes, `forward` mantém ordem, coeficientes e `sigma2` e só atualiza o estado [VERIFIED: código `arima2` e experimento]. `max_d=1` evita previsão explosiva em log (escolha).
- **Semana ausente:** deixar `NaN` na posição dela, inclusive no fim. Com o último valor `NaN`, o passo 1 já pula a lacuna e `h` continua contando do sábado de referência [VERIFIED: experimento]. Não deslocar índices.
- **Série parada (obrigatório).** Com tudo zero, o ajuste devolve constante com `sigma2 = 0`; com casos raros, devolve (0,0,0) sem média. Nos dois, `forward` prevê zero mesmo com casos novos [VERIFIED: experimento]. Regra: se a forma escolhida tiver `p = d = q = 0`, usar passeio aleatório naquela temporada: ponto = último `y` presente, desvio do passo h = `sqrt(h x média das diferenças² das últimas 52 semanas)`. Contar e registrar quantos municípios caíram nisso (em `dados/`).
- **Erro no ajuste:** mesma reserva, com registro. Nunca deixar o município sem previsão.
- **Fourier:** entra como o "parâmetro" do AutoARIMA na disputa, K = 0 ou 2 pares de seno e cosseno de período 52,18, como coluna de `X`. Funciona com `forward` [VERIFIED: sintético]. Sazonalidade de 52 semanas do próprio ARIMA fica fora (não terminou em 45 s, CONTEXT).
- **Clima como exógena:** o valor da semana w é o clima de `w - 6 semanas`. Assim as linhas futuras de 1 a 4 semanas já são conhecidas (4 de horizonte + 2 de folga), sem prever o tempo. Mesmas três variáveis. Falta de valor: repetir o último disponível. Começar a série na primeira semana com exógena completa.
- **Saída:** `lo-*` e `hi-*` podem vir como `Series`; converter com `np.asarray`.
- **Threads:** 1 por processo.

### Pattern 4: calibração (pergunta 6, MODEL-04, D-13)

CQR: ver quanto o observado escapou dos intervalos passados e alargar ou estreitar os novos pelo mesmo tanto.

Para cada intervalo (95, 90, 80, 50), na escala `log1p`:

```python
E = max(lo - y, y - hi)                      # por previsão passada elegível
k = ceil((n + 1) * cobertura); Q = sorted(E)[min(k, n) - 1]
lo_novo = min(lo - Q, mediana); hi_novo = max(hi + Q, mediana)
# depois: expm1, >= 0, arredondar a 6 casas, sort dos 9
```

- **Mediana não muda.**
- **Elegível em t:** previsões fora da amostra, feitas em origens passadas, com `sabado_alvo <= min(sabado_ref(t) - 10 sem, t - 10 sem - 3 dias)`, o mesmo limite de `Referencias`. `y = Referencias(a).observado(geo, domingo_alvo)`, o valor na idade 10.
- **Janela:** últimas 52 semanas-alvo elegíveis.
- **Grupo:** `h` x nível recente visto (média de `w_0..w_3` sem correção: 0; até 10; acima de 10). 12 grupos.
- **Poucos erros:** menos de 200 no grupo, `Q = 0`. É o que acontece no começo de 2020-21.
- **Cada unidade calibra com a própria configuração, cenário e semente**, na temporada S-1 e nas semanas maduras de S.
- **Zeros:** onde tudo é zero, `E = 0` e o intervalo cobre acima do nominal. Não forçar. Publicar cobertura por grupo e a largura.
- **Sem garantia:** o CQR supõe dados permutáveis, e epidemia não é. Publicar a cobertura observada antes e depois.
- **Viés conhecido:** o valor na idade 10 fica um pouco abaixo do total (cerca de 90% na central). É a mesma régua das referências; declarar.
- **Registro (critério 2 do ROADMAP):** por unidade e data, primeira e última semana-alvo dos erros usados e quantos por grupo.

### Pattern 5: negativos e cruzamento

Ordem fixa: voltar da escala log, cortar em zero, arredondar a 6 casas, ordenar. Aplicar nos quantis brutos e de novo nos calibrados. Teste automático em todas as saídas.

### Pattern 6: disputa sem vazamento (pergunta 2, MODEL-03)

**Dados antes de 2020-21:** casos e clima começam em 2010-01-03 [VERIFIED: leitura local]. A disputa mais antiga treina com cerca de 10 anos.

Para cada temporada S em `{2023-24, 2024-25, 2025-26, 2026-27}`:

1. `t_S` = primeira data de previsão de S (quatro semanas antes da primeira semana-alvo).
2. Candidatos: as 16 configurações, rodadas em S-3, S-2 e S-1, central, sementes 0, 1 e 2.
3. Verdade da disputa: valor na idade 10, só alvos com `sabado_alvo <= sabado_ref(t_S) - 10 sem`. **Nunca o total final.** As últimas semanas de S-1 ficam de fora (são de baixa temporada).
4. Critério: WIS em log **calibrado**, média por temporada (municípios, h 1 a 4, sementes), depois média simples das três. Mesmos casos para todos os candidatos.
5. Melhor configuração de cada modelo; entre as duas, a menor é o "escolhido".
6. Empate (diferença menor que 1e-6): sem clima, sem tratamento, menor tamanho ou K, AutoARIMA.
7. Gravar `selecao.json`: `t_S`, temporadas, corte da verdade, notas de cada candidato, vencedores.

**Reusar temporada de teste como disputa de outra não é vazamento**, porque em `t_S` ela já era passado. Os riscos são outros:

- Alguém olhar 2023-24 e mudar algo que afeta 2024-25. Solução: regras commitadas antes; **um comando** roda disputa e teste; nada é impresso até o fim; D-08 vale.
- Os três testes não são independentes. Declarar.
- Quem desenhou os atributos já sabia que 2024 foi recorde (o alvo relativo vem em parte disso). Declarar no texto: a grade não usou erros, mas usou conhecimento geral do período.
- 2020-21 e 2021-22 são anos de pandemia, atípicos. Declarar.

Ordem de execução: código e testes com dado sintético → piloto de tempo → **commit de `modelos.toml`** (antes de qualquer erro, inclusive de 2020-23) → todas as unidades → disputa → notas → tabelas. A disputa de S-1 para trás já calcula erro em 2023-24, que é teste: por isso o commit vem antes dela.

### Pattern 7: integração (pergunta 7)

**Referências intactas.** Não mexer em `NOMES` nem rodar `avaliar.passado` com modelos. `experimento.py` lê `previsoes/retrospectiva/notas.csv.gz` (DuckDB), que tem todas as sementes, e pontua os modelos **exatamente nos mesmos casos** (município, alvo, h, cenário, semente). Caso sem previsão do modelo é erro e para a rodada. Conferir em `passado.json` se o `sha256_protocolo` é o atual.

**Tabelas:**

| Tabela | Sementes | Linhas |
|---|---|---|
| Principal (D-02) | 0, 1, 2 para todos | LightGBM, AutoARIMA (cada um na sua melhor configuração de S) e 3 referências |
| Escolhido | 0 a 9 | escolhido e 3 referências |
| Atraso (MODEL-05) | 0, 1, 2 | tratar, não tratar, otimista, nos 3 cenários, por modelo |
| Clima (MODEL-06) | 0, 1, 2 | com e sem, central, por modelo |
| Cobertura (D-13) | as da linha | antes e depois |

Nas comparações, fixar o outro fator na escolha do modelo para aquela temporada. Veredito de D-07: média do WIS em log da temporada (h 1 a 4 juntos, 92, sementes 0 a 2, central), um veredito por modelo; "cair" é estritamente menor. Por horizonte vai como detalhe, sem veredito.

**Regras e proveniência (D-12).** `modelos.toml` com: grades, atributos, reajuste, sementes da disputa e das comparações, critério, desempate, calibração, reserva do ARIMA, `[doencas] treinadas = ["dengue"]`, versões das bibliotecas. Acrescentar a `VIGIADOS`: `modelos.toml`, `pyproject.toml`, `uv.lock`. Criar `proveniencia_modelos()` que chama `proveniencia()` e soma `commits_modelos`, `sha256_modelos` (com fim de linha normalizado) e as versões instaladas. Os testes de `test_protocolo.py` criam repositório sem esses arquivos; `git status` aceita caminho inexistente [ASSUMED], conferir rodando os testes.

**Teste real (D-11).**
- `prever_modelo.py`, pasta `previsoes/tempo-real-modelo/`, mesmas colunas de `prever.COLUNAS` (`referencia` = nome do modelo), mesma publicação atômica (reusar `_gravar` por extração, sem mudar o que as referências gravam).
- Nunca gravar na pasta das referências: `avaliar.tempo_real` exige o conjunto exato de `NOMES`.
- Congelar = `modelos.toml` commitado + `selecao.json` de 2026-27 com o sha registrado. Antes disso, não grava.
- Cenário central, semente 0 (como `[teste_real]`). Os erros da calibração são recalculados a cada terça a partir das cópias e do histórico: sem estado novo. Estimativa de 7 ajustes x 35 s, cerca de 5 min no mini PC (calculado).
- Unidade e temporizador systemd **próprios**, depois da previsão das referências, com limite de tempo. Ambiente próprio do grupo `modelos`. Atualizar o clone do mini PC muda também o código das referências: rodar `prever --ensaio` depois. Instalar exige autorização da usuária.
- A nota do teste real dos modelos pode ficar para a fase 4: a primeira só sai cerca de 10 semanas depois.

### Pattern 8: doença como parâmetro (MODEL-07, D-15)

`--doenca dengue` (padrão) em `experimento` e `prever_modelo`. Doença fora de `treinadas`: mensagem "não há modelo treinado para X" e código de saída próprio, antes de ler dado. Em `arquivo.py`, o mínimo: `Arquivo(..., doenca="dengue")` usado no prefixo de `_itens_de_dengue`; as referências não mudam.

### Testes (pergunta 8)

Base: `montar` e `verificar_sem_vazamento` de `tests/test_vazamento.py`, com tamanhos pequenos injetáveis (poucas árvores, `min_data_in_leaf` baixo). A coleta sintética de clima cobre só o Rio e 2022 em diante: ampliar se precisar.

| Teste | Caso proposital que precisa falhar |
|---|---|
| Envenenar tudo depois de `t` não muda os quantis (LightGBM, AutoARIMA, calibrados; 3 cenários; com e sem clima) | Construtor de atributos que lê a semana seguinte |
| Treino sem linha com alvo depois do corte | Versão sem o corte (o veneno acusa) |
| Alvo do treino igual a `Arquivo.valor(..., t_ajuste)`, no cenário lento | Versão com `Arquivo.total` |
| Calibração: alvo mais novo usado `<= limite` | Versão que aceita alvo com idade 0 |
| Disputa de S não muda se a verdade depois de `t_S` for alterada | Disputa que pontua com o total |
| Quantis ordenados e não negativos | — |
| Série parada no ARIMA não fica presa em zero | — |
| Tratamento: semana ausente continua ausente | — |
| Doença sem modelo avisa e sai | — |

Atenção: o veneno **não** pega o uso do total de semanas antigas (os totais anteriores a `t` são iguais nas duas pastas). Por isso os testes de alvo e de disputa são separados. Usar `pytest.importorskip` nos testes de modelo e conferir que, com `--group modelos`, nenhum foi pulado.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Regressão quantílica | árvore própria | `lightgbm` | — |
| Escolha da ordem do ARIMA | busca própria | `AutoARIMA` | Testes de raiz e busca passo a passo |
| Visibilidade por data | leitura nova dos CSV | `Arquivo.valor`, `clima` | Único ponto já testado |
| Curva de atraso | interpolar de novo | `atraso.curva` | — |
| WIS e cobertura | fórmula nova | `metricas.py` | Mesma régua das referências |
| Gravação que não sobrescreve | novo esquema | o de `prever.py` | Já trata queda no meio |

A calibração é o único pedaço feito à mão (poucas linhas).

## Common Pitfalls

1. **Tratamento sem efeito no LightGBM.** Aparece quando só há defasagens divididas. Sinal: tratar e não tratar dão números quase iguais. Usar o alvo relativo e os atributos do Pattern 2.
2. **Treinar com o total final.** Parece inofensivo ("é passado"), mas na época aquele número não existia. Testado em separado.
3. **Município congelado em zero no ARIMA.** Regra de reserva.
4. **Disputa pontuada com o total.** Usar idade 10 com corte em `t_S`.
5. **Aquecimento esquecido.** Sem 2022-23 nos cenários rápido e lento e nas sementes 3 a 9, 2023-24 sai quase sem calibração.
6. **Cobertura em zeros.** Cobre demais nos municípios pequenos. Mostrar largura e grupo.
7. **Rodada interrompida.** 15 h ou mais: retomar por unidade, impedir suspensão do Windows durante o lote.
8. **Threads demais.** 6 processos com 4 threads cada se atrapalham. `num_threads=1`.
9. **`uv` no ambiente errado.** Exportar a variável.
10. **Erro impresso no log ou copiado para SUMMARY.** O andamento só mostra unidade e tempo.

## State of the Art

| Ideia anterior (pesquisa do projeto) | Agora | Por quê |
|---|---|---|
| Reajuste a cada 4 semanas | 8 semanas | Custo com 10 sementes |
| Calibrar só se a cobertura falhar | Sempre, com antes e depois | MODEL-04 e D-13 |
| Agrupar calibração por faixa de população | Por nível recente de casos | O erro de contagem depende mais do nível (escolha, não testada) |
| `numba` como dependência do StatsForecast | A 2.1.1 não usa | [VERIFIED: metadados] |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Pacotes legítimos sem `slopcheck` | Audit | Baixo; checkpoint |
| A2 | Lista de atributos, 2 tamanhos, 200 árvores, taxa 0,05 | Pattern 2 | Modelo pior; não invalida o método |
| A3 | Calibração: grupo, janela de 52 semanas, mínimo de 200 | Pattern 4 | Cobertura longe do nominal; o antes e depois mostra |
| A4 | Tempo sintético vale para o real com 200 árvores | Orçamento | Lote mais longo; o piloto mede |
| A5 | AutoARIMA ganha 3 a 4x com 6 processos e o clima não o deixa muito mais lento | Orçamento | Mais uma noite |
| A6 | `uv run` sem grupo não remove o grupo | Stack | Reinstalar; ambientes separados protegem o mini PC |
| A7 | Reserva por passeio aleatório é suficiente | Pattern 3 | Intervalo estranho em municípios pequenos; a calibração compensa em parte |

## Open Questions (RESOLVED)

Resolvidas por padrão, definido no planejamento. A usuária ainda não decidiu nenhuma e pode mudar cada uma no checkpoint do plano 03-01.

1. **Veredito de clima e atraso: um por modelo ou só do escolhido?** O escolhido pode mudar entre temporadas, o que misturaria modelos. Padrão: um por modelo. (RESOLVED: padrão em uso, ainda aberto para a usuária mudar no checkpoint do 03-01.)
2. **Para a previsão real de 2026-27, vale a mesma regra (disputa em 2023-24, 2024-25 e 2025-26)?** Usa temporadas de teste como passado, com a regra escrita antes. Padrão: sim. (RESOLVED: padrão em uso, ainda aberto para a usuária mudar no checkpoint do 03-01.)
3. **Pode deixar o computador rodando duas noites (cerca de 20 h no total)?** Padrão: sim, com reajuste a cada 8 semanas; se o piloto projetar mais de 24 h só de LightGBM, 13 semanas. (RESOLVED: padrão em uso, ainda aberto para a usuária mudar no checkpoint do 03-01.)

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| uv | ambiente | sim | 0.12.23 | — |
| LightGBM, StatsForecast, pandas, NumPy | modelos | sim em ambiente temporário; **ainda não** no `uv.lock` | ver Stack | — |
| Histórico de casos e clima dos 92 | treino | sim | coletas de 2026-12-28 | — |
| Notas das referências | comparação | sim, segundo a verificação da fase 2 (não abri) | — | rodar `avaliar passado` de novo |
| Cópias semanais | teste real | não neste computador; ficam no mini PC e no backup | — | `--copias` |
| Mini PC com `libgomp1` e bibliotecas | D-11 | sim, segundo o CONTEXT (não acessei) | — | refazer o ambiente a partir do `uv.lock` |

Nada bloqueia o começo.

## Security Domain

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2, V3, V4 (login, sessão, acesso) | não | Não há serviço nem usuários |
| V5 Validação de entrada | sim | Manter a conferência de sha256 e do calendário; validar `modelos.toml` e `--doenca` |
| V6 Criptografia | não | sha256 só para integridade |
| V14 Dependências | sim | Versões fixas no `uv.lock`, `--locked`, checkpoint antes de instalar |

| Ameaça | STRIDE | Mitigação |
|---|---|---|
| Arquivo de modelo carregado por `pickle` | Execução de código | Não salvar modelo; treinar na hora |
| Resultado publicado sem licença | Divulgação | Tudo em `dados/`; sem erros em `.planning/` |
| Falha do modelo derruba a coleta | Indisponibilidade | Unidade, ambiente e pasta separados, com limite de tempo |
| Chave da API do clima | Divulgação | Os modelos não usam rede nem chave |

## Sources

### Primary (HIGH confidence)
- Código do repositório e `protocolo.toml`.
- Código instalado do StatsForecast 2.1.1 (`models.py`, `arima.py`).
- https://lightgbm.readthedocs.io/en/v4.7.0/Parameters.html e `docs/Parameters.rst`, `src/boosting/gbdt.cpp` e `src/io/config.cpp` na tag v4.7.0.
- PyPI (JSON das quatro bibliotecas).
- Experimentos em ambiente temporário, só com dados sintéticos (tempo, determinismo, invariância, casos degenerados do ARIMA). Nenhum erro de modelo foi calculado e nenhuma tabela de resultado foi aberta.

### Secondary (MEDIUM confidence)
- `.planning/research/` (STACK, PITFALLS) e o teste de viabilidade do CONTEXT.

### Tertiary (LOW confidence)
- CQR (arXiv 1905.03222): só o que a pesquisa do projeto registrou; não reli nesta sessão.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH para versões e APIs; MEDIUM para a legitimidade sem `slopcheck`.
- Architecture: MEDIUM. Desenho coerente com o código, não implementado.
- Pitfalls: HIGH nos medidos (invariância, ARIMA parado, cruzamento, monotone); MEDIUM nos demais.

**Research date:** 2026-12-30
**Valid until:** 2027-01-30
