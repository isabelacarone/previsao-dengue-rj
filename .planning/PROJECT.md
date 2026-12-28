# Previsão de dengue no Rio de Janeiro

## What This Is

Projeto público de machine learning que prevê os casos semanais de dengue nos 92 municípios do estado do RJ, de 1 a 4 semanas à frente, com intervalo de incerteza. É um portfólio técnico: o leitor é um recrutador ou alguém da área de dados que abre o repositório e precisa decidir se confia no método. Não é alerta oficial de saúde.

## Core Value

Uma avaliação honesta: a previsão de cada data usa só o que se sabia naquela data, dentro do que os dados permitem, e o resultado sai publicado mesmo que o modelo perca para uma referência simples.

## Requirements

### Validated

- ✓ Coleta de casos (dengue e chikungunya) no InfoDengue, com manifesto e hash; existente (`baixar.py casos`)
- ✓ Coleta de clima ERA5 pelo Mosqlimate para 3 municípios; existente (`baixar.py clima`)
- ✓ Cópia semanal dos casos dos 92 municípios, datada e nunca sobrescrita; existente (`baixar.py semanal`). O primeiro disparo automático é em 2026-12-29 e ainda não foi visto rodando
- ✓ Medição de semanas faltantes e zeradas; existente (`medir_casos.py`, `medir_clima.py`)

### Active

- [ ] Base única de casos, clima e população por semana e município, para os 92
- [ ] Confirmação de que há histórico para validar pelo menos 3 temporadas
- [ ] Referências simples: última semana, mesma semana do ano anterior e média histórica
- [ ] Validação no tempo, com pelo menos 3 temporadas, incluindo 2023-24 e 2025-26
- [ ] Modelos melhores com intervalo de incerteza, comparados com as referências
- [ ] Tratamento do atraso de notificação das semanas recentes
- [ ] Duas avaliações: passado com dados revisados e atraso simulado; teste real com as cópias semanais
- [ ] Erro por município e por faixa de população, com limitações
- [ ] Um comando que refaz tudo, da base às tabelas de erro

### Out of Scope

- Modelo de chikungunya: semanas zeradas demais na maioria dos 92 municípios. O código recebe a doença como parâmetro, para não fechar a porta
- Espírito Santo: inconsistência nas notificações (issue 6)
- Alerta de "acima do esperado para a semana": é a fase 2 da issue 6, depois do v1
- Rede neural: só entra como desafiante, depois do LightGBM
- Painel, site ou API: o público do v1 lê o repositório
- Publicar dados brutos ou base derivada: licença não confirmada

## Context

**Origem:** issue 6 de `isabelacarone/isabelacarone.github.io`. Ela ainda diz "reserva"; a decisão de 2026-12-28 vale mais, e o projeto passou à frente dos outros três.

### Comprovado (medido em 2026-12-28)

- Sonda de 3 municípios, 104 semanas (2024-12-29 a 2026-12-26): só a semana 202651 faltava nas seis séries.
- Dengue, semanas zeradas: Rio 0/103 (50.464 casos), Volta Redonda 0/103 (1.232), Natividade 59/103 (263).
- Medidas dos 92 municípios (total de casos, semanas zeradas, notificados e prováveis): feitas, mas só na cópia local, em `dados/notas-locais.md`, até a licença ser confirmada. A diferença entre notificados e prováveis cresce nos anos recentes e precisa ser explicada no README final.
- Clima dos 3 municípios: 723 de 728 dias, faltando os 5 últimos.
- A API do InfoDengue devolve só a versão atual de cada semana. O histórico de versões começa em 2026-12-28, nas cópias deste projeto.
- O endpoint de notificações do Mosqlimate responde 403 (só admin).
- O Mosqlimate bloqueia com 429 após cerca de 10 requisições; esperar 62 s resolve.

### Suposição ou não verificado

- Histórico longo: só Natividade foi testada (52 linhas em 2010, 2016, 2023 e 2024). Os outros 91 não foram verificados.
- Clima dos outros 89 municípios: não baixado.
- O nome da fonte de clima: o README diz ERA5, e a pesquisa achou ERA5-Land na documentação do Mosqlimate. Falta conferir na página original.
- ERA5 não foi comparado com estações do INMET.
- Um zero pode ser semana sem casos ou sem notificação; a API não diferencia.
- Fonte de população por ano: a definir. O InfoDengue traz uma coluna `pop`.
- Tamanho do atraso de notificação: não medido. Com cópias só a partir de 2026-12-28, o atraso simulado no passado terá de se apoiar nelas ou em premissa declarada.

### Infraestrutura pronta (não refazer)

- Um servidor próprio coleta os 92 municípios toda terça às 12h em `dados/brutos/infodengue-semanal`.
- As coletas novas são copiadas para um disco de backup todo dia às 13h. Caminhos em `dados/notas-locais.md`.

## Constraints

- **Publicação**: nenhum dado nem resultado vai a público até a licença ser confirmada. Nenhuma licença foi achada nas páginas lidas do InfoDengue e do Mosqlimate; o dataset Zenodo 13328231 é CC BY 4.0, mas não cobre a API
- **Segurança**: `.env` tem a chave real do Mosqlimate. Não exibir, commitar nem copiar para disco portátil
- **Dados**: `dados/` fica fora do Git; pastas brutas são datadas e nunca sobrescritas
- **Git**: `.planning/` é público desde 2026-12-28: não escrever nele caminho pessoal, chave nem número medido que ainda não esteja no README; isso vai para `dados/notas-locais.md`. Commits em Conventional Commits, só no nome da usuária, sem `Co-Authored-By`. Push só com pedido dela, em comando isolado
- **Ambiente**: antes de qualquer `uv`, definir `UV_PROJECT_ENVIRONMENT=.venv`, senão ele altera o ambiente de outro projeto. Caminhos desta máquina em `dados/notas-locais.md`
- **Hardware**: treino em CPU; o mini PC não tem GPU
- **Limite de API**: respeitar o 429 do Mosqlimate e não pesar no InfoDengue
- **Isolamento**: trabalhar só nesta pasta; as exceções estão em `dados/notas-locais.md`
- **Texto**: português do Brasil, passado pela skill `humanizador-ptbr`

## Critérios de parada (issue 6)

- Histórico curto demais para 3 temporadas
- Clima faltando
- Licença que impeça publicar

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Seguir com dengue, chikungunya fora por enquanto | Semanas zeradas demais | — Pending |
| Começar sem a licença confirmada, com publicação bloqueada | O trabalho local não depende dela | — Pending |
| Público: portfólio técnico | Escolha da usuária em 2026-12-28 | — Pending |
| Duas avaliações, passado e teste real | A API não guarda versões antigas, então o passado não reproduz o que se sabia na época | — Pending |
| O v1 fecha com a avaliação do passado; o teste real entra com as semanas que houver | Não travar a entrega por meses de coleta | — Pending |
| Prever os 92 municípios | Mostrar onde a previsão não ajuda, em vez de esconder os pequenos | — Pending |
| Pesquisa de domínio antes dos requisitos | Escolha da usuária em 2026-12-28 | — Pending |
| Alvo: casos notificados (`casos`) | É a série medida na sonda; os prováveis dependem de descarte posterior (suposição). A fase 1 mede `casprov` para comparar | — Pending |
| Temporada da SE 41 à SE 40 | Recorte do desafio Infodengue-Mosqlimate | — Pending |
| Clima semanal, e não diário | Escolha da usuária em 2026-12-28: coleta de minutos em vez de cerca de 10 horas (estimativas) | — Pending |
| Conferir amostra com SINAN e INMET na fase 1 | Pedido da issue 6, mantido pela usuária em 2026-12-28 | — Pending |
| `.planning/` publicado, com `commit_docs: true` | Escolha da usuária em 2026-12-28, no lugar da decisão anterior de deixar local | — Pending |

## Evolution

Este documento muda nas transições de fase e nos marcos.

**Depois de cada fase** (`/gsd-transition`):
1. Requisito invalidado? Vai para Out of Scope, com o motivo
2. Requisito validado? Vai para Validated, com a fase
3. Requisito novo? Entra em Active
4. Decisão tomada? Entra em Key Decisions
5. "What This Is" ainda descreve o projeto? Se não, atualizar

**Depois de cada marco** (`/gsd:complete-milestone`):
1. Revisar todas as seções
2. Conferir se o Core Value ainda é a prioridade
3. Conferir se os motivos de Out of Scope ainda valem
4. Atualizar Context com o estado atual

---
*Last updated: 2026-12-28 after roadmap approval*
