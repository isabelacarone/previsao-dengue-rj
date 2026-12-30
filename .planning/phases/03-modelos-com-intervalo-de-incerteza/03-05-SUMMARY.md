---
phase: 03-modelos-com-intervalo-de-incerteza
plan: 05
subsystem: modelos
tags: [teste-real, previsao-semanal, publicacao, calibracao]

requires:
  - phase: 03-modelos-com-intervalo-de-incerteza (plano 03)
    provides: unidades.calcular, selecao.json e proveniencia_modelos
  - phase: 02-refer-ncias-e-avalia-o-no-tempo
    provides: prever.py, a publicação que não sobrescreve e a conferência da cópia do dia
provides:
  - previsão semanal do modelo escolhido, em pasta própria (python -m previsao.prever_modelo)
  - publicar(pasta, destino, conteudo, registro) em prever.py
affects: [03-06, 03-07, 04]

tech-stack:
  added: []
  patterns:
    - "Os pacotes dos modelos são importados só dentro da gravação, para a falha deles virar linha em tentativas.jsonl"

key-files:
  created:
    - previsao/prever_modelo.py
    - tests/test_prever_modelo.py
  modified:
    - previsao/prever.py

key-decisions:
  - "A previsão do modelo só traz alvos da temporada da escolha (2026-27); sem nenhum, sai com 7"
  - "O .json registra também a coleta de população, que é entrada do modelo"

requirements-completed: []  # ver "Requisitos"

duration: cerca de 25min
completed: 2026-12-30
---

# Fase 3 Plano 05: previsão real do modelo escolhido

**O modelo escolhido já pode prever cada terça, calibrado, em `dados/previsoes/tempo-real-modelo`, sem tocar nas referências. Testado só com dado sintético. Nenhuma previsão real foi gravada e nada foi instalado no mini PC.**

## Commits

1. **Task 1:** `0877485` (feat), `publicar` extraído de `prever.py`, `prever_modelo.py` e testes

## Verificação

- O comando de verify do plano passou inteiro: `test_prever_modelo.py` sem teste pulado e suíte com 445 testes (418 de antes e 27 novos), em 8 min 22 s.
- `tests/test_prever.py` igual ao do commit-base e verde.
- `prever.py` não cita os módulos de modelo. `prever_modelo.py` não usa `.total(`.
- Os quatro arquivos das referências conferem com `referencias-antes.sha256`.
- Nenhum arquivo de `VIGIADOS_MODELOS` mudou. `modelos.toml` continua sem commit; `protocolo.toml` e `uv.lock` sem mudança.
- Com dado sintético: o que é posterior à data não muda um byte do CSV.

## Requisitos

Nenhum foi marcado em REQUIREMENTS.md:

- **MODEL-01:** o código existe desde o plano 01, mas nada rodou com dado real.
- **MODEL-07:** `prever_modelo` recebe `--doenca` e avisa que não há modelo para chikungunya. O plano 09 também declara o requisito e fecha a conferência.

## Desvios do plano

1. **[Regra 2] Só alvos da temporada da escolha.** O plano não trata a virada de temporada. A escolha é de 2026-27, e um alvo de 2027-28 não tem modelo escolhido. Nos sábados de referência de setembro de 2027 saem menos horizontes, e a partir do começo de outubro o programa sai com 7. Se o teste real tiver de seguir depois disso, é preciso uma escolha para 2027-28, que é decisão da usuária.
2. **[Regra 2] População nas fontes.** `Arquivo.fontes` não lista a coleta do IBGE, que o modelo usa.
3. **Ensaio fora da terça.** `calcular` só tem datas de terça. No `--ensaio` em outro dia, o programa prevê a terça do mesmo sábado de referência. Na rodada real é sempre a própria data.
4. **TDD com um commit.** O RED foi rodado (erro de importação) e não virou commit.

## Para o plano 06

- `prever_modelo.py` e `prever.py` estão fora de `VIGIADOS_MODELOS`: mudar um deles não invalida o lote.
- Depois do lote, `python -m previsao.prever_modelo --ensaio` mede o tempo e percorre o caminho com o dado real, sem mostrar valor previsto. Ele exige `modelos.toml` commitado e árvore limpa.

## Para o plano 07

- O mini PC precisa de: o grupo `modelos` instalado (`uv run --locked --group modelos`; no Linux o LightGBM pede a libgomp), o código e o `modelos.toml` commitados e iguais aos do lote, `dados/derivados/modelos/selecao.json` copiado do notebook, e em `dados/brutos` o histórico, o clima semanal dos 92, a população e as cópias semanais. Não conferi o que já existe lá.
- Sair com 7 não grava nada, nem em `tentativas.jsonl`. Quem monitora tem de olhar o código de saída.
- A pasta do modelo não tem `--conferir` nem lista de lacunas.
- **Tempo e memória não medidos.** Cada execução recalcula duas temporadas para calibrar, nos 92 municípios. Medir com `--ensaio` no mini PC antes de agendar, e agendar em tarefa separada e depois da das referências, para as duas não disputarem CPU e memória.
- Levar o código para o mini PC leva junto o `prever.py` com `publicar`. Os testes das referências passam sem alteração, mas vale um `python -m previsao.prever --ensaio` lá depois de atualizar.
- O programa não confere a trava de D-08 por conta própria: confere só que `selecao.json` é das regras e do código de agora.

## Known Stubs

Nenhum.

## Configuração pela usuária

Nenhuma.

---
*Phase: 03-modelos-com-intervalo-de-incerteza*
*Completed: 2026-12-30*

## Self-Check: PASSED

previsao/prever_modelo.py, tests/test_prever_modelo.py e o commit 0877485 conferidos.
