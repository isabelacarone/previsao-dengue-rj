# Previsão de dengue no Rio de Janeiro

Projeto de machine learning para prever os casos semanais de dengue por município do estado do Rio de Janeiro, de 1 a 4 semanas à frente, com intervalo de incerteza.

**Etapa atual: sonda de dados. Nenhum modelo foi treinado ainda.**

> Este projeto não é alerta oficial. Para decisões de saúde, consulte a vigilância do seu município e o [InfoDengue](https://info.dengue.mat.br/).

## O que a sonda respondeu

Baixei casos de dengue e chikungunya e dados de clima de três municípios, escolhidos por porte e região antes de olhar as séries. O período tem 104 semanas, de 29/12/2024 a 26/12/2026. O download é de 28/12/2026.

| Município | População | Dengue: semanas zeradas | Dengue: casos | Chikungunya: semanas zeradas | Chikungunya: casos |
|---|---|---|---|---|---|
| Rio de Janeiro | 6.625.849 | 0 de 103 | 50.464 | 0 de 103 | 6.453 |
| Volta Redonda | 270.543 | 0 de 103 | 1.232 | 92 de 103 (89,3%) | 14 |
| Natividade | 14.938 | 59 de 103 (57,3%) | 263 | 100 de 103 (97,1%) | 7 |

- Nos casos, só falta a última semana, que ainda não tinha sido publicada.
- No clima, há 723 dos 728 dias em cada município. Faltam os cinco últimos, e nenhum valor veio vazio.

A dengue segue. A chikungunya fica de fora por enquanto, porque tem semanas zeradas demais em dois dos três municípios.

## Limitações

- A API do InfoDengue devolve só a versão atual de cada semana, e os números são revisados por meses. Testar o modelo com o que se sabia na época depende de guardar cópias semanais daqui para a frente.
- As semanas mais recentes vêm incompletas por atraso de notificação.
- Um zero pode ser semana sem casos ou semana sem notificação. A API não diferencia.
- Três municípios não representam os 92 do estado.
- O clima vem de reanálise (ERA5-Land): é a média de uma área, e não a medida de uma estação.

## Como rodar

Precisa de Python 3 e de mais nada: os scripts usam só a biblioteca padrão. O clima exige uma chave gratuita do [Mosqlimate](https://mosqlimate.org/profile/auth), em um arquivo `.env` na raiz do projeto com a linha `MOSQLIMATE_API_KEY=sua-chave`. O Git ignora esse arquivo.

```bash
python baixar.py casos      # InfoDengue, não precisa de chave
python baixar.py clima      # Mosqlimate, leva alguns minutos por causa do limite de pedidos
python baixar.py semanal    # casos dos 92 municípios, uns 5 minutos
python medir_casos.py
python medir_clima.py
```

Cada download cria uma pasta nova em `dados/brutos/`, com data, hora e um manifesto com a URL e o hash dos arquivos. Nada é sobrescrito. Como as fontes revisam os números, um download novo pode dar resultados diferentes dos da tabela.

### Cópia semanal

O modo `semanal` guarda os casos do ano atual e dos dois anteriores como estavam no dia do download. A primeira cópia é de 28/12/2026 e as seguintes rodam toda terça, para que o modelo possa ser testado só com o que se sabia em cada data.

## Dados

- **Casos:** [InfoDengue](https://info.dengue.mat.br/), da Fiocruz e da FGV.
- **Lista de municípios:** API de localidades do IBGE.
- **Clima:** ERA5-Land, do Copernicus, pela API do [Mosqlimate](https://api.mosqlimate.org/docs/).

Os dados brutos não estão neste repositório porque ainda não confirmei se a licença permite republicar. Os scripts baixam tudo direto da fonte.

## Licença

O código está sob a licença [MIT](LICENSE). Ela não cobre os dados, que seguem os termos de cada fonte.
