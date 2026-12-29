---
phase: 02-refer-ncias-e-avalia-o-no-tempo
verified: 2026-12-29T21:44:30Z
status: human_needed
score: 4/5 must-haves verified
overrides_applied: 0
human_verification:
  - test: "Terça 2027-01-05, entre 14h e 18h: conferir se o primeiro arquivo da previsão semanal foi gravado e rodar `prever --conferir`"
    expected: "Um CSV e o .json ao lado, feitos com a cópia do próprio dia, sha256 confere, saída 0. Guardar o sha256 para a semana seguinte"
    why_human: "Depende do calendário e do servidor. Nenhuma previsão pode ser criada antes para cumprir o critério"
    date: 2027-01-05
  - test: "Terça 2027-01-05, a partir das 15h: conferir a coleta semanal do clima com o código novo"
    expected: "Chave e rede funcionam, uma pasta datada nova é criada e as anteriores continuam iguais"
    why_human: "Depende de serviço externo e do servidor. O código novo ainda não pediu nenhuma página"
    date: 2027-01-05
  - test: "Quarta 2027-01-06: conferir se o backup diário trouxe a previsão gravada"
    expected: "CSV e .json no backup, com o mesmo sha256 do servidor"
    why_human: "A cópia de uma previsão real nunca foi provada"
    date: 2027-01-06
  - test: "Terça 2027-01-12: conferir o segundo arquivo e o primeiro"
    expected: "Um arquivo novo, e o primeiro com o mesmo sha256 de 2027-01-05"
    why_human: "O critério 5 só pode ser visto com duas semanas reais"
    date: 2027-01-12
  - test: "A partir da terça 2027-03-23: rodar `python -m previsao.avaliar tempo-real` com as cópias e previsões reais"
    expected: "A primeira semana-alvo recebe nota, e semanas sem previsão aparecem como lacuna"
    why_human: "Uma semana só tem nota 10 semanas depois. Até lá o erro no teste real não existe"
    date: 2027-03-23
---

# Fase 2: relatório de verificação

**Objetivo:** a usuária vê quanto erram três referências simples quando a previsão só usa o que se sabia na data, no passado com atraso simulado e no teste real.

**Verificado em:** 2026-12-29
**Situação:** `human_needed`
**Reverificação:** não, é a primeira.

## Conclusão

O passado com atraso simulado está entregue e foi conferido no código e nas saídas. O teste real está pronto, mas ainda não aconteceu: não existe nenhuma previsão gravada, porque a primeira só pode sair em 2027-01-05. Por isso o critério 5, o AVAL-07 e a parte "no teste real" do objetivo continuam abertos. Não achei código faltando.

## Critérios de sucesso

| # | Critério | Situação | Evidência |
|---|---|---|---|
| 1 | Dada uma data, só saem casos e clima conhecidos nela, pela mesma função no passado e nas cópias reais | Verificado | `Arquivo.valor` é a única regra de visibilidade dos casos. Rodei o comando numa data passada (origem simulada) e na data da cópia real mais recente (origem cópia). Nos 92 municípios não apareceu semana posterior ao sábado de referência, e o clima respeitou o corte |
| 2 | Testes passam no código correto e falham no caso com dado posterior | Verificado | `tests/test_vazamento.py` passa e tem dois controles positivos (ler a semana seguinte e usar o total final), que precisam acusar o erro |
| 3 | Cenários e premissas versionados antes do primeiro cálculo de erro | Verificado | `protocolo.toml` tem um único commit (`3cd9674`), que só contém esse arquivo e é anterior aos commits das referências e das métricas. A tabela registra esse commit como origem |
| 4 | Tabela com as três referências, 1 a 4 semanas, 92 municípios, três temporadas, WIS em casos e em log, relativo pela razão das somas e coberturas | Verificado | A tabela existe e está completa. A usuária a aprovou em 2026-12-29 |
| 5 | A cada semana um arquivo novo, e os anteriores não mudam | Pendente até 2027-01-12 | O código está pronto e testado. Não há arquivo real ainda |

**Nota:** 4 de 5. O quinto não falhou: só pode ser visto com o passar das semanas.

## Conferências independentes

Feitas fora do repositório, com um script próprio, sem repetir o que os resumos dizem.

| Conferência | Resultado |
|---|---|
| Resumo da tabela refeito a partir das notas linha a linha (médias, razão das somas, coberturas, com e sem a capital) | Sem divergência |
| WIS e coberturas refeitos em amostra, pela fórmula dos intervalos, contra o total do histórico | Sem divergência |
| As três referências avaliadas sobre os mesmos municípios e semanas | Confirmado |
| Quantis sem cruzamento e sem valor negativo | Confirmado |
| Código atual, depois das correções da revisão, repete os quantis da rodada aprovada (amostra de datas, curva central) | Sem divergência |

## Artefatos e ligações

Todos os artefatos declarados nos planos existem, têm conteúdo real e estão ligados.

| Ligação | Situação |
|---|---|
| `protocolo.py` lê `protocolo.toml` | Ligada |
| `arquivo.py` usa `atraso.py` e só os itens de dengue das cópias | Ligada |
| `referencias.py` lê tudo por `Arquivo.valor` | Ligada |
| `prever.py` chama a proveniência antes de gravar e publica sem sobrescrever | Ligada |
| `avaliar.py` usa `referencias.py` e `metricas.py` | Ligada |
| Agendamento da previsão no servidor | Não conferido aqui |

A ferramenta automática marcou três ligações como não encontradas por erro na leitura das expressões regulares dos planos. Conferi as três no código.

Sobre o servidor não acessei nada. Segundo o orquestrador, o commit `33fe63f` está instalado, o ensaio pelo agendador saiu com 0, o temporizador disparou sozinho às 18h com a saída esperada e o agendamento da coleta de casos não mudou.

## Testes

Rodei de novo, em grupos paralelos, os arquivos de vazamento, métricas, protocolo, previsão, atraso, download, arquivo, clima, referências e avaliação. Todos passaram. A suíte completa não foi repetida aqui; o orquestrador informa que passou pouco antes.

## Requisitos

Os sete aparecem em algum plano da fase. Nenhum ficou órfão.

| Requisito | Situação | Evidência |
|---|---|---|
| AVAL-01 | Atendido | `arquivo.py`: `valor`, `serie`, `clima`, `ver_em` |
| AVAL-02 | Atendido | Três cenários em `protocolo.toml`, fixados antes dos erros |
| AVAL-03 | Atendido | Teste de vazamento com controles positivos |
| AVAL-04 | Atendido | `referencias.py`, 9 quantis de 1 a 4 semanas |
| AVAL-05 | Atendido | Três temporadas, semana a semana, 92 municípios |
| AVAL-06 | Atendido | `metricas.py` e `avaliar.py`, razão das somas |
| AVAL-07 | Pendente | Código, agendamento e proteção contra sobrescrita prontos. Falta a primeira gravação real. Continua aberto em `REQUIREMENTS.md`, o que está certo |

## Avisos que não bloqueiam

- O clima das datas passadas vem de uma coleta feita depois, cortada em 14 dias antes da data. Não é o que estava publicado na época. As referências não usam clima, mas isso pesa na fase 3.
- Os commits da fase ainda não foram enviados ao remoto. A data do protocolo é a do relógio local, como o próprio arquivo declara.
- As regras novas de recusa de cópia e de coleta (CR-02, WR-02, WR-03, WR-04) passam nos testes, mas o relatório das correções pede conferência humana delas. Os limites conhecidos estão em `02-REVIEW-FIX.md`.
- A suíte só rodou no Windows.
- A usuária aprovou a tabela do passado. Ela não comentou a leitura por data nem o relatório vazio do teste real.
- Seguem abertos IN-02 a IN-05 da revisão e os avisos do `ruff` em `deferred-items.md`.

Não há marcadores `TBD`, `FIXME`, `XXX` ou `TODO` no código, nos testes nem no protocolo.

## Lacunas

Nenhuma lacuna de código. O que falta está em `human_verification`, com data. Uma terça que passar sem arquivo vira lacuna do teste real e não se refaz.

---

_Verificador: Claude (gsd-verifier)_
