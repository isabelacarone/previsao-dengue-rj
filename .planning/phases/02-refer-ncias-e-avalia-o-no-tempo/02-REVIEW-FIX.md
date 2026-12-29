---
phase: 02-refer-ncias-e-avalia-o-no-tempo
fixed_at: 2026-12-29T23:59:00Z
review_path: .planning/phases/02-refer-ncias-e-avalia-o-no-tempo/02-REVIEW.md
iteration: 1
findings_in_scope: 10
fixed: 10
skipped: 0
status: all_fixed
---

# Fase 2: correções da revisão de código

No escopo, aprovado pela usuária: CR-01, CR-02, WR-01 a WR-07 e IN-01. IN-02 a IN-05 ficaram como estavam.
Cada correção teve um teste que falhava antes. As regras novas (CR-02, WR-02, WR-03, WR-04) são de lógica e pedem conferência humana.

## Corrigidos

| Achado | Commit | O que mudou |
|---|---|---|
| CR-01 | `8357a4c` | O `.json` é publicado antes e o CSV por último, os dois por arquivo temporário com `fsync`. Trava do sistema (`prever.lock`), que cai com o processo. CSV existente e o `.json` dele não são tocados; `.json` sem CSV é substituído. `--conferir` e `tempo-real` apontam `.json` ilegível no próprio arquivo e seguem. |
| CR-02 | `e4a239a` | A cópia do dia é recusada (saída 3, com tentativa registrada, também no `--ensaio`) se um município perdeu semanas acabadas que a cópia completa anterior tinha, ou se a última semana presente está a mais de 2 semanas do sábado de referência. Semana fora da janela da cópia nova não conta como perda. |
| WR-01 | `97ae76d`, `4c6caf4` | Manifesto de casos gravado por temporário e `os.replace`. Manifesto ilegível de cópia ou de clima deixa a pasta de fora, com aviso. O do histórico congelado continua sendo erro. |
| WR-02 | `033c697` | Coleta que falha no fechamento é rejeitada: os arquivos ficam, `plano.json` vira `plano.rejeitado.json`, saída 6, e a execução seguinte abre outra pasta. Falha de rede e tempo esgotado continuam retomáveis. |
| WR-04 | `033c697` | O fechamento recusa município sem linhas ou com menos semanas, no período comum, que na coleta completa anterior. |
| WR-03 | `2220d38` | A versão continua sendo o maior `baixado_em`; o corte passa a sair do menor. |
| WR-05 | `d2ab93c` | Falha do git ou árvore suja registra a tentativa (fora do ensaio) e sai com 5. |
| WR-06 | `7ac3585` | `municipios_rj.csv` entrou em `VIGIADOS`. |
| WR-07 | `b6daaa9` | Previsões gravadas sem nenhuma cópia completa na pasta: saída 1 com mensagem. O relatório sempre diz quantas cópias achou e a mais recente. |
| IN-01 | `8211fb8` | Rodada sem todos os cenários e sementes do protocolo vai para pastas `-parcial` e diz isso no cabeçalho. |

## Conferência

- Suíte completa passou.
- Antes e depois, iguais: saída de `Referencias.prever` em datas passadas (inclusive uma com cópias reais), fontes lidas, chaves e valores de clima da coleta local, tabelas aprovadas do passado, saídas da retrospectiva e a base da fase 1. O WR-03 não muda a base com a coleta que existe hoje.
- A regra do CR-02 aceita a cópia real de 2026-12-29, e o `--ensaio` local com as cópias do backup saiu com 0.

## Para a instalação no servidor

- `baixar.py` e `baixar_clima.py` precisam ser trocados juntos: o segundo importa uma função nova do primeiro.
- O clone usado pela previsão precisa receber estes commits.
- Saída 3 por cópia recusada não se resolve sozinha às 18h: é preciso baixar uma cópia nova antes de rodar a previsão de novo.
- Saída 6 no clima: a pasta foi rejeitada e a próxima execução baixa tudo de novo.

## Instalação

Instalado no servidor em 2026-12-29, com cópia datada dos arquivos trocados. O ensaio da previsão pelo agendador saiu com 0, o que também exercitou no Linux a trava e o `fsync` da pasta. O agendamento da coleta de casos não mudou. A coleta de clima com o código novo ainda não pediu nenhuma página.

## Limites

- A suíte de testes só rodou no Windows.
- A cópia anterior do CR-02 é a completa mais recente, mesmo que tenha sido recusada. Se a fonte perder os mesmos dados em duas terças seguidas, a segunda só é barrada pela lacuna no fim da série.
- Uma cópia recusada continua na pasta e pode servir de dado para origens passadas em semanas seguintes.
- O WR-04 compara contagens. Se a fonte passar a trazer menos semanas de forma permanente, toda coleta será rejeitada até alguém intervir.

---

_Corrigido em: 2026-12-29_
_Fixer: Claude (gsd-code-fixer)_
_Iteração: 1_
