# stocks_follow

MVP backend para seguimiento de portafolio de acciones con FastAPI.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# editar .env y configurar FMP_API_KEY
# opcional: USD_MXN_FALLBACK_RATE=17.20 para forzar tipo de cambio
uvicorn app.main:app --reload
```

## Dashboard (Python / Streamlit)

En otra terminal, con el mismo entorno virtual activo:

```bash
streamlit run streamlit_app.py
```

Opcional: si tu API corre en otra URL, exporta `API_BASE_URL`:

```bash
export API_BASE_URL=http://127.0.0.1:8000
streamlit run streamlit_app.py
```

## Endpoints

- `POST /holdings`
  - body soporta `currency`: `USD` o `MXN`
  - body soporta `invested_amount` (monto invertido); si `shares` es 0 y `avg_cost > 0`, se infieren títulos desde `invested_amount / avg_cost`
- `GET /holdings`
- `DELETE /holdings/{symbol}`
- `POST /trades`
  - registra operaciones con fecha (`BUY`/`SELL`) y valida sobreventa con FIFO
  - body principal: `symbol`, `side`, `trade_date`, `quantity`, `price`, `currency`, `fees`, `notes`
  - dispara backfill automático de series históricas desde `trade_date` hasta hoy
- `GET /trades?symbol=AAPL&side=BUY&from=2026-01-01&to=2026-12-31`
  - lista operaciones con filtros opcionales
- `POST /refresh`
  - responde `{"updated": [...], "errors": [...]}`; errores por símbolo no abortan todo el refresh
  - además sincroniza serie histórica diaria de portafolio para el día actual
- `GET /dashboard`
  - incluye totales convertidos a MXN y USD (`usd_mxn_rate`, `value_usd_in_mxn`, `value_mxn_in_usd`, `total_portfolio_mxn`, `total_portfolio_usd`)
  - reporta origen de FX en `fx_rate_source` (`live` o `unavailable`) y error en `fx_error` cuando aplica
- `GET /performance?days=90`
  - endpoint legado para serie agregada; usa `PortfolioTimeSeries` cuando está disponible
- `GET /performance/portfolio?resolution=day|month|year`
  - serie de inversión total (`market_value`, `invested_cost_fifo`, `gain_loss`, `pnl_state`)
  - `resolution` cambia granularidad de agregación (día, mes, año)
- `GET /performance/symbol/{symbol}?resolution=day|month|year`
  - misma estructura de serie, pero por símbolo
- `GET /dividends/calendar?days_ahead=365`
  - calendario de dividendos por símbolo y `estimated_amount` aproximado según títulos en portafolio
- `GET /history/{symbol}?days=30` (market data, not holdings)
- `GET /symbols/search?q=AAPL`
- `GET /insights/{symbol}?news_days=7`
