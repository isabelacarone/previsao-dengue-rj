---
phase: 03-modelos-com-intervalo-de-incerteza
plan: 04
subsystem: modelos
tags: [notas, quantis, vereditos, tabelas, calibracao, ensaio]

requires:
  - phase: 03-modelos-com-intervalo-de-incerteza (plano 03)
    provides: unidades, calibrar_unidade, selecao.json e o lote
  - phase: 02-refer-ncias-e-avalia-o-no-tempo
    provides: notas.csv.gz das referências e metricas
provides:
  - notas dos modelos nos mesmos casos das referências
  - quantis brutos e calibrados de cada previsão pontuada
  - tabelas, vereditos de clima e de atraso e avisos (modelos.md, .csv, .json)
  - ensaio de ponta a ponta com dado sintético
affects: [03-05, 03-06, 03-09]

tech-stack:
  added: []
  patterns:
    - "Somas por (quem, h, capital, faixa); o WIS relativo soma antes de dividir"
    - "As três saídas de notas só trocam juntas, se nenhum caso faltar"

key-files:
  created:
    - previsao/relatorio_modelos.py
  modified:
    - previsao/unidades.py
    - previsao/experimento.py
    - tests/test_experimento.py

key-decisions:
  - "temporada_antes, unidades_de_teste, MODELOS e TROCA moram em unidades.py, porque o relatório não pode importar experimento"
  - "O relatório recusa unidade ausente ou de outro código, e passado.json de outro protocolo.toml"

requirements-completed: []  # ver "Requisitos"

duration: 40min
completed: 2026-12-30
---

# Fase 3 Plano 04: notas, tabelas e ensaio de ponta a ponta

**O último passo do lote está escrito: cada modelo é pontuado nos mesmos casos das referências, com os quantis gravados, e saem as sete seções de tabelas com os vereditos. O caminho inteiro (`avaliar passado`, `lote`, relatório, `conferir`) roda em dado sintético. Nada foi calculado com dado real.**

## Commits

1. **Task 1:** `115dd46` (feat), notas nos mesmos casos e quantis
2. **Task 2:** `439b672` (feat), tabelas, vereditos, avisos e ensaio

## Verificação

- Task 1: `test_experimento.py` sem teste pulado; suíte inteira com 409 testes.
- Task 2: suíte inteira com 418 testes, nenhum pulado, em cerca de 8 min.
- `avaliar.py`, `referencias.py` e `metricas.py` sem mudança desde o commit-base.
- Os quatro arquivos das referências conferem com `referencias-antes.sha256`.
- No ensaio, os cinco arquivos das referências sintéticas ficam com o mesmo sha256, e, com as mesmas sementes, as linhas de referência de `modelos.csv` batem com as de `passado.csv`.
- O único `.total(` dos modelos está em `relatorio_modelos.py`, para pontuar.
- `modelos.toml` continua sem commit e não precisou mudar. `protocolo.toml` e `uv.lock` sem mudança.
- Li um `modelos.md` sintético para revisar o texto.

## Requisitos

Nenhum foi marcado em REQUIREMENTS.md. MODEL-04, MODEL-05 e MODEL-06 têm o código e as tabelas, mas nenhuma comparação rodou com dado real.

## Desvios do plano

1. **[Regra 3] `previsao/unidades.py` mudou, fora da lista do plano.** O relatório precisa da lista de unidades do teste e não pode importar `experimento` (o lote roda como `__main__`). `temporada_antes`, `unidades_de_teste`, `MODELOS` e `TROCA` foram movidos, sem mudar o que fazem.
2. **[Regra 2] O relatório confere o que lê.** Unidade ausente ou de outro código e `selecao.json` de outro código param a rodada.
3. **Proveniência do ensaio.** O plano pede proveniência injetada. Usei a de verdade sobre o repositório sintético, como os testes do plano 03.
4. **TDD com um commit por tarefa.** O RED foi rodado nas duas (erro de importação na Task 1; 7 falhas e 2 erros na Task 2) e não virou commit.

## Escolhas onde o plano deixava margem

Estão em arquivo vigiado e podem mudar até o lote começar:

- As notas dos modelos usam os quantis calibrados. O antes e o depois aparecem só na seção 5.
- O veredito usa todos os municípios, com a capital. O texto mostra o WIS em log com e sem o fator, por temporada.
- A seção 5 usa as sementes das comparações. O recorte por nível recente (5.1) é só do cenário central, com as faixas "sem casos", "acima de 0 até 10" e "acima de 10".
- O negrito marca o cenário central.
- `modelos.csv` é uma linha por linha de tabela, com o menor e o maior valor entre sementes e o número médio de casos (`n`).

## Para o plano 05

- `temporada_antes`, `MODELOS` e `TROCA` agora vêm de `previsao.unidades`. `experimento` continua expondo `unidades_de_teste`.
- Nada mais mudou na interface que o plano 05 usa.

## Para o plano 06

- O relatório é o último passo do lote. Se `passado.json` for de outro `protocolo.toml`, ou se faltar um caso, o lote para ali com erro do Python (código 1). As unidades ficam prontas e relançar retoma. Vale conferir `passado.json` antes de lançar.
- **Tempo do relatório não medido.** Ele calibra 231 unidades num processo só (77 por temporada de teste), lendo as notas das referências inteiras. O piloto não inclui nem isso nem a disputa. Pode somar dezenas de minutos depois das unidades.
- `relatorio_modelos.py` e `unidades.py` estão na lista vigiada: mudança neles depois do primeiro resultado precisa de registro em `correcoes.toml`.
- A revisão de código do plano 06 é a última chance de mudar o texto de `modelos.md` sem registro.

## Pontos não conferidos

- Nada rodou com os 92 municípios nem com as notas reais das referências. O formato delas foi lido do código que as grava.
- A memória do relatório com o arquivo real (milhões de linhas) não foi medida.

## Known Stubs

Nenhum.

## Configuração pela usuária

Nenhuma.

---
*Phase: 03-modelos-com-intervalo-de-incerteza*
*Completed: 2026-12-30*

## Self-Check: PASSED

previsao/relatorio_modelos.py e os commits 115dd46 e 439b672 conferidos.
