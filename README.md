# stocks_follow

MVP backend para seguimiento de portafolio de acciones con FastAPI.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# editar .env y configurar FINNHUB_API_KEY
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
- `POST /refresh`
  - responde `{"updated": [...], "errors": [...]}`; errores por símbolo no abortan todo el refresh
  - además guarda snapshot diario de valor por inversión para performance histórico
- `GET /dashboard`
  - incluye totales convertidos a MXN y USD (`usd_mxn_rate`, `value_usd_in_mxn`, `value_mxn_in_usd`, `total_portfolio_mxn`, `total_portfolio_usd`)
  - reporta origen de FX en `fx_rate_source` (`live` o `unavailable`) y error en `fx_error` cuando aplica
- `GET /performance?days=90`
  - serie diaria agregada de `market_value`, `invested_amount` y `gain_loss`
- `GET /dividends/calendar?days_ahead=365`
  - calendario de dividendos por símbolo y `estimated_amount` aproximado según títulos en portafolio
- `GET /history/{symbol}?days=30` (market data, not holdings)
- `GET /symbols/search?q=AAPL`
- `GET /insights/{symbol}?news_days=7`
