# Previsão de dengue no Rio de Janeiro

Este projeto prevê os casos semanais de dengue em cada um dos 92 municípios do estado do Rio, de 1 a 4 semanas à frente, com intervalo de incerteza.

> Isto não é alerta oficial. Para decisões de saúde, consulte a vigilância do seu município e o [InfoDengue](https://info.dengue.mat.br/).

## Resultado

<!-- resultados:inicio -->
A avaliação, com os números, fica só na minha cópia local. Eles esperam a confirmação de que a licença dos dados permite publicar.
<!-- resultados:fim -->

## Método

O alvo são os casos notificados por semana epidemiológica em cada município. A previsão é datada de uma terça e só usa semanas já encerradas. O horizonte conta a partir da última delas, então o primeiro é a semana em andamento.

As notificações chegam com atraso, e a fonte dos casos só entrega a versão atual de cada semana. Para o passado, simulei o que se sabia em cada data: os casos das semanas recentes são reduzidos à fração que já teria chegado, segundo uma curva de atraso sorteada em torno de três cenários (central, rápido e lento). A resposta principal usa o central.

Os modelos competem com três referências simples: repetir a última semana vista, repetir a mesma semana do ano anterior e a média histórica daquela semana. São dois modelos, um LightGBM treinado com todos os municípios juntos e um AutoARIMA por município. Para cada temporada (da semana 41 de um ano à 40 do seguinte), o modelo e a configuração dele, com ou sem clima e com ou sem correção do atraso, são escolhidos nas três temporadas anteriores e só com o que se sabia na primeira data de previsão. Os intervalos são ajustados pelos erros passados, o que não garante a cobertura.

O erro é o WIS (weighted interval score), nota que cobra ao mesmo tempo o intervalo largo e o valor que cai fora dele; quanto menor, melhor. Ele é calculado sobre log(casos + 1), para os municípios grandes não dominarem a conta.

A avaliação cobre as temporadas 2023-24, 2024-25 e 2025-26, e a resposta sai separada por horizonte:

- "ganhou": o modelo errou menos que a melhor referência nas três temporadas;
- "inconclusivo": errou menos em uma ou duas;
- "não ganhou": em nenhuma.

A melhor referência é a de menor erro em cada temporada e horizonte, escolhida depois de ver o erro. É o adversário mais difícil.

As regras foram congeladas antes do primeiro cálculo de erro: `protocolo.toml` no commit `3cd9674` e `modelos.toml` no `1785d04`. As datas desses commits são as do relógio da minha máquina.

## Limitações

- O atraso é premissa, não medida. As curvas vêm de estudos só da cidade do Rio. No cenário central, a correção do atraso usa a mesma curva da simulação, então o ganho dela ali é otimista.
- Por causa dessa simulação, o resultado no passado pode sair melhor do que seria na prática.
- O teste real, com previsões gravadas antes de se saber o resultado, começa em 2027-01-05 e só dá a primeira nota a partir de 2027-03-23.
- O clima antigo só existe na versão de hoje.
- A escolha dos modelos usou temporadas de anos de pandemia.
- Três temporadas de avaliação são poucas.
- Uma semana com zero casos pode ser falta de notificação. A fonte não diferencia.
- O alvo são casos notificados, e não os prováveis. A distância entre os dois cresce nos anos recentes.
- O LightGBM tem dificuldade com surtos maiores que os que já viu.

## Como refazer

Precisa de Git e do [uv](https://docs.astral.sh/uv/). No Linux, o LightGBM também pede a biblioteca `libgomp`.

```bash
uv run --locked --group modelos python refazer.py rapido
```

O modo rápido usa dados inventados de três municípios e regras reduzidas. Ele roda o caminho inteiro duas vezes, num clone temporário, e compara as saídas. Serve para conferir o código sem baixar nada; os números não dizem nada sobre a dengue. Com `--processos 2`, levou cerca de 7 minutos num notebook que rodava outro cálculo junto.

```bash
uv run --locked --group modelos python refazer.py completo
```

O modo completo leva quase um dia. Ele parte dos dados já baixados, confere os hashes, refaz tudo em `dados/refeito/` e diz quais saídas saíram iguais às que já existiam. O modo completo ainda não foi rodado de novo sobre os dados reais, então não está comprovado que ele chega aos mesmos números.

Os dados não estão no repositório. Para baixar:

```bash
python baixar.py historico   # casos, pelo InfoDengue
python baixar.py populacao   # população, pelo IBGE
python baixar_clima.py       # clima; pede uma chave do Mosqlimate
```

A chave é gratuita, sai em [mosqlimate.org](https://mosqlimate.org/profile/auth) e vai num arquivo `.env` na raiz, na linha `MOSQLIMATE_API_KEY=sua-chave`. O Git ignora esse arquivo. Se o clima parar no meio, rode o mesmo comando de novo.

Um download novo pode dar números diferentes, porque as fontes revisam o passado. Quem baixar de novo precisa pôr o nome da própria pasta do histórico em `historico`, no `protocolo.toml`, e commitar.

## Dados e licença

Os casos vêm do [InfoDengue](https://info.dengue.mat.br/), da Fiocruz e da FGV. A população e a lista de municípios vêm do IBGE. O clima é de reanálise do Copernicus, pela API do [Mosqlimate](https://api.mosqlimate.org/docs/), e representa a média de uma área, não a medida de uma estação.

Os dados brutos não estão aqui porque ainda não confirmei se a licença permite republicar. O código está sob a licença [MIT](LICENSE), que não cobre os dados.
