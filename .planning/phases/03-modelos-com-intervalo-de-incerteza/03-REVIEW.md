---
phase: 03-modelos-com-intervalo-de-incerteza
reviewed: 2027-01-01T15:54:55Z
depth: deep
files_reviewed: 7
files_reviewed_list:
  - previsao/modelo_arima.py
  - previsao/unidades.py
  - previsao/calibrar.py
  - previsao/relatorio_modelos.py
  - correcoes.toml
  - tests/sintetico.py
  - tests/test_modelos.py
findings:
  critical: 0
  warning: 2
  info: 2
  total: 4
status: issues_found
---

# Fase 3: revisão do que mudou depois do congelamento

## Resumo

Escopo: `git diff 1785d04 HEAD` em `previsao/`, `tests/` e `correcoes.toml`, com atenção a `f5f3b15`, e uma busca em `modelo_arima.py`, `unidades.py`, `calibrar.py` e `relatorio_modelos.py` por erro engolido e NaN que mude resultado. Os testes novos de `tests/test_resultados.py` e `tests/test_refazer.py` estão na revisão da fase 4.

A correção de `f5f3b15` faz o que promete para a semana vazia no fim. Ela não alcança uma semana ausente no meio da série (WR-01). Não achei defeito crítico.

**Atenção antes de corrigir:** `previsao/` é vigiada. Mudar código ali pede registro em `correcoes.toml` e rodar o lote de novo. Os dois avisos podem ficar registrados como limitação.

Confirmado por execução, com série inventada (statsforecast da versão travada):

- `forward` aceita NaN no meio e no fim, e prevê o mesmo que a série cortada com o horizonte deslocado.
- `fit` com NaN no meio falha com `ValueError` quando há X, e sai sem dinâmica quando não há.
- `tests/test_modelos.py`, só os casos `ultima_semana_vazia` e `semana_ausente_no_fim`: passam.

Conferido no dado de entrada (histórico bruto, sem abrir resultado): a coleta fixada em `protocolo.toml` não tem semana ausente no meio de nenhum município. Por isso o WR-01 não muda a rodada atual do passado.

## Warnings

### WR-01: semana ausente no meio da série ainda estraga o ajuste do AutoARIMA

**Arquivo:** `previsao/modelo_arima.py:106-114`
**Cenário:** o corte novo tira só os NaN do fim. Com um único NaN no meio, `fit` com Fourier ou clima levanta `ValueError` (o município vai para a reserva como "erro no ajuste"), e sem X o ajuste sai com p = d = q = 0 (reserva como "forma sem dinâmica", motivo que esconde a causa). Como a série vai até o início do histórico, uma semana faltante de anos atrás basta. Isso pode acontecer com um download novo do histórico, que o README ensina a fazer. A forma é escolhida uma vez por temporada, então o município fica na reserva o ano inteiro.
**Correção:** só para escolher a forma, ajustar no trecho final sem buraco, ou preencher o buraco por interpolação. `prever` continua com a série original, que `forward` aceita. Acrescentar um teste com NaN no meio, com e sem X. Enquanto não houver mudança, anotar a limitação.

```python
buracos = np.flatnonzero(np.isnan(y))  # depois de cortar o fim
if buracos.size:
    inicio = buracos[-1] + 1
    y, x = y[inicio:], None if x is None else x[inicio:]
```

Se o trecho final ficar curto, a interpolação é a melhor opção.

### WR-02: reserva em massa continua sem aviso, e a das unidades de aquecimento e de disputa não aparece

**Arquivo:** `previsao/relatorio_modelos.py:157-158`
**Cenário:** o defeito corrigido por `f5f3b15` mandou todos os municípios de um cenário para a reserva, e o lote terminou com sucesso. Nada mudou nisso. Além disso, o relatório só junta `reservas` da unidade da temporada testada (`unidade == u`). As da temporada anterior, cujos erros calibram os intervalos, e as das unidades da disputa, que decidem a escolha, ficam só nos `.json`. Uma falha de ajuste ali muda intervalo e escolha sem aparecer em `modelos.md`.
**Correção:** contar também as reservas de `anterior` e das unidades da disputa, e avisar (ou recusar) quando a fração de municípios na reserva passar de um limite numa unidade. Sem rodar o lote de novo, dá para fazer uma conferência à parte que só leia o campo `reservas` dos `.json` das unidades.

## Info

### IN-01: o texto registrado em `correcoes.toml` está incompleto

**Arquivo:** `correcoes.toml:25`
**Issue:** o registro diz que o erro acontecia com Fourier ou clima. Sem nenhum dos dois o ajuste também saía errado, sem levantar erro (forma sem dinâmica, que leva à reserva), como o próprio comentário do código diz ("muda a forma em silêncio"). Com série inventada confirmei que a forma sai com p = d = q = 0.
**Correção:** completar a frase: sem X, a forma mudava em silêncio. O arquivo não entra no `sha256_vigiados`, mas a frase é copiada para `modelos.md`.

### IN-02: a reserva não alarga o intervalo quando o último valor é antigo

**Arquivo:** `previsao/modelo_arima.py:131-136` (anterior a `f5f3b15`)
**Issue:** no cenário lento o centro é a última semana presente, uma antes do sábado de referência, e a variância conta só `h` passos. O intervalo bruto da reserva fica um pouco estreito. A calibração pode compensar em parte. Só leitura.
**Correção:** somar a lacuna a `np.arange`, numa próxima versão das regras.

## Sem achado

`unidades.py` e `calibrar.py`: não achei erro engolido nem NaN que mude resultado por caminho que o código produza. `correcoes.toml` aponta o commit e o arquivo certos. O teste novo falharia sem a correção nos casos com X (leitura, apoiada no `fit` acima).

Não rodei a suíte, o lote nem o relatório, e não abri resultado, nota nem quantil.

---

_Reviewer: Claude (gsd-code-reviewer)_
_Depth: deep_

## Destino dos achados (2027-01-01)

Nenhum muda a rodada atual, então nenhum foi corrigido: mexer em arquivo vigiado pediria outro lote.

- **WR-01** e **IN-02:** ficam como limitação conhecida, para uma versão posterior. Antes de trocar a coleta do histórico, conferir se há semana ausente no meio da série.
- **WR-02:** a conferência à parte foi feita. Nenhuma unidade do AutoARIMA tem município na reserva, incluindo as da disputa e as da temporada anterior.
- **IN-01:** o caso sem variáveis externas está descrito no `03-09-SUMMARY.md`. O registro não muda para não divergir do texto de `modelos.md`.
