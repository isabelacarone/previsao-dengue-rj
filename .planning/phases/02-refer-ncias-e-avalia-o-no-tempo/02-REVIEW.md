---
phase: 02-refer-ncias-e-avalia-o-no-tempo
reviewed: 2026-12-29T19:58:00Z
depth: standard
files_reviewed: 21
files_reviewed_list:
  - protocolo.toml
  - baixar.py
  - baixar_clima.py
  - previsao/arquivo.py
  - previsao/atraso.py
  - previsao/avaliar.py
  - previsao/clima.py
  - previsao/metricas.py
  - previsao/prever.py
  - previsao/protocolo.py
  - previsao/referencias.py
  - tests/test_arquivo.py
  - tests/test_atraso.py
  - tests/test_avaliar.py
  - tests/test_baixar.py
  - tests/test_clima.py
  - tests/test_metricas.py
  - tests/test_prever.py
  - tests/test_protocolo.py
  - tests/test_referencias.py
  - tests/test_vazamento.py
findings:
  critical: 2
  warning: 7
  info: 5
  total: 14
status: issues_found
---

# Fase 2: revisão de código

## Narrative Findings (AI reviewer)

## Resumo

A suíte de testes passa. Não achei caminho em que a previsão da data t leia caso posterior a t, nem erro no WIS, na cobertura, na razão das somas, na SE 53, na escolha das semanas-alvo ou na comparação sobre o mesmo conjunto. O estado guardado entre instâncias criadas por `com` e a reutilização da amostra de erros também se mostraram corretos.

Os problemas estão na rodada semanal sem acompanhamento. Uma gravação interrompida ou uma cópia parcial pode deixar, de forma definitiva, uma previsão sem registro válido ou uma previsão errada.

Cada achado diz se foi **provado** (reproduzido com dados sintéticos, fora do repositório) ou **suspeito** (só leitura do código). Os gatilhos externos (disco cheio, queda de energia, resposta parcial da API) não foram observados. O que se provou é o efeito deles.

## Critical Issues

### CR-01: `.json` gravado pela metade é dado como previsão pronta

**File:** `previsao/prever.py:49-55`, `:113-122`, `:143`; `previsao/avaliar.py:353`

**Issue:** O CSV é publicado de forma atômica, mas o `.json` é escrito direto no destino, depois dele. Provado, com `json.dump` falhando no meio por falta de espaço:

1. A rodada das 14h publica o CSV, deixa um `.json` truncado e falha.
2. A rodada das 18h vê que os dois arquivos existem, imprime que já foi gravado e sai com 0.
3. `prever --conferir` e `avaliar tempo-real` passam a parar com `JSONDecodeError`. Um único arquivo estragado derruba a nota de todas as semanas.

Se o processo morrer antes de criar o `.json`, a rodada das 18h responde "CSV sem .json; nada muda" e a semana fica sem registro, mesmo sendo ainda terça. Também não há `fsync`, e uma queda de energia pode deixar os dois arquivos vazios.

**Fix:** Publicar o `.json` antes do CSV, também por arquivo temporário, `fsync` e `os.replace`. O CSV vira o último passo, e a presença dele passa a significar par completo. Um `.json` sem CSV pode ser substituído pela rodada seguinte.

```python
def _escrever_temporario(pasta, conteudo):
    descritor, temporario = tempfile.mkstemp(suffix=".tmp", dir=pasta)
    with os.fdopen(descritor, "wb") as f:
        f.write(conteudo)
        f.flush()
        os.fsync(f.fileno())
    return temporario

# em _gravar: se o destino já existe, devolve None;
# senão os.replace(tmp_json, destino.with_suffix(".json")) e, por último, os.link(tmp_csv, destino)
```

Com duas execuções simultâneas, é preciso uma trava para o `.json` de uma não cobrir o da outra. Em `conferir` e `_ler_previsoes`, tratar `.json` ilegível como problema daquele arquivo, sem parar o resto.

### CR-02: cópia parcial vira previsão publicada, sem aviso

**File:** `previsao/arquivo.py:110-112`, `:128-137`; `previsao/referencias.py:40-49`; `baixar.py:62`

**Issue:** `_completa` só olha se o manifesto lista os 92 municípios, e `baixar.casos` aceita qualquer resposta com cabeçalho e uma linha. Provado: com uma cópia do dia em que a série de um município tem uma única linha antiga, `prever` sai com 0 e publica "última semana" e "ano anterior" com o valor dessa linha, com intervalos estreitos. As semanas que faltam na janela viram ausentes, `_presente` recua o quanto for preciso e a previsão, que não se refaz, fica gravada. O `--ensaio` e o `--conferir` não acusam isso.

Semana recente ausente é prevista no protocolo. Uma série quase vazia dentro da janela é outra coisa.

**Fix:** Antes de gravar, comparar a cópia do dia com a anterior. Se algum município perdeu semanas que antes existiam (além de uma pequena tolerância), ou se a última semana presente está a mais de poucas semanas do sábado de referência, não gravar: registrar a tentativa e sair com 3. A rodada das 18h tenta de novo, depois de uma nova cópia.

## Warnings

### WR-01: um manifesto truncado derruba a previsão desta e das próximas semanas

**File:** `previsao/arquivo.py:40`, `:91-95`, `:110-112`, `:173-178`; `previsao/clima.py:59`; `baixar.py:131-132`

**Issue:** `baixar.executar` escreve `manifesto.json` direto no destino. Uma queda no meio deixa um manifesto truncado. Provado: `_completa` para com `JSONDecodeError` em vez de passar à cópia anterior, e a terça seguinte, já com cópia nova e boa, falha igual, porque as origens passadas voltam a ler a pasta estragada. O mesmo ocorre com um manifesto de clima (provado), embora as referências não usem clima: `fontes(t)` lê a versão de todas as coletas. A falha só termina com alguém apagando ou movendo a pasta.

**Fix:** Gravar o manifesto da cópia de casos por temporário e `os.replace`, como em `baixar_clima.fechar`. Em `_completa` e `_clima`, tratar `json.JSONDecodeError` como pasta incompleta e avisar.

### WR-02: uma coleta de clima inconsistente bloqueia todas as seguintes

**File:** `baixar_clima.py:62-65`, `:117-127`, `:156-169`

**Issue:** As páginas entram em `parcial.jsonl` antes da conferência de `fechar`. Se `fechar` falhar (total informado diferente entre páginas, por exemplo quando a fonte muda durante uma retomada), toda execução retoma a mesma pasta, não baixa nada e falha de novo. Provado com três execuções em semanas diferentes. Antes da fase havia uma coleta só; agora nenhuma versão semanal nova é criada, e versão perdida não se recupera.

**Fix:** Quando a conferência falhar, marcar a pasta como rejeitada (renomear `plano.json`, por exemplo) e sair com erro. A execução seguinte abre uma coleta nova.

### WR-03: coleta retomada aceita semana que estava pela metade quando foi baixada

**File:** `previsao/clima.py:52-59`, `:66-68`

**Issue:** `versao` é o maior `baixado_em`, e `carregar_pasta` corta em `versao - MARGEM`. Numa coleta retomada dias ou semanas depois, as páginas do primeiro dia são julgadas pela data do último. Provado: uma página baixada três dias depois do fim da semana é aceita porque outra página foi baixada três semanas mais tarde. A regra do próprio módulo (só vale o que terminou 14 dias antes do download) deixa de valer. Não afeta as referências, mas afeta o clima que a fase 3 vai usar. `base.py` usa a mesma função.

**Fix:** Usar o maior `baixado_em` para escolher a versão e o menor para o corte.

```python
corte = date.fromisoformat(min(i["baixado_em"] for i in itens)[:10]) - MARGEM
```

### WR-04: resposta de clima vazia fecha a coleta e vira a versão vigente

**File:** `baixar_clima.py:117-128`; `previsao/arquivo.py:176-181`

**Issue:** `fechar` só compara a contagem de linhas com o total informado pela própria resposta. Com `items` vazio e total zero, o manifesto é gravado (provado) e o código de saída é 0. Como vale a coleta mais recente, `clima(t)` passa a vir sem os municípios afetados. As semanas ausentes só aparecem em `faltas.json`, que ninguém lê.

**Fix:** Recusar município sem linhas ou com faltas muito acima da coleta anterior.

### WR-05: falha do git para a previsão sem deixar registro da tentativa

**File:** `previsao/prever.py:56-60`; `previsao/protocolo.py:18-20`

**Issue:** `_git` usa `check=True` e levanta `CalledProcessError` (ou `FileNotFoundError`), mas `rodar` só trata `RuntimeError`, fora do bloco que chama `_tentativa`. Provado: a execução termina com exceção e `tentativas.jsonl` não é criado. Pode ocorrer por dono diferente do diretório, `git` fora do PATH da unidade ou repositório estragado.

**Fix:** Tratar `(RuntimeError, OSError, subprocess.CalledProcessError)`, registrar a tentativa quando não for ensaio e sair com 5.

### WR-06: a lista de municípios não é vigiada

**File:** `previsao/protocolo.py:10`; `previsao/arquivo.py:54-55`

**Issue:** `municipios_rj.csv` decide quais municípios são previstos e quando uma cópia é completa, mas não está em `VIGIADOS`. Uma alteração sem commit muda a saída e o registro continua apontando o commit, como se o código fosse o dele. Suspeito (pela leitura).

**Fix:** `VIGIADOS = ("previsao", "protocolo.toml", "baixar.py", "municipios_rj.csv")`.

### WR-07: pasta de cópias errada deixa o teste real "pendente" sem erro

**File:** `previsao/arquivo.py:91`, `:100`; `previsao/avaliar.py:374`

**Issue:** A busca é `copias/*/manifesto.json`. Se `--copias` apontar um nível acima ou para uma pasta que não existe, nenhuma cópia é achada, `tempo-real` sai com 0 e todas as semanas aparecem como pendentes, para sempre. O relatório não diz quantas cópias foram encontradas nem qual é a mais recente. Suspeito quanto ao efeito no relatório, certo quanto à busca. Vale conferir o caminho usado no comando anotado.

**Fix:** Em `tempo_real`, sair com 1 se não houver nenhuma cópia completa na pasta, e escrever no relatório a data da cópia mais recente.

## Info

### IN-01: rodada parcial substitui a tabela oficial

**File:** `previsao/avaliar.py:287-291`, `:335-338`

**Issue:** `passado --cenarios ...` ou `--sementes ...` grava por cima de `passado.md`, `passado.csv` e das notas, sem marcar no relatório que é parcial. A tabela já aprovada pode ser trocada sem perceber.

**Fix:** Gravar rodada parcial em outra pasta ou avisar no cabeçalho.

### IN-02: valores do protocolo repetidos no código

**File:** `previsao/referencias.py:19`, `:22`, `:36`

**Issue:** Idade mínima, cortes e horizontes são constantes no código, iguais hoje a `protocolo.toml`, sem teste que compare a idade e os horizontes.

**Fix:** Ler do protocolo ou acrescentar o teste.

### IN-03: CSV publicado com permissão 0600

**File:** `previsao/prever.py:109-116`

**Issue:** `mkstemp` cria o arquivo só para o dono, e o `os.link` mantém o modo; o `.json` segue o `umask`. Só atrapalha se outra conta precisar ler. Suspeito.

**Fix:** `os.chmod(temporario, 0o644)` antes do link.

### IN-04: a nota do teste real não registra com que código foi feita

**File:** `previsao/avaliar.py:360-374`

**Issue:** `passado` e `prever` registram commit e protocolo; `tempo_real` não registra nem recusa mudança sem commit.

**Fix:** Incluir `protocolo.proveniencia()` no relatório.

### IN-05: parâmetro sem uso e código novo sem tipos

**File:** `previsao/clima.py:66-68`

**Issue:** `carregar_pasta(..., ate=None)` não é chamado com `ate` em nenhum lugar. Os módulos novos também não têm os tipos que o padrão de Python do projeto pede em código novo.

**Fix:** Remover `ate`; acrescentar tipos quando os arquivos forem tocados.

---

_Revisado em: 2026-12-29_
_Revisor: Claude (gsd-code-reviewer)_
_Profundidade: standard_
