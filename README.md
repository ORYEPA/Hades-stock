# stocks_follow

MVP backend para seguimiento de portafolio de acciones con FastAPI.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# editar .env y configurar FINNHUB_API_KEY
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
- `GET /holdings`
- `DELETE /holdings/{symbol}`
- `POST /refresh`
- `GET /dashboard`
- `GET /history/{symbol}?days=30` (market data, not holdings)
- `GET /symbols/search?q=AAPL`
- `GET /insights/{symbol}?news_days=7`
