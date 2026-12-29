---
phase: 02-refer-ncias-e-avalia-o-no-tempo
plan: 03
subsystem: testing
tags: [ver_em, atraso-simulado, versao-dos-dados, sha256, random]

requires:
  - phase: 02-refer-ncias-e-avalia-o-no-tempo (plano 01)
    provides: protocolo.toml com as curvas, kappa, cenários e a pasta do histórico
provides:
  - previsao.atraso com curva, fracoes e vistos
  - previsao.arquivo com sabado_ref, Arquivo, ver_em e o comando por data
  - previsao.clima.versao e carregar_pasta
affects: [02-04, 02-05, 02-06, 02-07, phase-3]

tech-stack:
  added: []
  patterns:
    - a avaliação lê casos e clima só por previsao.arquivo, e Arquivo.valor é a única regra de visibilidade
    - sorteio com chave em texto, sem depender da data da consulta

key-files:
  created:
    - previsao/atraso.py
    - previsao/arquivo.py
    - tests/test_atraso.py
    - tests/test_arquivo.py
  modified:
    - previsao/clima.py

key-decisions:
  - "A semana que estava em curso no download do histórico não tem total e não aparece"
  - "Com cópia real datada até a data, o cenário (inclusive o revisado) não muda nada: vale a cópia na janela e o total do histórico antes dela"
  - "A versão de uma coleta de clima é o maior baixado_em do manifesto, também em clima.carregar"

patterns-established:
  - "Outro cenário ou semente sai de Arquivo.com, que reaproveita as leituras"

requirements-completed: [AVAL-01, AVAL-02]

duration: 7min
completed: 2026-12-29
---

# Phase 2 Plan 03: O que se sabia numa data Summary

**`previsao.arquivo` responde o que se sabia de casos e clima em qualquer data: antes das cópias semanais, com o atraso simulado dos três cenários; depois delas, só com a versão que já existia.**

## Performance

- **Duration:** cerca de 7 min
- **Started:** 2026-12-29T18:26Z
- **Completed:** 2026-12-29T18:33Z
- **Tasks:** 2
- **Files modified:** 5, fora os de planejamento

## Accomplishments

- O atraso simulado é reprodutível, nunca diminui com a idade da semana e termina no total do histórico.
- `Arquivo.valor` concentra a regra de visibilidade. Semana ausente não tem chave.
- Da cópia semanal só entram os itens `dengue_*`, com o sha256 conferido. Pasta sem manifesto ou sem os 92 municípios é ignorada.

## Task Commits

1. **Task 1, RED:** `6a5ea45` (test)
2. **Task 1, GREEN:** `b6317b6` (feat)
3. **Task 2, RED:** `0a31353` (test)
4. **Task 2, GREEN:** `f2a9d8a` (feat)

Não houve commit de refatoração. Nos dois RED, a falha foi na importação do módulo que ainda não existia.

## Assinaturas

```python
# previsao/atraso.py
curva(protocolo, cenario)          # [p(0), ..., p(D) = 1.0]
fracoes(curva, kappa, rng)         # pesos por idade, comuns aos municípios
vistos(total, g, rng)              # acumulado por idade

# previsao/arquivo.py
sabado_ref(t)
Arquivo(dados=RAIZ / "dados", copias=None, cenario="central", semente=0, raiz=RAIZ)
Arquivo.com(cenario=None, semente=None)
Arquivo.valor(geo, domingo, t)     # int ou None
Arquivo.serie(geo, t)              # {domingo: int}
Arquivo.total(geo, domingo)        # verdade do passado, só para pontuar
Arquivo.clima(t)                   # {(geo, domingo): valores}
Arquivo.fontes(t)                  # {"fonte/pasta": sha256 do manifesto}
Arquivo.origem(domingo, t)         # texto
ver_em(t, **opcoes)                # {"casos": {geo: série}, "clima": {...}}
principal(argv=None)

# previsao/clima.py
versao(pasta)
carregar_pasta(pasta, ate=None)
carregar(raiz=RAIZ)                # mesma assinatura de antes
```

## Verificação

- `uv run --locked pytest -q tests/test_atraso.py`: passou.
- `uv run --locked pytest -q`: a suíte inteira passou.
- `uv run --locked python -m previsao.arquivo 2025-03-04 --municipio 3304557`: saiu com código 0.
- `grep -v '^#' previsao/arquivo.py | grep -c duckdb`: 0.
- `previsao/atraso.py` não tem nenhum import.
- `ruff check` nos cinco arquivos do plano: sem avisos.
- Nos dados locais, só com saída de verdadeiro ou falso: nos três cenários e nos 92 municípios, a semana conferida nunca diminuiu entre terças seguidas e terminou no total; os 92 têm série; a versão do clima local coincide com a data da pasta, então `clima.carregar` dá o mesmo resultado de antes.

Nenhum erro de previsão foi calculado.

## Decisions Made

As três de `key-decisions`. A primeira e a segunda não estavam no plano e podem ser revistas.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Correção] Semana em curso do histórico fora da leitura**
- **Found during:** Task 2
- **Issue:** o histórico pode trazer a semana que ainda não tinha terminado no download. Sem cópias semanais, uma data futura a mostraria como total.
- **Fix:** `total` e `valor` só aceitam semanas até `ultima_semana_completa` da data da pasta do histórico.
- **Verification:** `test_semana_em_curso_no_historico_nao_conta`
- **Committed in:** `f2a9d8a`

### Outras diferenças

- `Arquivo.com`, `Arquivo.origem` e `clima.versao` são os nomes dados ao que o plano descrevia sem nomear.
- O comando por data mostra as 8 semanas da grade até o sábado de referência, escrevendo "ausente" onde falta.
- O hook de lint sugeria `itertools.pairwise` em `atraso.py`. O laço ficou por índice, porque o plano só admitia `import random` ali.
- AVAL-03 está nos requisitos deste plano, mas não foi marcado. Há testes de que o que é posterior à data não muda o resultado da leitura; o teste de vazamento com o caso proposital que precisa falhar é do 02-04.

---

**Total deviations:** 1 auto-fixed (correção)
**Impact on plan:** sem mudança de escopo.

## Issues Encountered

Duas chamadas do terminal não passaram pela checagem do modo automático porque um hook reescreve o comando. Foram reenviadas com o texto que o hook produz, como a mensagem pedia, e rodaram.

Quatro avisos de lint em arquivos que o plano não tocou ficaram em `deferred-items.md`.

## Não verificado e limites

- Este PC não tem pasta de cópias semanais. O modo com cópia real só foi testado com dados sintéticos. O mini PC não foi acessado.
- `fontes(t)` lista o que vale em `t`. Se uma referência consultar datas anteriores, depois da primeira cópia, ela lê cópias mais antigas que não aparecem nessa lista. Quem gravar a proveniência (02-04 e 02-06) precisa juntar as fontes dessas datas.
- Para escolher a versão do clima, o manifesto de todas as coletas é aberto, inclusive os posteriores à data; só a data é usada.
- `baixado_em` é gravado em UTC. Uma coleta feita à noite conta como do dia seguinte.
- `serie` percorre o histórico inteiro a cada chamada. Com os sorteios já em cache é rápido, mas repetir isso em toda origem, cenário e semente deve levar horas (estimativa). O 02-04 deve acumular os erros em ordem ou usar `valor` só nas semanas de que precisa.
- Os sorteios ficam em memória por instância. Para varrer cenários e sementes, criar com `com` e descartar ao terminar.

## User Setup Required

Nenhum.

## Next Phase Readiness

O 02-04 pode escrever as referências e o teste de vazamento sobre `Arquivo.valor` e `Arquivo.serie`.

## Self-Check: PASSED

Conferidos `previsao/atraso.py`, `previsao/arquivo.py`, `previsao/clima.py`, `tests/test_atraso.py`, `tests/test_arquivo.py` e os commits `6a5ea45`, `b6317b6`, `0a31353` e `f2a9d8a`.

---
*Phase: 02-refer-ncias-e-avalia-o-no-tempo*
*Completed: 2026-12-29*
