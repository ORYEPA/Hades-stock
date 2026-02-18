# Refresh Secuencial con Trazabilidad de Fallas (Diseño)

**Fecha:** 2026-02-18  
**Estado:** Aprobado por usuario (enfoque hibrido)

## 1. Problema y causa raiz

El timeout de `Refrescar precios ahora` no se debe a una consulta SQL en bulk.  
La causa real es:

- El frontend hace un solo `POST /refresh` con timeout de 20s (`streamlit_app.py`).
- El backend recorre holdings de forma secuencial y cada simbolo puede disparar varias consultas externas.
- Si la suma de latencias supera 20s, Streamlit corta la llamada aunque backend siga trabajando.

Adicionalmente, el error actual no separa claramente en que consulta exacta fallo (`fmp_quote`, `fmp_history`, `yahoo_quote`).

## 2. Objetivo

- Evitar timeout del boton de refresh en UI.
- Ejecutar refresco por simbolo (uno por uno) desde frontend.
- Reportar explicitamente que consulta fallo en cada simbolo.
- Mantener compatibilidad con el flujo batch existente para scheduler/uso interno.

## 3. Enfoque elegido

Se implementa un enfoque hibrido:

- Backend:
  - Crear una operacion atomica `refresh_symbol(...)` que refresca un solo simbolo.
  - Exponer `POST /refresh/symbol/{symbol}` para ejecucion individual.
  - Mantener `POST /refresh` (batch) pero reutilizando `refresh_symbol(...)` internamente.
- Frontend (Streamlit):
  - Cambiar el boton de refresh para iterar holdings y llamar al endpoint por simbolo.
  - Mostrar progreso incremental y resumen final.

## 4. Contrato de datos (respuesta por simbolo)

`POST /refresh/symbol/{symbol}` regresara:

```json
{
  "symbol": "VOO",
  "status": "updated",
  "asof": "2026-02-18",
  "price": 551.23,
  "source": "yahoo_quote",
  "attempts": [
    {"step": "fmp_quote", "ok": false, "error": "402 Payment Required ..."},
    {"step": "fmp_history", "ok": false, "error": "402 Payment Required ..."},
    {"step": "yahoo_quote", "ok": true}
  ]
}
```

En caso de error:

```json
{
  "symbol": "XXX",
  "status": "error",
  "asof": "2026-02-18",
  "attempts": [...],
  "error": "Unable to fetch price for XXX ..."
}
```

## 5. Flujo tecnico

1. Frontend obtiene holdings actuales.
2. Frontend llama `POST /refresh/symbol/{symbol}` por cada simbolo.
3. Backend:
   - Resuelve precio con trazas por consulta.
   - Actualiza `PriceSnapshot` y `InvestmentValueSnapshot` para ese simbolo.
   - Regresa resultado detallado (ok/error + attempts).
4. Frontend agrega resultados, muestra progreso y preview de errores reales por consulta.
5. Al final, backend recomputa series del dia (solo una vez en el flujo batch o al final de secuencial UI).

## 6. Cambios de componentes

- `app/prices.py`
  - Nuevo helper de resolucion de precio con trazabilidad de intentos.
- `app/main.py`
  - Nueva funcion `refresh_single_symbol(...)`.
  - Nuevo endpoint `POST /refresh/symbol/{symbol}`.
  - `run_refresh(...)` reutiliza logica de simbolo unico.
- `streamlit_app.py`
  - Refactor del boton refresh a loop secuencial por simbolo.
  - Barra de progreso y resumen de fallas por `step`.

## 7. Manejo de errores

- Errores por simbolo no abortan todo el proceso.
- Cada respuesta incluye `attempts` con `step`, `ok`, `error` para depuracion directa.
- Si falla todo, el mensaje final ya no sera solo "timed out"; se vera exactamente que consulta fallo y en cual simbolo.

## 8. Pruebas requeridas

- Unit tests en `tests/test_prices.py`:
  - trazas correctas cuando falla FMP y entra Yahoo.
- Unit tests en `tests/test_run_refresh.py`:
  - `run_refresh` sigue procesando cuando un simbolo falla.
  - valida estructura de errores con `attempts`.
- Tests de endpoint/servicio:
  - `POST /refresh/symbol/{symbol}` actualiza snapshots y retorna `source/attempts`.

## 9. Trade-offs

- Ventaja: UX estable, sin timeout global de 20s, y diagnostico detallado.
- Costo: mas requests HTTP desde UI (uno por simbolo), aceptable para numero actual de holdings.
- Se preserva endpoint batch para automatizaciones.

