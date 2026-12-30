---
phase: 03-modelos-com-intervalo-de-incerteza
reviewed: 2026-12-30T12:00:00Z
depth: deep
files_reviewed: 21
files_reviewed_list:
  - previsao/atributos.py
  - previsao/modelo_lgbm.py
  - previsao/modelo_arima.py
  - previsao/calibrar.py
  - previsao/unidades.py
  - previsao/experimento.py
  - previsao/relatorio_modelos.py
  - previsao/prever_modelo.py
  - previsao/prever.py
  - previsao/protocolo.py
  - previsao/arquivo.py
  - previsao/populacao.py
  - modelos.toml
  - correcoes.toml
  - tests/test_modelos.py
  - tests/test_vazamento_modelos.py
  - tests/test_calibrar.py
  - tests/test_experimento.py
  - tests/test_prever_modelo.py
  - tests/test_protocolo.py
  - tests/sintetico.py
findings:
  critical: 0
  warning: 0
  info: 3
  total: 3
status: issues_found
---

# Fase 3: revisão antes do congelamento

Os números do cabeçalho contam só os achados abertos.

## Resumo

Segunda passada, sobre `git diff 253a793..HEAD` (9 commits, 10d55b3 a ca729ca) e o texto novo de `modelos.toml`, ainda sem commit. Os seis avisos foram corrigidos e não achei defeito novo de severidade aviso ou crítico. Restam três informações: duas que só se tratam na hora do lote e um lembrete sobre um comentário de `modelos.toml`.

Conferido nesta passada:

- **Calibrador.** Comparei com a versão de `253a793` em 1440 datas sintéticas, sorteadas fora de ordem, em três cenários, com semanas sem linha, janelas de 1, 3, 13 e 52 semanas, mínimos de 0 a 40 e `vistos` partilhado. Linhas e registros saíram iguais, 479 delas com ajuste. O `vistos` é separado por cenário e semente, e cada data só soma semanas até o próprio limite.
- **Entradas na retomada.** Cópia semanal nova e coleta nova de clima não barram: todas as datas do lote são anteriores a elas. População nova barra, com a instrução de como voltar. Depois de uma correção registrada, as unidades antigas vão para `anterior-<commit>/` antes da conferência de entradas, e o filtro por código as ignora.
- **Piloto e D-12.** Mede 2025-26 em memória e devolve só tempos. A calibração cronometrada usa quantis inventados. Nenhum erro de modelo é calculado.
- **Ordem das unidades.** A ordenação vale dentro de cada chamada de `executar`. A disputa inteira, a escolha e o teste continuam em chamadas separadas e nessa ordem.
- **`modelos.toml`.** Nenhum valor mudou em relação ao revisado antes. Os comentários novos batem com o código.

Não rodei a suíte, o lote, o piloto nem nada com dado real, e não abri `avaliacao` nem `retrospectiva`. O tempo de calibração foi medido com 92 municípios sintéticos neste notebook.

## Achados abertos

### IN-02: reescrever o commit registrado trava a retomada

**Arquivo:** `previsao/experimento.py`, `_conferir_trava`
**Cenário:** `primeiro-resultado.json` guarda o HEAD do lançamento, que pode ser um commit só de documento. Um `git commit --amend` ou rebase dele faz o `merge-base` recusar, e `correcoes.toml` não resolve.
**Correção:** com o lote armado, não reescrever histórico. Avisar no plano 06.

### IN-04: memória apertada com o computador em uso

**Arquivo:** `previsao/unidades.py`, `_contexto`; `previsao/experimento.py`, `disputar`
**Cenário:** medido com dado sintético na primeira passada: cerca de 400 MB de cache por processo e cerca de 2 GB em `calibradas` na disputa. Com 6 processos estimo 6 GB ou mais. A máquina tem 32 GB, com cerca de 8 GB livres naquele momento.
**Correção:** fechar programas antes de lançar.

### IN-07: se o piloto mandar o reajuste para 13, o comentário muda junto

**Arquivo:** `modelos.toml`, `[reajuste]`
**Cenário:** o comentário diz "A cada 8 semanas" e "O piloto de tempo podia mudar para 13". O piloto ainda não rodou. Se só o número for trocado, o arquivo congela dizendo 8 com `semanas = 13`, e depois do commit a trava recusa a correção.
**Correção:** na tarefa 2 do plano 06, ajustar número e comentário no mesmo commit.

## O que o piloto ainda deixa de fora

Por leitura, sem medir: o trabalho por caso de `pontuar` (notas, quantis e escrita compactada), a leitura das notas das referências e o `wis_log` da disputa. Estimo de 5 a 10 minutos no total, menos de 1% do lote. Em sentido contrário, ele mede a temporada mais longa, unidades com cache frio e a calibração sem reaproveitar o observado, então a projeção tende a sobrar um pouco.

## Resolvidos

| Achado | Commit | Como foi conferido |
|---|---|---|
| WR-01: disputa e relatório perto de 1h30 num processo só | 10d55b3 e 1abe08b | Medido: 1,87 s por unidade, antes 9,6 s. Disputa perto de 9 min e relatório perto de 7 min. O piloto soma as duas |
| WR-02: piloto media a temporada com menos dado | 1abe08b | Leitura |
| WR-03: chaves não lidas, regras ausentes e "RASCUNHO" | 4340375 e texto novo de `modelos.toml` | Leitura. O toml entra no commit de congelamento |
| WR-04: mistura de entradas na retomada e população sem registro | 82cab74 | Leitura do código e dos testes novos |
| WR-05: texto da reserva do AutoARIMA | 588d746 | Leitura |
| WR-06: semana sem modelo congelado sem registro | ae9e6d4 | Leitura |
| IN-01: condição da reserva no comentário | texto novo de `modelos.toml` | Leitura |
| IN-03: entradas do relatório só conferidas no fim | 4b375e2 | Leitura. Das notas das referências só se confere que o arquivo existe |
| IN-05: cache refeito a cada unidade | 4274029 | Leitura |
| IN-06: ensaio sem SE 53 nem semana ausente | ca729ca | Leitura do teste, não executado por mim |
