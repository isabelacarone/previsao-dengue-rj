# Fase 3: Modelos com intervalo de incerteza - Mapa de padrões

**Mapeado:** 2026-12-30
**Arquivos:** 15 novos ou modificados
**Com análogo:** 13 de 15 (parcial conta). Sem análogo: a calibração CQR e o miolo dos dois modelos.

## Classificação

| Arquivo | Novo/mod. | Papel | Fluxo | Análogo | Qualidade |
|---|---|---|---|---|---|
| `modelos.toml` | novo | config | leitura | `protocolo.toml` | exata |
| `previsao/atributos.py` | novo | utilitário | transform | `previsao/referencias.py` | parcial |
| `previsao/modelo_lgbm.py` | novo | modelo | transform | interface de `Referencias` | parcial |
| `previsao/modelo_arima.py` | novo | modelo | transform | interface de `Referencias` | parcial |
| `previsao/calibrar.py` | novo | serviço | transform | `referencias.py` (`_amostra`, `_quantis`) | mesmo fluxo |
| `previsao/experimento.py` | novo | serviço/CLI | batch, arquivos | `previsao/avaliar.py` | exata |
| `previsao/prever_modelo.py` | novo | CLI | batch semanal | `previsao/prever.py` | exata |
| `tests/test_vazamento_modelos.py` (e testes de calibração, disputa, previsão) | novo | teste | - | `tests/test_vazamento.py`, `tests/test_prever.py` | exata |
| `previsao/arquivo.py` | mod. | store | leitura | ele mesmo | - |
| `previsao/protocolo.py` | mod. | utilitário | proveniência | ele mesmo | - |
| `previsao/prever.py` | mod. | CLI | arquivos | ele mesmo (extrair a publicação) | - |
| `pyproject.toml`, `uv.lock` | mod. | config | - | grupo `dev` | exata |
| `tests/test_arquivo.py`, `tests/test_protocolo.py` | mod. | teste | - | eles mesmos | - |

README fica para a fase 4. Não há unidade nem temporizador systemd versionado no repositório: para o mini PC não existe análogo aqui.

## Assinaturas que os módulos novos vão chamar

```python
# previsao/arquivo.py
RAIZ; FONTE_CLIMA; SEIS                                   # l.27-32
sabado_ref(t)                                             # l.35  último sábado < t
Arquivo(dados=RAIZ/"dados", copias=None, cenario="central", semente=0, raiz=RAIZ)   # l.52
  .protocolo  .municipios  .dados  .copias  .cenario  .semente
  .com(cenario=None, semente=None)        # l.71   mesmas leituras
  .valor(geo, domingo, t)                 # l.186  int ou None; única regra de visibilidade
  .serie(geo, t) -> {domingo: casos}      # l.204
  .inicio(geo)                            # l.166
  .total(geo, domingo)                    # l.170  só para pontuar
  .clima(t) -> {(geo, domingo): {temp_min, temp_med, temp_max, precip_tot, umid_min, umid_med, umid_max}}  # l.221
  .copia(t)  .copias_completas()  .defeitos_da_copia(pasta, t) -> str | None   # l.85, 100, 117
  .fontes(t) -> {fonte/pasta: sha256}     # l.230  chamar DEPOIS de prever

# previsao/atraso.py
curva(protocolo, cenario) -> [p(0), ..., 1.0]             # l.8; não aceita "revisado"

# previsao/referencias.py
NOMES = ("ultima_semana", "ano_anterior", "media_historica")
SEIS, TERCA (3 dias), IDADE (10 semanas)                  # l.20-22
Referencias(arquivo).observado(geo, domingo_alvo)         # l.32  valor na idade 10
Referencias(arquivo).prever(t, municipios, horizontes=(1,2,3,4))   # l.36

# previsao/metricas.py
wis(q, y)  wis_log(q, y)  cobre(q, y, nivel)  relativo(soma, soma_ultima)

# previsao/protocolo.py
RAIZ; NIVEIS; VIGIADOS; carregar(raiz=RAIZ); proveniencia(raiz=RAIZ) -> dict
#   chaves: commit_codigo, commits_protocolo, sha256_protocolo, python; RuntimeError se houver sujeira

# previsao/calendario.py
SEMANA; INICIO_HISTORICO; inicio_se1(ano); semana_de(data); grade(ini, fim); temporada(data_ini_se); semanas_da_temporada(nome)

# previsao/avaliar.py
datas(temporadas, horizontes) -> {t: {h: (temporada, sabado_alvo)}}       # l.62
_gz(caminho)  _escritor(f)  _juntar(destino, colunas, partes)             # l.74, 81, 154
_executar(tarefas, processos)   # l.130; presa a _rodada e a tarefa[5]/[6]: copiar, não importar
_mudou(raiz, antes, depois)     # l.270; usa protocolo.VIGIADOS
QUANTIS, COLUNAS_NOTAS, COLUNAS_QUANTIS, GRAVADO/PROBLEMA/SEM_COMMIT      # l.49-55
numero(v, casas)                                                          # l.209

# previsao/prever.py
COLUNAS; GRAVADO, PROBLEMA, SEM_COPIA, FORA_DO_DIA, SEM_COMMIT = 0,1,3,4,5   # l.38-40
rodar(dados, copias=None, agora=None, ensaio=False, proveniencia=None)       # l.79
_gravar(a, t, pasta, registro, agora) -> int | None                          # l.146
ler_registro(arquivo)  lacunas(previsoes, hoje, primeira_terca)              # l.47, 209
_travada(pasta)  _temporario(pasta, bytes)  _sincronizar_pasta(pasta)  _tentativa(destino, agora, motivo)

# população e tabela
previsao.populacao.carregar(raiz=RAIZ) -> linhas   # lê raiz/dados/brutos, NÃO Arquivo.dados
previsao.populacao.vigente(linhas, geocodigo, dia)
previsao.relatorio_dados.tabela(cabecalho, linhas)
```

## Padrões por arquivo

### `modelos.toml`
**Análogo:** `protocolo.toml`. Cabeçalho em comentário dizendo que é congelado, `versao = 1`, uma seção por assunto, comentário com o porquê ao lado da regra.
```toml
# Regras da avaliação, fixadas antes do primeiro cálculo de erro.
# Qualquer mudança depois do primeiro commit deste arquivo é uma alteração declarada.
versao = 1
```
Carregar como `protocolo.carregar` (l.13-15): `tomllib.load` de `raiz / "modelos.toml"`.

### `previsao/atributos.py`
**Análogo:** `previsao/referencias.py`. Funções sobre `Arquivo`, sem abrir arquivo direto e sem `Arquivo.total` (l.8).

Semana presente mais recente (l.62-70) e valor na idade 10 (l.32-34):
```python
inicio = self.arquivo.inicio(geo)
while domingo >= inicio:
    casos = self.arquivo.valor(geo, domingo, t)
    if casos is not None:
        return domingo, casos
    domingo -= SEMANA
return None, None
```
```python
return self.arquivo.valor(geo, domingo_alvo, domingo_alvo + SEIS + IDADE + TERCA)
```
Imports (l.10-16): biblioteca padrão, linha em branco, `from previsao.arquivo import sabado_ref`.

Cuidado: `Arquivo.clima(t)` monta um dicionário novo a cada chamada; chamar uma vez por data.

### `previsao/modelo_lgbm.py` e `modelo_arima.py`
**Análogo (só interface):** `Referencias.prever`, l.57-59. Devolver as mesmas chaves, com o nome do modelo em `referencia`:
```python
saida.append({"referencia": nome, "geocodigo": geo, "h": h, "sabado_ref": referencia,
              "sabado_alvo": sabado_alvo, "ponto": round(ponto, 6),
              "quantis": _quantis(ponto, erros)})
```
Volta da escala log, corte em zero e arredondamento (l.107):
```python
[round(max(0.0, expm1(log1p(ponto) + cortes[c - 1])), 6) for c in CORTES]
```
Acrescentar `sorted` nos modelos (a referência não precisa). O miolo (LightGBM, AutoARIMA) vem do RESEARCH, Padrões 2 e 3. Importar as bibliotecas novas só aqui.

### `previsao/calibrar.py`
**Análogo:** `referencias.py`. Limite de elegibilidade (l.39-40), que a calibração deve repetir:
```python
# o sábado do alvo mais novo que já dá erro; no domingo e na segunda, a idade 10 dele é depois de t
limite = min(referencia - IDADE, t - IDADE - TERCA)
```
Erro em log (l.95-96): `log1p(visto) - log1p(ponto)`, com `visto = observado(geo, alvo)` ignorando `None`.

Atenção: `metricas.cobre` só aceita 0.50 e 0.90 (`LIMITES`, l.9-10; outro nível dá `KeyError`). Os índices de 80 e 95 para o CQR saem de `protocolo.NIVEIS`. Não mudar `LIMITES` sem necessidade.

### `previsao/experimento.py`
**Análogo:** `previsao/avaliar.py`.

Proveniência antes e depois, e só gravar no fim (l.286-291, 317-324):
```python
conferir = proveniencia or (lambda: protocolo.proveniencia(raiz))
try:
    registro = conferir()
except RuntimeError as e:
    print(e)
    return SEM_COMMIT
...
if mudou:
    print("o código ou o protocolo mudou durante a rodada; nada gravado")
    return SEM_COMMIT
```
Processos (l.301-302, 142-150):
```python
processos = processos or max(1, min(6, (os.cpu_count() or 1) - 2))
executor = ProcessPoolExecutor(max_workers=min(processos, len(tarefas)))
try:
    futuros = {executor.submit(_rodada, *tarefa): i for i, tarefa in enumerate(tarefas)}
    ...
finally:
    executor.shutdown(cancel_futures=True)
```
Gravação (l.313, 347-350): `tempfile.TemporaryDirectory(dir=destino)` seguido de `os.replace`. Aqui a diferença é gravar cada unidade assim que termina, para retomar.

Pontuar (l.107-120): verdade `a.total(geo, sabado - SEIS)`, `None` vai para ausentes, nota `(wis_log, wis, cobre50, cobre90)`. Na disputa, a verdade é `Referencias(a).observado`, nunca `total`.

Mesmos casos das referências: ler `dados/previsoes/retrospectiva/notas.csv.gz` (colunas `COLUNAS_NOTAS`); caso sem previsão do modelo para a rodada. `passado.json` traz `proveniencia.sha256_protocolo`.

Agregação (l.188-200): média das sementes; WIS relativo soma antes de dividir (`metricas.relativo`).

CLI (l.471-488): `argparse` com `prog="python -m previsao.X"`, `sys.stdout.reconfigure(encoding="utf-8")`, `sys.exit(principal())`, códigos de saída documentados no docstring do módulo. `dados`, `saida`, `municipios`, `temporadas` e `proveniencia` injetáveis para o teste. O andamento mostra só unidade e tempo (l.132-134).

### `previsao/prever_modelo.py`
**Análogo:** `previsao/prever.py`, `rodar` (l.79-137), na mesma ordem: terça e data mínima; CSV já existe; proveniência; cópia do dia; defeitos; gravar; qualquer exceção vira linha em `tentativas.jsonl` e sobe.
```python
a = Arquivo(dados, copias, regras["cenario"], regras["semente"])
copia = a.copia(t)
if copia is None or not (ensaio or copia.name.startswith(t.isoformat())):
    ...
    return SEM_COPIA
if defeitos := a.defeitos_da_copia(copia, t):
    ...
    return SEM_COPIA
```
Pasta própria: `dados/previsoes/tempo-real-modelo/`. Nunca a das referências (`avaliar.tempo_real`, l.395-397, exige exatamente `NOMES`). Sem argumento de data na linha de comando (`tests/test_prever.py`, `test_linha_de_comando_nao_aceita_data`).

### `previsao/prever.py` (extrair a publicação)
`_gravar` está preso a `Referencias` (l.148) e à mensagem dela. Extrair as l.159-181 para algo como `publicar(pasta, sabado, conteudo, registro) -> bool`, mantendo a ordem: `_travada`, confere destino, dois `_temporario`, `chmod` do `.json`, `os.replace` do `.json`, `_sincronizar_pasta`, `os.link` do CSV. Os bytes das referências não mudam. `_travada` cria `prever.lock` na pasta, e os testes esperam esse nome.

### `previsao/arquivo.py` (doença)
```python
def _itens_de_dengue(pasta):   # l.40-43, usado em _completa (l.150) e _series_da_copia (l.155)
    ... if i["arquivo"].startswith("dengue_")}
```
Acrescentar `doenca="dengue"` no fim dos argumentos de `__init__` (a l.109 de `prever.py` passa os quatro primeiros por posição). Só o caminho das cópias filtra por prefixo: `ler_historico` (`relatorio_dados.py` l.44-52) lê tudo do manifesto do histórico, que é o de dengue. Por isso a recusa de doença sem modelo tem de vir antes de qualquer leitura.

### `previsao/protocolo.py`
```python
VIGIADOS = ("previsao", "protocolo.toml", "baixar.py", "municipios_rj.csv")   # l.10
```
Somar `modelos.toml`, `pyproject.toml`, `uv.lock`. `proveniencia_modelos()` chama `proveniencia()` e acrescenta `commits_modelos` e `sha256_modelos`, copiando l.28 (`.replace(b"\r\n", b"\n")`) e l.31. Ler `modelos.toml` só na função nova, nunca em `proveniencia()`.

**Risco para D-11:** `VIGIADOS` vale também para `prever` (referências). Com `modelos.toml`, `pyproject.toml` ou `uv.lock` na lista, uma mudança local neles no clone do mini PC (um `uv run` que reescreva o `uv.lock`, por exemplo) faz as referências recusarem com código 5. Alternativa para o plano avaliar: `VIGIADOS_MODELOS` separado, usado só por `proveniencia_modelos()` e pelo `_mudou` do experimento. O CONTEXT pede o arquivo novo em `VIGIADOS`; se ficar na lista global, usar `uv run --locked` ou `--frozen` no mini PC.

### `tests/test_vazamento_modelos.py`
**Análogo:** `tests/test_vazamento.py`.
```python
def verificar_sem_vazamento(prever, montar, t):              # l.50-54
    limpo, envenenado = montar(envenenado=False), montar(envenenado=True)
    saida = prever(limpo, t)
    assert all(saida), "sem saída não há o que verificar"
    assert prever(envenenado, t) == saida
```
Controle positivo por subclasse errada de propósito (l.70-83) e `pytest.raises(AssertionError)` (l.96-101).

Reaproveitar (import direto, como `from test_referencias import ...`):
- `test_vazamento`: `montar(dados, t, envenenado, com_copia)`, `montagem`, `VENENO`, `CENARIOS`
- `test_referencias`: `RIO`, `ANGRA`, `MUNICIPIOS`, `SEMANAS`, `TOTAIS`, `ZEROS`, `gravar`, `historico`, `copia`
- `test_arquivo`: `coleta_de_clima(dados, nome, valor)` (só Rio; `SEMANAS` desde 2023)
- `REGISTRO` falso como em `test_avaliar.py` e `test_prever.py`

A população sintética não existe nesses auxiliares; os atributos `pop` e incidência vão precisar dela na pasta de teste (ver `tests/test_populacao.py`, l.13-25) e de `raiz` injetável.

## Padrões comuns

- **Leitura:** só por `Arquivo`; sha256 conferido contra o manifesto.
- **Saída:** em `dados/`, fora do Git, com proveniência e `fontes`; `newline="\n"` e `lineterminator="\n"`.
- **Erro:** `ValueError`/`RuntimeError` com mensagem em português; CLI devolve código numérico; nada de `except` que engole, fora a reserva do ARIMA, que registra.
- **Estilo:** nomes e docstrings em português, docstring de módulo com uso e códigos de saída, linha de até 120 colunas (o padrão do projeto vence as 88 da skill). Skill `python-code-standards`: tipos no código novo.

## Testes existentes afetados

Conferido no git, num repositório temporário: `status`, `diff` e `log` com caminho inexistente saem sem erro e vazios. Os testes não foram rodados.

| Mudança | Teste | Efeito esperado |
|---|---|---|
| Somar arquivos a `VIGIADOS` | `test_protocolo.py` (`repositorio`, l.20-28, não cria os novos) e `test_avaliar.py` l.180-198 (`_mudou`) | Não quebram. Acrescentar os três caminhos ao `repositorio` e ao `parametrize` de `test_arvore_suja_e_recusada` (l.63-64) |
| Ler `modelos.toml` dentro de `proveniencia()` | todos os de `test_protocolo.py` | Quebrariam (arquivo ausente) |
| `Arquivo(doenca=...)` com padrão no fim | `test_arquivo.py` (`test_so_a_dengue_entra`, `test_outra_semente_reaproveita_as_leituras`) | Não quebram |
| Extrair a publicação de `prever.py` | `test_prever.py`: `test_ensaio_percorre_a_gravacao_e_nao_deixa_nada` (ordem registro, fontes, replace `.json`, link `.csv`); testes que trocam `prever.os.link`/`fsync`; `test_csv_criado_durante_a_rodada_nao_e_trocado` | Passam se a ordem e o módulo `os` forem mantidos |
| `prever` ou `avaliar` importar módulo de modelo | `test_prever.py::test_importar_nao_carrega_o_duckdb` | Manter `prever` leve. `prever_modelo` importa de `prever`, nunca o contrário |

## Sem análogo

| Arquivo ou parte | Motivo | Usar |
|---|---|---|
| Treino LightGBM e AutoARIMA | não há modelo treinado no repositório | RESEARCH, Padrões 2 e 3 |
| CQR em `calibrar.py` | os quantis atuais vêm de erros simétricos, não de ajuste de intervalo | RESEARCH, Padrão 4 |
| Unidade systemd do modelo | não versionada | RESEARCH, Padrão 7; instalação precisa de autorização |

## Metadados

Lidos: `previsao/` (arquivo, atraso, referencias, metricas, protocolo, calendario, avaliar, prever, populacao; trechos de clima, base e relatorio_dados), `tests/` (vazamento, protocolo; trechos de arquivo, referencias, avaliar, prever), `protocolo.toml`, `pyproject.toml`. Nada em `dados/` foi aberto.
