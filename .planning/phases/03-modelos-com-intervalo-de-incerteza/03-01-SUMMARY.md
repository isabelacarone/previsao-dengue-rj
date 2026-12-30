---
phase: 03-modelos-com-intervalo-de-incerteza
plan: 01
subsystem: modelos
tags: [lightgbm, quantis, atraso, vazamento, proveniencia, uv]

requires:
  - phase: 02-refer-ncias-e-avalia-o-no-tempo
    provides: Arquivo (o que se sabia na data), atraso.curva, protocolo.NIVEIS
  - phase: 01-base-nica
    provides: população publicada por data e clima dos 92
provides:
  - grupo `modelos` no uv, com versões fixas
  - modelos.toml (rascunho, fora do Git até o plano 06)
  - VIGIADOS_MODELOS, carregar_modelos e proveniencia_modelos
  - atributos por origem, com e sem tratamento do atraso e com e sem clima
  - treino e 9 quantis do LightGBM
  - dados sintéticos para os testes dos modelos
affects: [03-02, 03-03, 03-04, 03-05, 03-06]

tech-stack:
  added: [lightgbm 4.7.0, statsforecast 2.1.1, pandas 2.3.3, numpy 2.5.5]
  patterns:
    - "Modelo só lê por Arquivo.valor e Arquivo.clima"
    - "Alvo relativo ao nível recente (z = log1p(y) - b)"
    - "Modelo treinado na hora, nunca salvo nem carregado de arquivo"

key-files:
  created:
    - previsao/atributos.py
    - previsao/modelo_lgbm.py
    - tests/sintetico.py
    - tests/test_modelos.py
    - tests/test_vazamento_modelos.py
    - modelos.toml (sem commit)
  modified:
    - pyproject.toml
    - uv.lock
    - previsao/protocolo.py
    - previsao/populacao.py
    - tests/test_protocolo.py

key-decisions:
  - "Veredito de clima e de atraso por modelo (usuária, 2026-12-30)"
  - "2026-27 usa a mesma regra de disputa, com 2023-24, 2024-25 e 2025-26 (usuária, 2026-12-30)"
  - "Lote no notebook; se o ensaio de tempo projetar fim até 2027-01-03, começa sem nova pergunta (usuária, 2026-12-30)"
  - "LightGBM 4.7.0 aceito com o CVE-2026-92786, sem carregar modelo de arquivo nem calcular SHAP"

requirements-completed: []  # MODEL-01, 05 e 06 seguem abertos; ver "Requisitos"

duration: 15min
completed: 2026-12-30
---

# Fase 3 Plano 01: pacotes, regras, atributos e LightGBM

**Uma data vira 9 quantis do LightGBM, com e sem tratamento do atraso e com e sem clima, sem vazamento nos testes sintéticos. Nenhum erro de modelo foi calculado e nada rodou com dado real.**

## Aviso: modelos.toml continua sem commit

`modelos.toml` está na árvore de trabalho e fora do Git de propósito. O primeiro commit dele é o congelamento, no plano 06. Não usar `git add -A`, `git add .` nem `git commit -a`.

Até lá, `tests/test_protocolo.py` e os testes dos modelos leem um arquivo que só existe nesta pasta: num clone novo eles falham.

## Checkpoint (Task 1), respondido pela usuária em 2026-12-30

Resposta: "1. sim 2. sim", repassada pelo orquestrador.

1. Aprovou instalar lightgbm 4.7.0, statsforecast 2.1.1, pandas 2.3.3 e numpy 2.5.5 neste projeto, com as dependências que eles trazem. A aprovação vale só para essas quatro versões.
2. Se o ensaio de tempo do plano 06 projetar o fim do lote até domingo, 2027-01-03, o lote começa no notebook sem nova pergunta. Se não couber, parar e mostrar a conta.

Decisões anteriores, registradas em `modelos.toml`: (a) veredito por modelo; (b) 2026-27 usa a mesma regra de disputa com 2023-24, 2024-25 e 2025-26; (c) lote no notebook.

**CVE informado antes da resposta:** CVE-2026-92786 / GHSA-fhjh-xqqj-cjf5. LightGBM até 4.7.0, sem correção: um arquivo de modelo em texto malicioso corrompe memória no cálculo de SHAP. Risco considerado baixo porque o plano não salva nem carrega arquivo de modelo e não prevê SHAP. **Regra para os próximos planos:** nunca carregar modelo de arquivo ou texto e nunca usar `pred_contrib`. O repositório `lightgbm-org/LightGBM` é o mesmo projeto da Microsoft. O CVE e o redirecionamento vieram do orquestrador; não os conferi de novo.

## Commits

1. **Task 1:** checkpoint, sem commit
2. **Task 2:** `381a0e2` (chore), ambiente e proveniência dos modelos
3. **Task 3:** `5f14da7` (feat), atributos e LightGBM

## Verificação

- Task 2: 266 testes passaram; os quatro pacotes importam; `modelos.toml` sem commit; `protocolo.toml` sem mudança.
- Task 3: os dois arquivos de teste dos modelos sem nenhum teste pulado; suíte inteira com 308 testes; nenhum `.total(` em `atributos.py` nem em `modelo_lgbm.py`.
- Os quatro arquivos das referências continuam com o sha256 de antes da fase.
- `duckdb` 2.0.1 e `pytest` 9.2.0 não mudaram no `uv.lock`.
- O item 1 da Task 2 já estava feito (`commit-base.txt` e `referencias-antes.sha256`) e não foi sobrescrito.

## Requisitos

Nenhum foi marcado como concluído em REQUIREMENTS.md:

- **MODEL-01:** o código gera os 9 quantis, testado só com dado sintético. Os planos 05 a 09 também o citam.
- **MODEL-05 e MODEL-06:** só a base (atributos com e sem tratamento e com e sem clima). A comparação ainda não existe.

## Desvios do plano

1. **[Regra 1] `proveniencia_modelos` não chama `proveniencia`.** O plano pede o que `proveniencia` devolve e também que `previsao/prever.py` sujo seja aceito. Chamando a função, ele seria recusado, porque `VIGIADOS` cobre `previsao/` inteira. A montagem do registro virou uma função interna comum, e `VIGIADOS` e o comportamento de `proveniencia` não mudaram. Commit `381a0e2`.
2. **TDD com um commit por tarefa.** O RED foi rodado (erro de importação, os módulos não existiam), mas não virou commit separado, para seguir o pedido de um commit por tarefa.
3. **[Regra 1] `importorskip` só para o `lightgbm`.** Sobre os módulos do projeto, um módulo quebrado viraria teste pulado.
4. **Funções que o plano não nomeou:** `atributos.nomes`, `atributos.treino` e `atributos.alvo`. A montagem das linhas de treino ficou em `atributos.py`, sem NumPy.

## Escolhas onde o plano deixava margem

São minhas, entram no congelamento do plano 06 e podem mudar antes dele:

- `estado`: soma, nos municípios, da média das semanas 0 a 3, contra a das semanas 4 a 7, em `log1p`. Média por município para uma semana ausente não derrubar a soma.
- Clima: o atributo fica ausente se faltar qualquer uma das 4 semanas do bloco.
- `seno` e `cosseno`: dia do ano do sábado-alvo sobre 365,25.
- `ano_anterior_media`: `log1p` da média das semanas presentes, menos `b`.
- Município sem nenhuma semana presente: linha com `b = 0` e `nivel_recente = 0`.
- O alvo do treino é o visto no dia do ajuste, sem correção.

## Para os próximos planos

- `atributos.linhas(...)` devolve dicts com `geocodigo, h, sabado_ref, sabado_alvo, x, b, nivel_recente`. Não há `referencia`, `ponto` nem `quantis`: quem monta a unidade acrescenta (`ponto` é `quantis[4]`).
- A ordem de `x` é a de `atributos.nomes(regras, clima)`: 15 atributos sem clima e 21 com.
- A origem é uma data de previsão. No treino, é o sábado mais 3 dias.
- `treino(..., cache)`: o dict `{origem: linhas}` só vale para o mesmo cenário, semente, tratamento, clima e lista de municípios.
- `sintetico.montar(tmp_path, envenenado, t, com_copia, faltando)` devolve `(dados, raiz)`, com 3 municípios e regras reduzidas. O plano 02 precisa de `previsao.populacao.carregar(raiz, dados)`.
- A suíte inteira leva uns 3,5 min, acima do limite padrão de 120 s do Bash.
- O tempo de montar atributos com os 92 municípios não foi medido. `Arquivo.clima` cria um dicionário novo por origem, e `populacao.vigente` percorre a lista inteira a cada chamada. O ensaio de tempo do plano 06 precisa incluir essa parte.

## Problemas encontrados

- O `uv add` trouxe 26 pacotes. Só os quatro nomeados foram revisados pela usuária. Olhei de perto `python-dateutil` 4.0.0 (metadados do projeto dateutil, do PyPI) e `fugue` 0.9.8 (só para Python 3.15 ou mais novo); os demais não foram auditados um a um.
- O ruff aponta avisos antigos em arquivos que este plano não mudou. Não mexi.

## Known Stubs

Nenhum. `VIGIADOS_MODELOS` cita módulos que os próximos planos criam, como o plano manda.

## Configuração pela usuária

Nenhuma.

---
*Phase: 03-modelos-com-intervalo-de-incerteza*
*Completed: 2026-12-30*

## Self-Check: PASSED

Arquivos criados e commits 381a0e2 e 5f14da7 conferidos.
