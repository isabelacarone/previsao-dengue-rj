---
phase: 04-resultados-limitacoes-e-reproducao
plan: 03
subsystem: reproducao
tags: [reproducao, clone, dados-sinteticos, readme]

requires:
  - phase: 04-02
    provides: python -m resultados e as marcas que ele exige no README
provides:
  - refazer.py, com os modos rapido e completo
  - README público, sem número de resultado
affects: [04-04]

tech-stack:
  added: []
  patterns: ["reprodução num clone local, sem origin, com a própria pasta dados/"]

key-files:
  created:
    - refazer.py
    - tests/test_refazer.py
  modified:
    - tests/sintetico.py
    - README.md
    - resultados/tabelas.py
    - resultados/graficos.py
    - tests/test_resultados.py

key-decisions:
  - "O modo rápido é uma rodada no clone com dados inventados seguida do próprio modo completo sobre ela, então os dois usam o mesmo código"
  - "O clone é feito com --no-hardlinks e só os arquivos citados nos manifestos são copiados"
  - "Margem de 5 GB livres além das cópias antes de refazer; é escolha, e não medida"

requirements-completed: []

completed: 2026-12-31
---

# Fase 4 Plano 03: refazer tudo e README

**`refazer.py` refaz o caminho num clone e compara com o original, e o README explica o método sem número de resultado. O modo completo não foi rodado com dado real.**

## Commits

| Item | Commit |
|---|---|
| Correção do 04-02: nomes das referências, datas ISO e ordem das regras pelo Git | f6864e8 |
| 1. Modo completo | 6772ea1 |
| 3. README | 148d563 |
| 2. Modo rápido | aa973e3 |
| Tempo medido no README | 57d45c2 |

## Tempo medido

`refazer.py rapido --processos 2`: 434 s (7,2 min), com o lote rodando junto no mesmo computador. Código 0, e as 15 saídas comparadas iguais entre as duas passadas. A pasta temporária foi apagada, o HEAD não mudou e `dados/refeito/` não foi criada.

`pytest -q tests/test_refazer.py tests/test_modelos.py`: 41 passaram. `tests/test_resultados.py`, depois da correção: 37 passaram. Os arquivos vigiados são iguais aos de `1fac28e`.

## Desvios do plano

- O README (tarefa 3) foi commitado antes da tarefa 2: o modo rápido roda `resultados` sobre o README do HEAD, que ainda não tinha as marcas. O tempo medido entrou num commit à parte.
- Os nomes legíveis das referências passaram para `tabelas.ROTULOS_REFERENCIA`, e `graficos.SERIES` lê de lá, porque `graficos` já importa `tabelas`.
- `tests/test_refazer.py` também testa o modo rápido, com etapas falsas.
- Dentro do projeto, o destino do modo completo e o de `--guardar` só podem ficar em `dados/`.
- Teste e código de cada tarefa foram no mesmo commit, sem passo vermelho registrado.
- No README saíram a tabela da sonda e a seção da cópia semanal, e o clima passou a ser descrito como reanálise do Copernicus, sem o nome do produto, que o PROJECT.md marca como não conferido. O texto seguiu a skill `humanizador-ptbr`.

## O que só a rodada completa pode provar

- Que o caminho termina com os dados reais e chega às mesmas saídas, byte a byte onde a comparação é por bytes.
- Que leva cerca de um dia. O "quase um dia" do README vem do plano, e não foi medido aqui.
- Que a margem de disco basta.
- Que os manifestos reais passam na conferência e que as coletas escolhidas são suficientes. As dos testes são inventadas.

## O que não foi conferido

- Os comandos de download do README não foram rodados, e nada foi testado no Linux.
- O README não foi visto como página renderizada.
- O README diz que a avaliação com números fica na cópia local. Ela só existe depois de o lote terminar e de `python -m resultados` rodar.
- A suíte inteira não rodou.

STATE.md e ROADMAP.md não foram atualizados, a pedido.
