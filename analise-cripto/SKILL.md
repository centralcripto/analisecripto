---
name: analise-cripto
description: Entrega a análise técnica completa de uma criptomoeda com a imagem do gráfico (candles, suportes, resistências, médias, volume, RSI, MACD) e o veredito de tendência. Use sempre que o usuário digitar barra e o nome ou a sigla de uma moeda (/bitcoin, /btc, /ethereum, /solana, /xrp, /pepe ou qualquer outra), digitar /analise-cripto, pedir para analisar uma moeda ou o gráfico dela, ou perguntar se uma moeda ou o mercado cripto está em alta ou em baixa. Tem prioridade sobre day-trade-cripto nesses pedidos.
---

# Análise cripto com gráfico

O usuário digita `/bitcoin` (ou outra moeda) e recebe o gráfico ilustrado e a análise escrita, sem perguntas antes. Se ele digitar só `/analise-cripto` ou perguntar pelo mercado em geral, analise o Bitcoin. Se pedir várias moedas, rode uma por uma.

## 1. Gerar gráfico e números

Rode, a partir da pasta desta skill:

```bash
python3 scripts/analise.py bitcoin --saida /tmp/analise
```

Aceita nome ou sigla. O script busca candles públicos (Binance, com Gate, KuCoin e Kraken como reserva), confere o preço com o CoinGecko, salva o PNG e imprime um JSON com tudo que o texto precisa. Se faltar biblioteca: `pip install matplotlib pandas numpy --break-system-packages`.

Use os números do JSON como estão. Não estime nem complete de memória. Campos `n/d` aparecem em moedas novas, e o texto deve dizer que falta histórico.

Se vier `erro`, explique o motivo em uma frase. Moeda sem par nas corretoras (tokens só de DEX) não tem análise confiável por este caminho. Se o ambiente não tiver acesso às corretoras, diga que o gráfico não pôde ser gerado agora e faça a análise só com dados de busca na web, com as fontes citadas. Nunca desenhe um gráfico com dados inventados.

## 2. Buscar o contexto do dia

Na mesma rodada do script, faça de uma a três buscas na web:
- Notícia que explica o movimento recente da moeda.
- Fluxo dos ETFs à vista nos EUA, para moedas que têm ETF (BTC, ETH, SOL e outras).
- Eventos próximos que podem mexer no preço: juros do Fed, inflação, vencimento de opções, desbloqueio de tokens.

Cite as fontes. Se fonte e JSON divergirem em preço ou indicador, vale o JSON.

## 3. Entregar

Abra o PNG com Read para conferir se está legível. Depois envie com SendUserFile (`display: "render"`), para o gráfico aparecer na tela. Se essa ferramenta não existir, use a que exibir arquivos na sessão. O gráfico vem antes do texto.

Estrutura do texto, em português do Brasil:

1. **Veredito em negrito**, na primeira linha: tendência de alta, de baixa ou mista, e o que o curto prazo está fazendo. Inclua horário e preço.
2. **Tabela** Prazo | Tendência | O que mostra, com semanal, diário e 4 horas.
3. **Sinais de baixa** e **Sinais de recuperação** (ou de alta), em tópicos curtos com o número e o que ele quer dizer. Cubra RSI, MACD, médias, ADX, volume, sentimento e, quando houver, ETFs e funding.
4. **Níveis do gráfico**: R1 a R3 e S1 a S3, com os mesmos rótulos e preços da imagem. Diga qual fechamento diário mudaria a leitura e qual confirmaria a tendência.
5. **O que pode mexer no preço**: eventos próximos e o ATR, em dólar e em porcentagem.
6. Uma frase final dizendo que é leitura técnica informativa, não recomendação de compra ou venda.

## Como interpretar

- A tendência principal vem do semanal e do diário. O 4 horas mostra só o curto prazo: alta no 4 horas dentro de baixa no diário é recuperação, ainda sem reversão.
- `placar` soma preço contra as médias de 50 e 200, inclinação da média de 50, histograma do MACD e DI+ contra DI-.
- ADX acima de 25 indica tendência forte em qualquer direção. Abaixo de 20, mercado lateral.
- RSI abaixo de 30 é sobrevendido e acima de 70 é sobrecomprado. Em tendência forte ele pode ficar no extremo por semanas, portanto sozinho não confirma virada.
- `histograma_macd` positivo com MACD abaixo de zero é perda de força da queda.
- Compare volume pelo último dia fechado, porque o dia atual está incompleto. Médias de 20 e 30 dias ficam distorcidas por um único dia de pânico: avise quando isso acontecer.
- `toques` é quantas vezes o preço virou perto do nível. Quanto mais toques, mais relevante.
- Medo e ganância mede o mercado cripto inteiro, não a moeda analisada.

## Limites e estilo

- Somente análise com dados públicos. Não envie ordens nem peça chaves ou senhas. Não diga ao usuário para comprar ou vender: mostre cenários e níveis.
- Seja franco quando os sinais forem contraditórios, e não force um veredito.
- Não use travessão nem meia-risca. Não use ponto e vírgula para ligar orações. Evite rótulos de aviso repetidos com dois-pontos.
