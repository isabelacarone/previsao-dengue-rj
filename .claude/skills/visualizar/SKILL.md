---
name: visualizar
description: Desenha a execução de um código, animada em HTML ou como diagrama Mermaid. Use com /visualizar, /visualizar mermaid, ou quando pedirem para visualizar o código, animar o fluxo ou desenhar a execução. Vale para Python, JavaScript e outras linguagens.
---

# Visualizar código

Argumento `mermaid`: diagrama. Sem argumento: página animada.

## Antes de desenhar

1. Delimite o trecho. Arquivo grande ou projeto inteiro não cabe numa animação: proponha uma função ou um caminho e diga qual escolheu.
2. Leia o código que o trecho chama. O desenho segue o que o código faz, mesmo quando isso contraria o nome ou o comentário.
3. Defina a entrada de exemplo e mostre qual é.
4. Se der para executar sem efeito fora da máquina (sem rede, sem gravar, sem gastar), execute com um rastreio e use os valores reais. Se não der, simule e escreva na própria visualização que os valores são simulados.

Nunca ponha no desenho segredo, token ou dado pessoal que esteja no código.

## Página animada (padrão)

Um arquivo HTML só, sem dependência de CDN, com:

- nós para funções, condições, laços, chamadas assíncronas e estruturas de dados, ligados por setas que se animam no caminho dos dados;
- controles de tocar, pausar, avançar, voltar e velocidade;
- a linha de código ativa destacada junto com o nó;
- painel com as variáveis e a pilha de chamadas. Em JavaScript assíncrono, também a fila de microtarefas, a fila de tarefas e o ciclo do event loop; em Python com `asyncio`, a fila de tarefas.

Gere os passos como uma lista de dados (linha, nó, variáveis, filas) e deixe a animação apenas percorrer a lista. Assim voltar um passo funciona sempre.

Abra a página e confira os controles antes de entregar. Grave fora do repositório, a não ser que peçam outra coisa.

## Mermaid

- `flowchart TD` para lógica e decisões, `sequenceDiagram` para chamadas entre módulos, APIs e eventos, `stateDiagram-v2` para máquina de estados.
- Nomes reais de funções e variáveis, rótulos curtos, aspas no rótulo que tiver parêntese ou dois-pontos.
- Passou de uns 25 nós, divida em dois diagramas.
