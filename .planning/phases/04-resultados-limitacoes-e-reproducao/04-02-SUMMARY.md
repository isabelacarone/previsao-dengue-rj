---
phase: 04-resultados-limitacoes-e-reproducao
plan: 02
subsystem: resultados
tags: [graficos, svg, linha-de-comando, readme-com-numeros]

requires:
  - phase: 04-01
    provides: resposta por horizonte, municípios, faixas e teste real
provides:
  - resultados/graficos.py, com os dois SVG
  - python -m resultados, que grava todas as saídas finais
affects: [04-03, 04-04]

tech-stack:
  added: []
  patterns: ["SVG escrito com a biblioteca padrão"]

key-files:
  created:
    - resultados/graficos.py
    - resultados/__main__.py
  modified:
    - resultados/tabelas.py
    - tests/test_resultados.py

key-decisions:
  - "O exemplo da capital é fixo no código: 2023-24, h = 4, cenário central, semente 0, sem opção na linha de comando"
  - "A pasta de dados tem de se chamar dados, porque é o nome que o .gitignore cobre"

requirements-completed: []

completed: 2026-12-31
---

# Fase 4 Plano 02: gráficos e comando das saídas finais

**`python -m resultados` grava as tabelas, os dois gráficos, o registro de origem e a cópia local do README com números. Só foi rodado com números inventados.**

## Commits

| Tarefa | Commit |
|---|---|
| 1. Os dois gráficos | c09d461 |
| 2. O comando | f8a45b9 |

`pytest -q tests/test_resultados.py`: 36 passaram. Os arquivos vigiados são iguais aos de `1fac28e`.

## Comando

```
uv run --locked --group modelos python -m resultados [--dados DIR] [--copias DIR] [--previsoes-modelo DIR] [--previsoes-referencias DIR]
```

Saídas, todas em `dados/derivados/resultados/`: `principal.csv`, `faixas.csv`, `municipios.csv`, `municipios.md`, `tempo-real-modelo.csv`, `erro-por-horizonte.svg`, `exemplo-capital.svg`, `README-com-resultados.md` e `resultados.json`. No terminal saem só os caminhos.

Códigos de saída: 0 gravado; 1 falta alguma coisa (lote incompleto, marcas do README, entradas); 5 há código, regra ou README sem commit, ou a pasta de dados não se chama `dados`.

Antes, `python -m previsao.avaliar tempo-real` precisa ter rodado, como no plano 01.

## O que o README precisa ter (plano 03)

- Uma vez cada, nesta ordem: `<!-- resultados:inicio -->` e `<!-- resultados:fim -->`.
- Um título `##` antes da primeira marca: o trecho gerado usa `###` e termina na seção `## Teste real`. O que vier depois da segunda marca deve começar com `##`.
- O único link relativo ajustado na cópia é `](LICENSE)`. Outro link relativo do README fica quebrado na cópia local.
- `resultados/` e `README.md` precisam estar commitados para o comando rodar.

## Desvios do plano

- O subtítulo do exemplo diz "fixado antes de o resultado ser visto", e não "antes de o resultado existir": o lote já estava rodando quando a escolha foi feita, então a segunda frase não poderia ser garantida.
- Os vereditos de clima e de atraso vêm antes da seção "Teste real", e não depois, para não ficarem dentro dela.
- `resultados/tabelas.py` ganhou `configs_escolhidas`, tirada de `por_municipio`, para o gráfico usar a mesma conta.
- Acrescentada a opção `--previsoes-referencias`, para o plano 04 poder apontar uma pasta nova.
- Teste e código de cada tarefa foram no mesmo commit, sem passo vermelho registrado.

## Conferência

- Os dois SVG foram abertos no Edge sem janela, com números inventados, e olhados como imagem.
- Um `README-com-resultados.md` de exemplo, com números inventados, foi lido inteiro.
- As frases novas seguiram a skill `humanizador-ptbr`. As do plano 01 não mudaram.

## O que não foi conferido

- Nada rodou com dado real, e `experimento.conferir` foi trocado nos testes.
- Tempo e memória com as tabelas inteiras não foram medidos. As tabelas de notas e de quantis são lidas linha a linha.
- A cópia com números não foi vista como página renderizada.
- Os gráficos só foram vistos no Edge.
- Nas tabelas, as referências aparecem pelo nome do código (`ultima_semana`), e as datas dos commits saem no formato do Git, em inglês. Os dois vêm do plano 01.
- A suíte inteira não rodou, só `tests/test_resultados.py`.
