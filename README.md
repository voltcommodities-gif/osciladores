# Screening de Osciladores (RSI · Estocástico · MACD)

Ferramenta de **estudo** que baixa 10 anos de dados de ações, calcula três
osciladores clássicos, detecta sinais de compra, faz um backtest simples de cada
estratégia e publica tudo num **painel web** (GitHub Pages) — um painel por ação,
com abas por oscilador e tema claro/escuro.

> ⚠️ **Aviso:** é uma ferramenta de estudo, **não** é recomendação de
> investimento. Rentabilidade passada não garante retorno futuro.

---

## O que ele calcula

Indicadores (em pandas puro, sem TA-Lib):

- **RSI (14)** — método de Wilder (suavização exponencial)
- **Estocástico lento** — %K (14,3) e %D (3)
- **MACD (12, 26, 9)** — linha MACD, linha de sinal e histograma
- **SMA 200** — usada como filtro de tendência

Seis sinais de **compra**:

| # | Estratégia | Regra de entrada |
|---|------------|------------------|
| 1 | `rsi_basic`   | RSI cruza **para cima** de 30 |
| 2 | `rsi_trend`   | idem **e** preço > SMA200 |
| 3 | `stoch_basic` | %K cruza acima de %D, ambos < 20 |
| 4 | `stoch_trend` | idem **e** preço > SMA200 |
| 5 | `macd_signal` | MACD cruza acima da linha de sinal |
| 6 | `macd_zero`   | MACD cruza acima da linha zero |

Backtest por estratégia (sem sobreposição de trades):

- **Entrada:** no fechamento do dia do sinal.
- **Saída** (o que vier primeiro): RSI > 70 (estrat. 1–2), %K > 80 (3–4), MACD
  cruzar abaixo do sinal (5–6), **stop-loss de 8%**, ou fim dos dados.
- **Métricas:** nº de trades, taxa de acerto, retorno médio/trade, retorno total
  acumulado, drawdown máximo e o **buy & hold** do mesmo período para comparação.

Sem look-ahead: todo sinal em T usa apenas dados até T (há teste automatizado que
verifica isso por invariância à truncagem da série).

> **Painel publicado:** o site foca na estratégia **#2 — RSI + filtro de
> tendência** (só compra com o preço acima da SMA200) e a compara com o buy & hold
> por **retorno**, **Índice Sharpe** (retorno por unidade de risco) e uma curva de
> **"mesmo risco"** (a estratégia alavancada para ter a mesma volatilidade do
> buy & hold). As demais estratégias seguem calculadas no pipeline.

---

## Estrutura

```
osciladores-screening/
├── pipeline/            # código Python
│   ├── data.py          # download + cache (yfinance -> parquet)
│   ├── indicators.py    # RSI, estocástico, MACD, SMA
│   ├── signals.py       # os 6 sinais de compra
│   ├── backtest.py      # backtest + métricas + buy&hold
│   ├── main.py          # orquestra e exporta os JSONs
│   └── tests/           # pytest (anti-look-ahead + sanidade)
├── templates/
│   └── painel.template.html  # template do painel (com placeholder __DATA__)
├── docs/                # site publicado (GitHub Pages, pasta /docs)
│   └── index.html       # painel único autocontido (dados embutidos), gerado
├── tickers.txt          # lista de ativos (um por linha)
└── requirements.txt
```

---

## Instalação

```bash
python3 -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Rodar o pipeline (atualizar os dados)

```bash
python pipeline/main.py
```

Isso baixa os dados (cacheados em `cache/`), calcula tudo e **regrava
`docs/index.html`** — um painel único autocontido, com os dados embutidos
(sem depender de arquivos externos nem de CDN). Opções úteis:

```bash
python pipeline/main.py --no-cache          # ignora o cache e rebaixa
python pipeline/main.py --start 2015-01-01 --end 2025-01-01
```

Rodar os testes:

```bash
python -m pytest pipeline/tests -q
```

## Ver o site localmente

Como o painel é um arquivo único autocontido, basta abrir `docs/index.html`
direto no navegador (duplo clique). Se preferir servir por HTTP:

```bash
cd docs && python -m http.server 8000
# abra http://localhost:8000
```

---

## Publicar no GitHub Pages

1. Suba o repositório para o GitHub (branch `main`).
2. Em **Settings → Pages**, escolha **Source: Deploy from a branch**,
   **Branch: `main`**, **Folder: `/docs`** e salve.
3. Em ~1 minuto o site fica no ar em
   `https://<usuário>.github.io/<repositório>/`.

Sempre que rodar o pipeline de novo, faça `git commit` dos `docs/data/*.json`
atualizados e `git push` — o Pages republica sozinho.

---

## Adicionar novos tickers

Edite `tickers.txt` (um por linha; use o sufixo `.SA` para papéis da B3, ex.:
`PETR4.SA`). Depois rode o pipeline de novo:

```bash
python pipeline/main.py
```

Tickers inexistentes ou sem histórico suficiente são ignorados com um aviso no log.
