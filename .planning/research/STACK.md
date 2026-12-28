# Stack Research

**Domain:** previsão probabilística semanal de dengue, 92 municípios, 1 a 4 semanas à frente, CPU
**Researched:** 2026-12-28
**Confidence:** ALTA em versões e APIs citadas; MÉDIA nas escolhas de modelagem, que dependem do backtest

Legenda: **[V]** verificado em fonte listada no fim; **[S]** suposição ou julgamento, a confirmar no projeto. Nada foi instalado nem executado com estas bibliotecas: a resolução conjunta das versões só fica provada no primeiro `uv lock`.

**Veredito sobre o que já estava escolhido:** Python, confirmado. DuckDB, confirmado por conveniência, não por volume. LightGBM, confirmado, com objetivo `quantile`. "Modelos de séries temporais", reduzido a um comparador: AutoARIMA do StatsForecast.

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| Python | 3.14 | Linguagem | Já é o Python que funciona na máquina (3.14.7). Há wheels para 3.14, em Windows x64 e Linux x64, dos pacotes binários conferidos: DuckDB, StatsForecast, LightGBM; em Windows, também pandas 2.3.3, NumPy e SciPy [V: PyPI] |
| DuckDB | 2.0.1 (LTS) | Montar a base: ler CSV/JSON, juntar, deduplicar cópias, gravar Parquet | São da ordem de dezenas de milhares de linhas, então pandas daria conta [S]. O ganho é SQL legível e "qual versão era conhecida na data X" em uma consulta. A linha 2.0 é LTS [V] |
| LightGBM | 4.7.0 | Modelo principal, global (um modelo para os 92 municípios) | Tem objetivos `quantile`, `poisson` e `tweedie` [V], trata NaN nativamente [V] e roda em CPU. O modelo global empresta sinal aos municípios pequenos [S] |
| StatsForecast | 2.1.1 | Comparador de séries temporais: `AutoARIMA` por município | ARIMA com intervalos probabilísticos e regressoras exógenas [V]. Houve um SARIMAX entre os modelos do desafio Infodengue-Mosqlimate 2025, então é uma referência reconhecível na área [V] |
| pandas | 2.3.3 | Tabela em memória entre DuckDB, modelos e métricas | **Não usar 3.x**: StatsForecast 2.1.1 exige `pandas<3.0.0` [V] |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| NumPy | 2.5.5 | WIS, cobertura e calibração conformal, em poucas linhas próprias | Sempre |
| scoringrules | 0.12.0 | Conferir o WIS próprio em teste | Só no grupo `dev` |
| matplotlib | 3.11.2 | Figuras estáticas para o README | Fase de resultados |
| pytest | 9.2.0 | Testes | Desde a primeira fase |

SciPy, statsmodels, fugue e pyarrow entram como dependências indiretas. Não declarar o que o código não importa.

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| uv 0.14.0 | Ambiente, trava e execução | `uv.lock` é multiplataforma e deve ir para o Git [V]. Serve para Windows e mini PC |
| ruff 0.17.8 | Lint e formatação | Configuração padrão; opcional |

## Como cada peça resolve o problema

### Quantis para séries pequenas e cheias de zeros
- Treinar LightGBM com `objective="quantile"`, um modelo por quantil: `alpha` é um único valor [V].
- Usar os 9 percentis do desafio 2025: 2,5; 5; 10; 25; 50; 75; 90; 95; 97,5 [V]. Dão a mediana e intervalos de 50%, 80%, 90% e 95%.
- Alvo em `log1p(casos)` e volta com `expm1`. Quantis se preservam em transformação monótona; a média, não. Avaliar na escala de casos.
- Horizonte (1 a 4) como variável: 9 modelos por retreino, em vez de 36 [S].
- Depois de prever: cortar em zero e ordenar os quantis de cada linha, porque modelos separados podem se cruzar.
- Zeros não pedem modelo especial de início: onde a maioria das semanas é zero, os quantis baixos e a mediana podem ser zero. `poisson` e `tweedie` preveem a média; sozinhos, não dão intervalo.

### WIS e cobertura
- Implementar à mão. Com quantis simétricos e mediana, **WIS = 2 x média da perda pinball**. A identidade foi conferida aqui em 10.000 casos aleatórios com 7 quantis (diferença máxima de 1,4e-14).
- O WIS é um escore próprio que aproxima o CRPS e se decompõe em nitidez, sub e superprevisão [V: Bracher et al.]. Publicar a decomposição.
- Cobertura é a fração de observações dentro do intervalo. Relatar por nível, horizonte e faixa de população. Com muitos zeros, intervalos que incluem o zero tendem a cobrir acima do nominal; mostrar a largura junto.
- Relatar também WIS relativo à referência simples. Somado em casos, o WIS é dominado pelas cidades grandes.
- Atenção: a página de documentação do scoringrules mostra peso `2/alpha`, mas o código da versão 0.12.0 usa `alpha/2`, que é o correto [V]. Conferir pelo código, não pela página.

### Calibração conformal
- CQR (Romano et al.) à mão: medir quanto a observação escapou do intervalo em semanas passadas e alargar ou estreitar pelo quantil desses erros.
- Na origem `t`, usar só erros de alvos já observados em `t`. Para 4 semanas à frente, a última origem utilizável é `t-4`. É o ponto com maior risco de vazamento.
- Agrupar por horizonte e faixa de população; por município sobram poucos pontos [S].
- A garantia do CQR supõe dados permutáveis, e epidemia não é. Não prometer cobertura garantida: publicar a observada, **antes e depois** de calibrar.
- Se a cobertura cair na mudança de temporada, testar conformal adaptativo (Gibbs e Candès), feito para mudança de distribuição [V].

### Comparador de séries temporais
- `AutoARIMA` em `log1p(casos)`, por município, com `level=[50, 80, 90, 95]`; a mediana é a previsão pontual na escala log [S].
- Começar sem sazonalidade de 52 semanas, que tende a ser lenta e instável em série curta [S]. Medir o tempo em 3 municípios antes de rodar os 92.
- `cross_validation` aceita `refit` inteiro, para reestimar a cada n janelas [V]. Ele recebe uma única tabela, então não representa versões diferentes por data: com atraso simulado, usar laço próprio por origem.

### Atraso de notificação
- Sem biblioteca. Guardar tabela longa `(municipio, semana, data_da_copia, casos)` e estimar a fração já notificada por idade da semana, agregando municípios. Corrigir por divisão ou passar a idade como variável.
- Essa fração ainda não pode ser estimada: as cópias começam em 2026-12-28. Até haver cópias, ela é **premissa declarada**, em arquivo de configuração, com teste de sensibilidade.

### Um comando
```bash
uv run --locked python pipeline.py
```
- `uv run` trava e sincroniza sozinho; `--locked` falha se o `uv.lock` estiver desatualizado, em vez de alterá-lo [V].
- Um `pipeline.py` com `argparse` e etapas em ordem (base, referências, modelos, avaliação, tabelas). Não baixa dados: parte de uma pasta bruta com hash já registrado.

### Testes que importam
1. **Vazamento:** alterar todos os valores posteriores à origem `t` e exigir previsão idêntica em `t`.
2. WIS próprio igual ao do scoringrules.
3. Quantis ordenados e não negativos.
4. Base com uma linha por município e semana, incluindo anos de 53 semanas.
5. Calibração não usa alvo posterior à origem.

Usar dados sintéticos pequenos: `dados/` está fora do Git.

## Installation

```bash
export UV_PROJECT_ENVIRONMENT=.venv   # PowerShell: $env:UV_PROJECT_ENVIRONMENT = '.venv'
uv init --bare --python 3.14
uv add "duckdb==2.0.1" "lightgbm==4.7.0" "statsforecast==2.1.1" "pandas==2.3.3" "numpy==2.5.5" "matplotlib==3.11.2"
uv add --dev "pytest==9.2.0" "scoringrules==0.12.0" ruff
```

**Obrigatório nesta máquina:** sem a primeira linha, o uv altera o ambiente de outro projeto. O `uv sync` remove pacotes que não estão na trava [V], então o dano seria real. O pipeline deve abortar se `sys.prefix` não for a `.venv` do projeto; essa checagem protege a execução, mas não impede um `uv sync` errado.

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| DuckDB + pandas | Só pandas | Se a base couber em um script curto e as cópias semanais não exigirem consulta por data |
| StatsForecast | statsmodels 0.15.0 | Se as dependências do StatsForecast atrapalharem. Aceita pandas 3, mas a escolha da ordem do ARIMA fica por sua conta [S] |
| LightGBM `quantile` | LightGBM `tweedie`/`poisson` + distribuição | Se os quantis ficarem instáveis nos municípios pequenos |
| CQR à mão | MAPIE 1.6.0 (CQR, EnbPI, conformal adaptativo) | Se a calibração crescer além de uma função. Traz scikit-learn |
| Laço próprio de backtest | mlforecast 1.1.0 | Se não houvesse versões dos dados por data |

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| pandas 3.x agora | Conflita com StatsForecast 2.1.1 | pandas 2.3.3 |
| Polars junto com pandas | Segunda API de tabela sem ganho neste volume | DuckDB + pandas |
| Validação cruzada aleatória | Mistura futuro e passado | Origem móvel por data |
| MAPE | Indefinido em semana com zero caso | WIS, erro absoluto e cobertura |
| Make | Não vem com o Windows | `pipeline.py` |
| Airflow, DVC, MLflow, Docker | Operação extra para um pipeline linear de uma pessoa | Script, manifesto com hash e `uv.lock` |
| Rede neural ou modelo fundacional | Fora do escopo do v1 | Desafiante futuro |
| Arquivo `.duckdb` como fonte da verdade | Binário com estado, difícil de comparar | Parquet recriado a cada execução |

## Stack Patterns by Variant

**Se o AutoARIMA for lento demais:** usar `refit=n` na avaliação sem atraso ou `AutoETS`, e declarar a mudança. Não reduzir os municípios.

**Se o LightGBM perder para a referência simples:** publicar assim mesmo e não acrescentar bibliotecas; revisar variáveis e calibração primeiro.

**Se o clima dos 92 não estiver completo:** rodar sem clima. O ganho do clima vira um teste de ablação, não um pré-requisito. Usar só clima conhecido na origem.

## Version Compatibility

| Package A | Compatible With | Notes |
|-----------|-----------------|-------|
| statsforecast 2.1.1 | pandas <3.0.0 | O teto já saiu do `pyproject.toml` no branch principal; rever quando houver nova versão [V] |
| pandas 2.3.3 | Python 3.14, NumPy >=1.26 | Wheel cp314 para Windows existe [V] |
| scoringrules 0.12.0 | Python >=3.12, NumPy >=2.0 | [V] |
| duckdb 2.0.1 | Python >=3.11 | Wheel `cp312-abi3` cobre 3.12 em diante. A 2.0.2 está prevista para 2027-01-13 [V] |
| Wheels Linux x64 | glibc >=2.28 (DuckDB, LightGBM, StatsForecast) | Conferir o sistema do mini PC [S] |

**Reprodutibilidade:** usar `seed`, `deterministic=true` e `force_row_wise=true`. A documentação avisa que sistemas diferentes podem dar resultados diferentes [V]. Portanto, prometer números idênticos na mesma máquina e, entre Windows e Linux, só dentro de uma tolerância.

## Sources

- PyPI (`https://pypi.org/pypi/<pacote>/json`), consultado em 2026-12-28: versões, dependências e wheels. ALTA
- https://duckdb.org/release_calendar.html: LTS e próxima versão. ALTA
- https://lightgbm.readthedocs.io/en/stable/Parameters.html e https://lightgbm.readthedocs.io/en/stable/Advanced-Topics.html: objetivos, `alpha`, determinismo, NaN. ALTA
- https://nixtlaverse.nixtla.io/statsforecast/index.html e https://nixtlaverse.nixtla.io/statsforecast/src/core/core.html: modelos, intervalos, `refit`. ALTA
- https://github.com/Nixtla/statsforecast (`pyproject.toml`, v2.1.1 e main): limite do pandas. ALTA
- https://docs.astral.sh/uv/concepts/projects/sync/, `/layout/` e `/dependencies/`: `--locked`, `uv.lock`, grupo `dev`. ALTA
- https://github.com/frazane/scoringrules (`_interval.py`, 0.12.0) e https://frazane.github.io/scoringrules/api/interval/: pesos do WIS. ALTA
- https://arxiv.org/abs/2005.12881 (WIS), https://arxiv.org/abs/1905.03222 (CQR), https://arxiv.org/abs/2106.00170 (conformal adaptativo): só os resumos foram lidos. ALTA para o que se cita
- https://mapie.readthedocs.io/en/stable/: métodos disponíveis. ALTA
- https://media.tghn.org/medialibrary/2025/10/2_Sprint_2025_Ensemble_webinar.pdf: percentis, WIS e modelos do desafio 2025. MÉDIA (slides)

**Não verificado:** instalação conjunta; tempo de execução; versão do uv e glibc nas duas máquinas; notas de migração do DuckDB 2.0; desempenho relativo de LightGBM e ARIMA em dengue municipal (o artigo do desafio 2024, no medRxiv, respondeu 403).

---
*Stack research for: previsão probabilística semanal de dengue*
*Researched: 2026-12-28*
