---
name: python-code-standards
description: Padrão para escrever, revisar e refatorar código Python (PEP 8, PEP 257, type hints, Ruff, Mypy), respeitando a versão de Python de cada projeto. Use ao criar ou editar arquivos .py, ao pedir revisão, padronização ou organização de código Python e ao configurar lint no pyproject.toml. Não use para só explicar um código nem para desenhar o fluxo (isso é a skill visualizar).
---

# Padrão de código Python

## Antes de tudo

1. O `CLAUDE.md` e a configuração de lint do projeto vencem este padrão. Se o projeto usa outro limite de linha, outro estilo de docstring ou outra ferramenta, siga o projeto.
2. Padronizar não muda comportamento. Bug encontrado no caminho é relatado à parte e corrigido em outro commit.
3. O padrão vale por inteiro em código novo. Em código que já existe, aplique só no que a tarefa tocou. Refatorar um arquivo ou repositório inteiro só a pedido (ver "Código que já existe").
4. Não troque nome que alguém de fora usa: função importada por outro arquivo, chave de JSON, argumento de linha de comando, coluna de banco.

## 1. Versão do Python

Procure nesta ordem e pare no primeiro que achar:

1. `.python-version`
2. `requires-python` no `pyproject.toml`, ou `python_requires` no `setup.cfg`
3. CI, `Dockerfile`, `runtime.txt`, `.tool-versions`
4. o `pyvenv.cfg` do venv do projeto
5. nada disso: rode `py --version`, use esse número e diga que foi uma suposição

Se as fontes discordam (CI em 3.12, venv em 3.14), vale a mais antiga, e avise. Use só o que essa versão aceita:

| A partir de | Disponível |
|---|---|
| 3.9 | `list[str]`, `dict[str, int]` no lugar de `typing.List` e `typing.Dict` |
| 3.10 | `int \| None`; `match` quando ficar mais legível que `if` |
| 3.11 | `typing.Self`, `ExceptionGroup`, `tomllib` |
| 3.12 | `def f[T](x: T) -> T` e a instrução `type` para apelidos |
| 3.13 | `typing.TypeIs`, `typing.ReadOnly`, `warnings.deprecated()`, padrão em parâmetro de tipo |
| 3.14 | anotações avaliadas só quando usadas, t-strings, `except A, B:` sem parênteses (só sem `as`), aviso para `return`, `break` e `continue` dentro de `finally`, `compression.zstd` |

Projeto que ainda roda antes do 3.14 continua precisando de aspas ou de `from __future__ import annotations` para referência adiantada.

## 2. Estilo e organização

- PEP 8 e PEP 257.
- Imports em três grupos separados por linha em branco: biblioteca padrão, terceiros, módulos do projeto.
- `snake_case` para funções, variáveis e módulos, `PascalCase` para classes, `UPPER_CASE` para constantes.
- Função com uma responsabilidade, retorno antecipado em vez de `if` aninhado.
- Exceção específica. Nunca `except:` sem tipo nem `except Exception: pass`.
- `pathlib` para caminho e `encoding="utf-8"` em todo arquivo de texto: no Windows, o padrão estraga os acentos.

## 3. Tipos, docstrings e comentários

- Tipos em todos os parâmetros e retornos do código novo ou tocado.
- Docstring em módulo, classe e função pública, no estilo Google, a menos que o projeto use outro. Escreva no idioma que o projeto já usa.
- Docstring que só repete o nome da função não entra: diga o que volta, o que pode dar errado e o que muda no disco ou na rede.
- Comentário explica por quê. O que o código faz, o código mostra.

## 4. Lint, formato e tipos

- Ruff faz o lint, ordena os imports e formata (`ruff format`, 88 colunas). Não precisa de Black junto.
- Mypy confere os tipos.
- Ferramenta que não está instalada: diga que o arquivo não foi conferido por ela e mostre o comando (`uv tool install ruff`, `uv tool install mypy`). Nunca escreva que passou.
- Instalar, ou acrescentar dependência ao projeto, só com o ok da usuária.

Para projeto novo, ou quando pedirem, ponha no `pyproject.toml` (com a versão detectada no lugar de 3.12):

```toml
[tool.ruff]
target-version = "py312"
line-length = 88

[tool.ruff.lint]
select = ["E", "F", "W", "I", "UP", "B", "SIM"]

[tool.mypy]
python_version = "3.12"
warn_unused_ignores = true
warn_redundant_casts = true
check_untyped_defs = true
```

Projeto novo pode ligar `strict = true`. Em código antigo sem tipos, o modo estrito devolve erros demais para servir de guia: comece sem ele e aperte módulo por módulo.

## Código que já existe

Um repositório por vez, numa branch própria:

1. Rode o que prova que o programa funciona hoje (teste, `--help`, uma execução de exemplo) e guarde a saída. Se não houver nada assim, crie essa prova antes ou avise que a mudança não tem como ser conferida.
2. Formatação num commit sozinho (`ruff format`), sem mudança de lógica.
3. Correções de lint que o Ruff faz sozinho (`ruff check --fix`), em outro commit.
4. Tipos e docstrings aos poucos, começando pelo que mais muda.
5. Rode de novo a prova do passo 1 e compare.

Não entram: material de curso, código de terceiros, `vendor/`, arquivo gerado, pasta arquivada e worktrees. Script com caminho absoluto, tarefa agendada ou venv que dependem do nome do arquivo não podem ser movidos nem renomeados.

## Resposta

Ao revisar:

1. **Versão:** qual e de onde veio.
2. **Diagnóstico:** por categoria (estilo, tipos, organização, lint e compatibilidade), com arquivo e linha.
3. **Código:** no Claude Code, edite os arquivos e resuma o que mudou; não despeje o arquivo inteiro na conversa. Fora dele, entregue o código completo.
4. **Conferência:** o que foi rodado, o resultado e o que ficou sem conferir.

Pedido só de revisão não edita nada.
