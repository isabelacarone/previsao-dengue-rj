---
phase: 03-modelos-com-intervalo-de-incerteza
plan: 03
subsystem: modelos
tags: [lote, unidades, retomada, disputa, trava, vazamento]

requires:
  - phase: 03-modelos-com-intervalo-de-incerteza (planos 01 e 02)
    provides: atributos, LightGBM, AutoARIMA, calibrar, proveniencia_modelos
provides:
  - unidades atômicas e retomáveis, com a calibração de cada uma
  - disputa por temporada e comandos lote, piloto e conferir
  - trava de um lote por vez, trava de D-08 e correcoes.toml
  - doença como parâmetro
affects: [03-04, 03-05, 03-06, 03-07, 03-09]

tech-stack:
  added: []
  patterns:
    - "Saída vale pelo sha256 dos arquivos vigiados, nunca pelo HEAD"
    - "O registro (.json) é gravado por último, por temporário e os.replace"

key-files:
  created:
    - previsao/unidades.py
    - previsao/experimento.py
    - correcoes.toml
    - tests/test_experimento.py
  modified:
    - previsao/arquivo.py

key-decisions:
  - "A trava de D-08 também recusa um HEAD que não descende do commit do primeiro resultado"
  - "A unidade não é gravada se um arquivo vigiado mudar enquanto ela é calculada"
  - "Uma selecao.json que ainda vale é reaproveitada, sem refazer a disputa"
  - "conferir confere as saídas por dados/derivados/modelos/saidas.json, gravado pelo lote depois do relatório"

requirements-completed: []  # ver "Requisitos"

duration: 47min
completed: 2026-12-30
---

# Fase 3 Plano 03: rodadas retomáveis, disputa por temporada e travas

**O lote está organizado: unidades que sobrevivem a uma queda, escolha do modelo de cada temporada só com o que se sabia na data, e a trava que impede mudar regra depois da primeira nota. Testado só com dado sintético. Nenhum `lote` ou `piloto` rodou com dado real, e a trava de verdade não foi armada.**

## Commits

1. **Task 1:** `8e9dc89` (feat), unidade, retomada, lista vigiada e doença
2. **Task 2:** `5ee3e76` (feat), disputa, piloto e `lote`
3. **Task 3:** `1de0286` (feat), travas, `conferir` e `correcoes.toml`

## Verificação

- Task 1: `test_experimento.py` sem teste pulado; suíte inteira com 373 testes (359 de antes e 14 novos).
- Task 2: suíte inteira com 386 testes.
- Task 3: suíte inteira com 406 testes, em pouco mais de 7 min; `correcoes.toml` commitado e `modelos.toml` sem commit nenhum.

- Os quatro arquivos das referências conferem com `dados/derivados/modelos/referencias-antes.sha256`.
- Nenhum `.total(` em `unidades.py` nem em `experimento.py`.
- No repositório real, só rodaram `lote --doenca chikungunya` (código 6) e `conferir --disputa` (código 5, porque havia arquivo sem commit). Nada foi gravado em `dados/`.
- `protocolo.toml` e `uv.lock` sem mudança. `modelos.toml` continua sem commit e não precisou mudar.

## Requisitos

Nenhum foi marcado em REQUIREMENTS.md, apesar de o plano citar MODEL-03 e MODEL-07:

- **MODEL-03:** a disputa existe e foi testada com dado sintético. Nada foi escolhido com dado real.
- **MODEL-07:** `lote`, `piloto`, `conferir` e `Arquivo` recebem a doença. A previsão semanal do modelo (plano 05) ainda não existe.

## Desvios do plano

1. **[Regra 2] `calcular` recebe `copias`.** O plano 05 precisa de `--copias`, e sem isto teria de mexer num arquivo vigiado.
2. **[Regra 2] Arquivo vigiado mudado no meio de uma unidade.** `modelos.toml` é lido do disco a cada unidade. A conferência depois da unidade chegaria tarde: o `.json` já teria o sha antigo. Agora o sha é conferido antes de gravar.
3. **[Regra 2] HEAD fora do histórico.** Com um `checkout` de commit antigo, `git log <commit>..HEAD` vem vazio. A trava exige que o commit do primeiro resultado seja ancestral do HEAD.
4. **Assinaturas.** `executar` e `rodar_unidade` recebem também `dados`, `raiz` e o registro de proveniência. `rodar_unidade` com `ate` devolve o resultado em memória e não grava, para uma unidade parcial não valer como inteira.
5. **Funções que o plano não nomeou:** `unidades.calcular`, `calibrar_unidade`, `cronometrar`, `vale`, `ler_unidade` e o arquivo `saidas.json`.
6. **TDD com um commit por tarefa.** O RED da Task 1 foi rodado (erro de importação). Nas Tasks 2 e 3 o código foi escrito antes dos testes, então não houve RED. O controle positivo da disputa passa: pontuada com o total, ela muda com o dado posterior.

## Escolhas onde o plano deixava margem

Estão em arquivo vigiado, podem mudar até o lote começar:

- O piloto mede a unidade mais pesada de cada modelo (LightGBM `grande` e AutoARIMA K=2, com clima e tratamento central). Para 8 e 13 semanas, só a parte do tempo gasta no treino do LightGBM é reescalada. Ele imprime os dois casos de escolhido (LightGBM ou AutoARIMA).
- A disputa calibra com a temporada anterior só se ela também for temporada de disputa. 2020-21 começa sem anterior.
- `conferir` sai com 5 se houver arquivo vigiado sem commit. `conferir` e `piloto` não usam a trava do lote.
- Com a trava armada, `correcoes.toml` precisa estar commitado e limpo mesmo sem correção nenhuma.

## Para o plano 04

- `relatorio_modelos.relatar(dados, raiz, proveniencia)` é chamado com argumentos nomeados. Ele tem de gravar em `dados/derivados/modelos/` os seis arquivos de `experimento.SAIDAS`: `modelos.csv`, `modelos.md`, `modelos.json`, `notas-modelos.csv.gz`, `quantis-modelos.csv.gz` e `erros-usados.csv`. Se faltar um, o lote falha no fim. `conferir` já cobra os seis, então a Task 1 do plano 04 não precisa mexer nele.
- `selecao.json`: `sha256_modelos`, `sha256_vigiados`, `commit` e `temporadas[S]` com `t_S`, `temporadas_usadas`, `corte_da_verdade`, `candidatos` (com `nota`), `melhor[modelo]` e `escolhido`. A configuração é `{modelo, tamanho_ou_k, clima, tratamento}`, e `Unidade(**config, cenario=..., semente=..., temporada=...)` monta a unidade. As temporadas de teste são as disputadas menos `[previsao_real]`.
- `experimento.unidades_de_teste(regras, modelos, {S: temporadas[S]})` dá a lista das unidades que existem.
- `unidades.calibrar_unidade(u, anterior, a, dados, regras)` devolve `(linhas, registros)`, com as linhas na ordem de `ler_unidade` (os brutos). `registros[i]["erros"]` tem chaves em tupla. `anterior` é a mesma unidade na temporada anterior, ou None se ela não existir: a S-1 das sementes 3 a 9 e dos cenários rápido e lento não tem anterior.
- No cenário `revisado`, o tratamento vira `nao`; no central, `otimista` vira `central`. Montar a chave sempre por `Unidade`.
- Não importar `experimento` de dentro de `relatorio_modelos` para buscar classes: o lote roda como `__main__`, e a importação criaria uma segunda cópia do módulo. Se precisar de `temporada_antes`, mover para `unidades.py`.

## Para o plano 05

- `unidades.calcular(u, dados, raiz, ate=t, copias=...)` devolve `{linhas, reservas, fontes, segundos, segundos_ajuste, ajustes}`, sem gravar. As linhas já têm `referencia`, `temporada` e `nivel_recente`, com datas como `date`, e vão direto para `calibrar.calibrar`.
- A escolha de 2026-27 é `selecao["temporadas"]["2026-27"]["escolhido"]`.
- `unidades.esquecer()` solta o que o processo guardou entre chamadas.

## Para o plano 06 e seguintes

- Os códigos de saída estão na docstring de `experimento.py`: 0, 1, 5, 6 e 7.
- Cada processo guarda os atributos de um contexto por vez. Com os 92 municípios, estimo algumas centenas de MB por processo, sem medição: vale olhar a memória no piloto, que roda os 6 em paralelo.
- A disputa roda num processo só, depois das unidades: calibra 288 unidades uma vez cada. Não medi com os 92; o piloto não inclui esse tempo na hora estimada para o `selecao.json`.
- A suíte inteira passa de 6 min e está perto do limite de 10 min do Bash.

## Pontos não conferidos

- Nada foi medido com os 92 municípios.
- A trava do lote no Linux (`fcntl`) não foi exercitada; os testes rodaram só no Windows.
- O lote ainda não sabe impedir a suspensão do Windows (pitfall 7 da pesquisa); isso fica para quem lançar o processo no plano 06.
- Se o processo principal for morto, um filho pode terminar a unidade em que está. As gravações são atômicas, e a unidade é conferida pelo sha256.

## Known Stubs

`lote` importa `previsao.relatorio_modelos`, que o plano 04 cria. Até lá, o `lote` real falharia no último passo. Ele também não pode rodar antes do commit de `modelos.toml`, no plano 06.

## Configuração pela usuária

Nenhuma.

---
*Phase: 03-modelos-com-intervalo-de-incerteza*
*Completed: 2026-12-30*

## Self-Check: PASSED

Arquivos criados e commits 8e9dc89, 5ee3e76 e 1de0286 conferidos.
