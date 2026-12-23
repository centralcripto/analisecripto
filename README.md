# Análise cripto

Skill para o Claude que entrega a análise técnica de uma criptomoeda com a imagem do gráfico: candles, resistências, suportes, médias, Bollinger, volume, RSI e MACD.

## Como usar

Com a skill adicionada ao Claude, digite `/analise-cripto bitcoin`. Também funciona pedir `/bitcoin`, `/ethereum`, `/solana` ou a sigla da moeda.

## Instalação

Baixe o arquivo `analise-cripto.skill` e envie na área de skills do Claude.

## Rodar só o script

```bash
pip install matplotlib pandas numpy
python3 analise-cripto/scripts/analise.py bitcoin --saida graficos
```

O script salva o gráfico em PNG e imprime os indicadores em JSON.

## Dados

Usa somente dados públicos, sem chave de API: Binance, Gate, KuCoin e Kraken (candles), CoinGecko (conferência de preço) e Alternative.me (medo e ganância).

Leitura técnica informativa. Não é recomendação de compra ou venda.
