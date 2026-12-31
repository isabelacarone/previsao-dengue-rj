# Phase 4: Resultados, limitações e reprodução - Context

**Gathered:** 2026-12-31, com o lote da fase 3 ainda rodando
**Status:** Ready for planning

<domain>
## Phase Boundary

Juntar o que as fases 2 e 3 mediram em tabelas finais, gráficos, um comando que refaz tudo e um README curto (RES-01 a RES-06). Nenhum modelo novo e nenhuma melhoria de modelo.

As decisões abaixo foram tomadas pela usuária antes de ela ou o Claude verem qualquer nota dos modelos. A data do commit deste arquivo é a da máquina local.

**Autorização:** push e publicação não estão incluídos.

</domain>

<decisions>
## Implementation Decisions

### Resposta principal (RES-01)
- **D-01:** Em cada horizonte, o texto diz que o modelo escolhido "ganhou" só se o WIS em log dele for menor que o da melhor referência nas três temporadas, no cenário central. Em uma ou duas, "inconclusivo". Em nenhuma, "não ganhou". É a régua de D-07 da fase 3.
- **D-02:** A melhor referência é a de menor erro em cada temporada e horizonte, escolhida depois de ver o erro. É o adversário mais difícil, e o texto explica isso.

### Publicação (RES-05 e RES-06)
- **D-03:** O README do Git traz método e limitações e diz que os resultados aguardam a licença. A versão com números fica fora do Git, na cópia local.

### Refazer tudo (RES-03)
- **D-04:** O comando completo parte dos dados já baixados e confere os hashes. Há também um modo rápido, de minutos, com dados sintéticos. O README avisa que o completo leva quase um dia e que um download novo pode dar números diferentes, porque as fontes revisam o passado.

### Gráficos
- **D-05:** São dois: o erro do modelo contra as referências por horizonte, e um exemplo de previsão com intervalo. O exemplo é a capital em 2023-24, fixado aqui para não ser escolhido pela aparência.

### Municípios (RES-02)
- **D-06:** A tabela dos 92 fica num arquivo à parte. O README traz só as faixas de população e de semanas zeradas, incluindo onde o modelo vai mal. As faixas são as de `protocolo.toml`, congeladas na fase 2.

### Vale das fases anteriores
- Teste real separado do passado, com o número de semanas avaliadas, mesmo que seja zero, e o aviso de que o passado pode sair otimista (RES-04). A primeira nota do teste real só é possível a partir de 2027-03-23.
- O primeiro resultado vale (D-08 da fase 3). Arquivo vigiado não muda para esta fase.
- WIS em casos aparece ao lado do WIS em log, com e sem a capital.

### Claude's Discretion
- Biblioteca e formato dos gráficos, nomes de arquivos e de comandos, horizonte e cenário do gráfico de exemplo (fixar no plano, antes de abrir os resultados).

</decisions>

<canonical_refs>
## Canonical References

- `.planning/PROJECT.md`, `.planning/REQUIREMENTS.md` (RES-01 a RES-06) e `.planning/ROADMAP.md`, Phase 4
- `protocolo.toml` e `modelos.toml`: regras congeladas
- `.planning/phases/03-modelos-com-intervalo-de-incerteza/03-CONTEXT.md` e os SUMMARYs 03-03, 03-04 e 03-06
- `.planning/phases/02-refer-ncias-e-avalia-o-no-tempo/02-CONTEXT.md` e `02-HUMAN-UAT.md`
- `.planning/phases/01-base-nica/01-LICENCA.md`: situação da licença

</canonical_refs>

<deferred>
## Deferred Ideas

- Publicar dados e resultados: passo separado, com licença confirmada e pedido da usuária.

</deferred>

---

*Phase: 4-Resultados, limitações e reprodução*
