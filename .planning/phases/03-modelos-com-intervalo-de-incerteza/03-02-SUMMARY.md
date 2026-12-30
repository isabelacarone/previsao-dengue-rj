---
phase: 03-modelos-com-intervalo-de-incerteza
plan: 02
subsystem: modelos
tags: [autoarima, statsforecast, calibracao, cqr, quantis, vazamento]

requires:
  - phase: 03-modelos-com-intervalo-de-incerteza (plano 01)
    provides: atributos.corrigir e curva_suposta, modelos.toml, dados sintéticos, LightGBM
  - phase: 02-refer-ncias-e-avalia-o-no-tempo
    provides: Arquivo, Referencias.observado e o limite de elegibilidade dos erros
provides:
  - AutoARIMA por município, com forma fixada numa data e reserva de passeio aleatório
  - calibração conforme dos intervalos só com erros maduros, com registro
affects: [03-03, 03-04, 03-05, 03-06]

tech-stack:
  added: []
  patterns:
    - "Falha do modelo nunca deixa município sem previsão: reserva com município e motivo, sem valor"
    - "A calibração devolve linhas novas; os quantis brutos ficam com o chamador"

key-files:
  created:
    - previsao/modelo_arima.py
    - previsao/calibrar.py
    - tests/test_calibrar.py
  modified:
    - tests/test_modelos.py
    - tests/test_vazamento_modelos.py
    - tests/sintetico.py

key-decisions:
  - "prever do AutoARIMA devolve (linhas, reservas); saída não finita também vai para a reserva"
  - "A janela de 52 semanas-alvo da calibração é uma só para todos os grupos"

requirements-completed: []  # MODEL-02, 04, 05 e 06 seguem abertos; ver "Requisitos"

duration: 30min
completed: 2026-12-30
---

# Fase 3 Plano 02: AutoARIMA por município e calibração dos intervalos

**O AutoARIMA sai no mesmo formato dos outros modelos, e uma função ajusta os intervalos dos dois só com erros que já se podiam conferir na data. Testado só com dado sintético: nenhum erro de modelo foi calculado com dado real.**

## Commits

1. **Task 1:** `26ad060` (feat), AutoARIMA com reserva
2. **Task 2:** `5dc4916` (feat), calibração dos intervalos

## Verificação

- Task 1: `test_modelos.py` e `test_vazamento_modelos.py`, 67 testes, nenhum pulado.
- Task 2: `test_calibrar.py` e `test_vazamento_modelos.py`, 68 testes, nenhum pulado; nenhum `.total(` em `calibrar.py`, `modelo_arima.py`, `atributos.py` e `modelo_lgbm.py`.
- Suíte inteira: 359 testes, nenhum pulado, em cerca de 6 min.
- Importar `prever`, `avaliar` e `referencias` não carrega numpy, pandas, lightgbm nem statsforecast.
- Os quatro arquivos das referências conferem com `dados/derivados/modelos/referencias-antes.sha256`.
- `protocolo.toml` e `uv.lock` sem mudança. `modelos.toml` continua sem commit e não precisou mudar.

## Requisitos

Nenhum foi marcado em REQUIREMENTS.md:

- **MODEL-02:** o modelo existe, mas ainda não entrou na comparação.
- **MODEL-04:** a função existe, mas ainda não está ligada às rodadas.
- **MODEL-05 e MODEL-06:** só a base. A comparação ainda não existe.

## Desvios do plano

1. **[Regra 3] `tests/sintetico.py` mudou, fora da lista do plano.** Os três campos de clima eram a mesma série, e o statsforecast recusa a matriz (`xreg is rank deficient`). Com isso, todo teste com clima exercitava só a reserva. Cada campo passou a ter um período; `temp_med` ficou como era.
2. **[Regra 2] Previsão não finita vai para a reserva.** O plano cobre exceção e forma sem dinâmica; um NaN sem exceção passaria para os quantis.
3. **Assinaturas.** `escolher_forma` e `prever` aceitam `dados_de_clima` (o `a.clima(t)` já montado), e `prever` devolve `(linhas, reservas)`.
4. **`round` antes do `ceil` no `k` da calibração,** para 270.00000000000003 não virar 271.
5. **TDD com um commit por tarefa.** Na Task 2 o RED foi rodado (erro de importação) e não virou commit. Na Task 1 o módulo foi escrito antes dos testes, porque foi preciso ensaiar a biblioteca primeiro; não houve RED. O controle com a reserva desligada falha como o plano pede.

## Escolhas onde o plano deixava margem

São minhas, entram no congelamento do plano 06 e podem mudar antes dele:

- `config` é um dict com `fourier`, `clima`, `tratamento` e `regras`.
- A fase dos termos de Fourier conta do calendário, e não do começo da série.
- O passeio aleatório usa a série inteira (sem cortar pelo clima) e ignora diferença que atravessa semana ausente.
- Calibração: com ajuste zero, o quantil fica exatamente como saiu. Faixas do nível: 0 (zero), 1 (até 10), 2 (acima de 10).

## Para o plano 03

- `modelo_arima.escolher_forma(a, geo, t_S, config, dados_de_clima=None)` devolve `{"modelo", "motivo"}`. `modelo_arima.prever(forma, a, geo, t, config, dados_de_clima=None)` devolve `(linhas, reservas)`; cada reserva é `{"geocodigo", "motivo"}`. A reserva vale também quando a causa é a forma escolhida, então aparece em toda data da temporada.
- As linhas do AutoARIMA não têm `nivel_recente`: `unidades.py` anexa, como o plano 03 prevê.
- `calibrar.calibrar(passadas, de_t, a, t, regras)`: `regras` é o `modelos.toml` inteiro. A função **não** filtra por modelo, configuração, cenário nem semente; quem chama só pode passar as linhas certas. Linha passada também precisa de `nivel_recente`.
- O registro é `{"data", "primeira", "ultima", "erros": {(h, faixa): n}}`. As chaves são tuplas (converter para gravar) e as datas são `None` sem erro elegível.
- Passar `dados_de_clima = a.clima(t)` uma vez por data: sem isso, cada município remonta o dicionário.
- As variáveis de 1 thread em `modelo_arima.py` só valem se ele for importado antes do NumPy. Definir `OMP_NUM_THREADS` e `OPENBLAS_NUM_THREADS` junto com `OMP_WAIT_POLICY`, antes de criar os processos.
- A suíte inteira já leva cerca de 6 min e vai crescer: rodar em segundo plano, porque pode passar do limite de 10 min do Bash.

## Problemas e pontos não conferidos

- O tempo do AutoARIMA com os 92 municípios e a série real (cerca do dobro das 420 semanas sintéticas) não foi medido. No sintético, cada escolha de forma levou de 0,4 a 2 s. O ensaio do plano 06 precisa medir, inclusive a montagem da série por `a.valor`.
- A forma com tendência (`drift`) foi ensaiada à mão, com e sem exógenas, e a atualização funcionou. Não há teste dela na suíte.
- Coluna de clima constante ou colinear também derruba o ajuste para a reserva. Se isso aparecer no ensaio com dado real, a lista de reservas vai mostrar `erro no ajuste (ValueError)`.

## Known Stubs

Nenhum.

## Configuração pela usuária

Nenhuma.

---
*Phase: 03-modelos-com-intervalo-de-incerteza*
*Completed: 2026-12-30*

## Self-Check: PASSED

Arquivos criados e commits 26ad060 e 5dc4916 conferidos.
