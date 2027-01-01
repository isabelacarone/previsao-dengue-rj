---
phase: 04-resultados-limitacoes-e-reproducao
reviewed: 2027-01-01T15:54:55Z
depth: deep
files_reviewed: 7
files_reviewed_list:
  - resultados/__init__.py
  - resultados/tabelas.py
  - resultados/graficos.py
  - resultados/__main__.py
  - refazer.py
  - tests/test_resultados.py
  - tests/test_refazer.py
findings:
  critical: 0
  warning: 1
  info: 5
  total: 6
status: issues_found
---

# Fase 4: revisão antes de ver o resultado

## Resumo

Conferi as contas contra D-01 a D-06 e os planos 04-01 a 04-03, e contra o código que grava as entradas (`relatorio_modelos.py`, `avaliar.py`, `prever_modelo.py`). Não achei erro de conta que troque veredito, média, capital, semente, cenário, temporada ou horizonte, nem município perdido ou contado duas vezes. Nenhum dos arquivos revisados é vigiado, então as correções não pedem rodar o lote de novo.

Confirmado por execução, só com dado inventado:

- `tests/test_resultados.py` e `tests/test_refazer.py`: passam.
- `_ler_notas` leu algumas centenas de milhares de linhas em poucos segundos. Por proporção, as duas tabelas de notas reais levam poucos minutos, e as somas ocupam pouca memória. O tempo total de `python -m resultados` não foi medido.
- Um NaN nas somas passa pela conferência (IN-01).

Conferido só por leitura: D-01 e D-02 (empate não conta, melhor referência por temporada e horizonte, cobertura com os limites dentro), os limites das faixas, o filtro da configuração escolhida, a ordem das colunas no teste real, os filtros do exemplo na capital, os dois gráficos e o `refazer.py`.

## Warnings

### WR-01: a versão com números não conta que houve correção depois do primeiro resultado

**Arquivo:** `resultados/__main__.py:55-74` (`_trecho`)
**Cenário:** `correcoes.toml` tem uma correção feita depois do primeiro resultado, e os números vêm do lote rodado de novo. `README-com-resultados.md` é o texto que alguém lê para decidir se confia, e ele não fala nisso. O registro só aparece na seção 7 de `modelos.md`, por um link genérico. Como a regra é "o primeiro resultado vale", quem lê acha que está vendo o primeiro.
**Correção:** incluir no trecho uma frase por correção registrada (data, commit e defeito), lida de `modelos.json` (`correcoes`) e de `correcoes.toml`, logo depois do aviso de não publicar. Exemplo:

```python
correcoes = relatorio_modelos._correcoes(raiz)
if correcoes:
    aviso = "Houve correção de defeito depois do primeiro resultado, e os modelos rodaram de novo:\n\n" + "\n".join(
        f"- {c['data']}, `{c['commit'][:12]}`: {c['defeito']}." for c in correcoes)
```

## Info

### IN-01: NaN nas notas passaria pela conferência e viraria "não ganhou"

**Arquivo:** `resultados/tabelas.py:191-192`
**Issue:** `abs(nan - x) > TOLERANCIA` é falso, então a conferência aceita, e `nan < referência` também é falso, então a faixa sai "não ganhou". Não achei caminho que produza NaN nas notas hoje (o AutoARIMA confere `isfinite`; o LightGBM não confere).
**Correção:** `if not (diferenca <= TOLERANCIA): raise ...`, que recusa NaN.

### IN-02: o teste real depende de rodar `avaliar tempo-real` antes, e o texto não diz

**Arquivo:** `resultados/tabelas.py:473-477`
**Issue:** as semanas avaliadas vêm de `tempo-real.csv`. Se ele estiver velho ou não existir, o texto diz "Situação em {hoje}" com menos semanas, ou que nenhuma foi avaliada, mesmo com cópias que já dariam nota. Vale a partir de 2027-03-23.
**Correção:** dizer no docstring de `resultados` e no texto que as notas são as da última rodada de `previsao.avaliar tempo-real`, com a data do arquivo.

### IN-03: nas faixas de semanas zeradas não há o recorte sem a capital

**Arquivo:** `resultados/tabelas.py:293-294`
**Issue:** o 04-CONTEXT pede WIS em casos "com e sem a capital". Só a faixa de população maior sai sem ela. A faixa de semanas zeradas que contém a capital tem o WIS em casos dominado por ela. O plano 04-01 só pediu o recorte na de população.
**Correção:** repetir o `append` "sem a capital" para a faixa de zeradas que contém a capital, ou avisar no texto.

### IN-04: a coluna `n` conta notas, e não semanas

**Arquivo:** `resultados/tabelas.py:256`
**Issue:** em `municipios.csv`, `n` soma as sementes (cada semana conta uma vez por semente). Quem abrir o CSV pode ler como número de semanas avaliadas.
**Correção:** renomear para `notas`, ou dividir pelo número de sementes.

### IN-05: `refazer.py` tem dois comportamentos que podem confundir

**Arquivo:** `refazer.py:178-181` e `refazer.py:266`
**Issue:** (a) o modo rápido passa por `completo`, que exige `FOLGA` de vários GB livres na pasta temporária, e a segunda passada para por disco depois de a primeira já ter rodado. (b) Se não houver nenhum original, todas as saídas saem "sem original" e o código é 0, descrito como "feito e sem diferença", sem nada ter sido comparado. Só leitura.
**Correção:** (a) no modo rápido, passar a folga como parâmetro pequeno. (b) Devolver 1 se nenhuma saída foi comparada, ou dizer isso numa linha final.

## O que não foi conferido

- Nenhum arquivo real de `dados/derivados/` ou `dados/previsoes/` foi aberto, então o formato e o tempo com as tabelas reais vêm do código que as grava.
- Não executei `python -m resultados` nem `refazer.py` com etapas de verdade, em nenhum modo.
- Não olhei os SVG renderizados.

---

_Reviewer: Claude (gsd-code-reviewer)_
_Depth: deep_

## Destino dos achados (2027-01-01, antes de abrir o resultado)

- **WR-01**, **IN-01** e **IN-03:** corrigidos, com teste.
- **IN-02**, **IN-04** e **IN-05:** ficam anotados. Não mudam número nem veredito.
