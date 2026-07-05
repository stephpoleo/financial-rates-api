# Claude Context for Financial Rates API

## Project Overview

Financial Rates API is a Python REST system that collects daily financial returns from Mexican CETES, SOFIPOs, and international ETFs. It stores data in PostgreSQL and exposes endpoints via FastAPI.

**Current Status**: Core implementation complete. API endpoints and collectors are functional.

## Tech Stack

- **Language**: Python 3.11+
- **Framework**: FastAPI 0.109
- **Database**: PostgreSQL 14+ with psycopg3 (native driver, not SQLAlchemy ORM)
- **Validation**: Pydantic v2
- **Scraping**: BeautifulSoup4 + lxml
- **Scheduling**: APScheduler (jobs diarios)
- **Reintentos**: tenacity (backoff exponencial en llamadas HTTP externas)
- **Logging**: loguru
- **Testing**: pytest + pytest-asyncio + pytest-cov

## Project Structure

```
financial-rates-api/
├── app/
│   ├── main.py              # FastAPI app with lifespan, CORS, routers, scheduler
│   ├── config.py            # Pydantic Settings (env vars)
│   ├── database.py          # psycopg3 connection pool
│   ├── scheduler.py         # APScheduler for daily collection jobs
│   ├── collectors/          # Data acquisition modules
│   │   ├── banxico_collector.py  # CETES + tipo de cambio (FIX) + inflación (UDI/INPC)
│   │   ├── sofipo_scraper.py     # SOFIPOs (scraping real de tasas.mx por plazo)
│   │   └── etf_collector.py      # ETFs from Alpha Vantage (25 ETFs)
│   ├── routers/             # FastAPI endpoints
│   │   ├── cetes.py         # /api/cetes/*
│   │   ├── sofipos.py       # /api/sofipos/*
│   │   ├── fondos.py        # /api/fondos/*
│   │   ├── indicadores.py   # /api/indicadores/* (tipo de cambio, inflación)
│   │   └── comparar.py      # /api/comparar
│   └── schemas/             # Pydantic models
│       ├── cetes.py
│       ├── sofipos.py
│       ├── fondos.py
│       └── indicadores.py
├── database/
│   └── schema.sql           # PostgreSQL DDL
├── tests/
│   ├── conftest.py          # Shared fixtures
│   └── unit/                # Unit tests
└── planes/                  # Implementation documentation
```

## Development Workflow

1. Run API server: `uvicorn app.main:app --reload`
2. Run collectors manually: `python -m app.collectors.<collector_name>`
3. Run tests: `pytest tests/ -v`
4. View API docs: http://localhost:8000/docs

## Key Implementation Details

### Database Access Pattern
Uses raw SQL with psycopg3 instead of ORM:

```python
with db.cursor() as cur:
    cur.execute("SELECT * FROM cetes WHERE plazo = %s", (28,))
    rows = cur.fetchall()
```

### Collector Pattern
Each collector has:
- `fetch_*()` - Get data from external source (con reintentos vía tenacity)
- `save_to_db()` - Insert/upsert to database
- `collect()` - Main entry point

`BanxicoCollector` además expone `collect_tipo_cambio()` y `collect_inflacion()`
(misma API de Banxico, series distintas). El scraper de SOFIPOs recorre las
páginas `/plazo/{30,91,182,365}` de tasas.mx, filtra solo tipo `SOFIPO`, y ante
fallo NO fabrica datos: omite el plazo y loguea error.

### Router Pattern
All routers use:
- `db: psycopg.Connection = Depends(get_db)` for DB injection
- Pydantic response_model for validation
- HTTPException for errors

## Scheduler (APScheduler)

The scheduler runs automatically when the API starts (if `ENABLE_SCHEDULER=true`).

**Daily Schedule (America/Mexico_City timezone):**
| Collector | Time | Description |
|-----------|------|-------------|
| ETFs | 07:00 | 25 ETFs from Alpha Vantage |
| CETES | 10:00 | Rates from Banxico SIE |
| Tipo de cambio | 10:05 | FIX USD/MXN (Banxico, job separado de CETES) |
| Inflación | 10:10 | UDI/INPC (Banxico, job separado de CETES) |
| SOFIPOs | 12:00 | SOFIPO rates (scraping tasas.mx) |

**ETFs Monitored (25 total):**
- Indices: SPY, QQQ, VOO, VTI, IWM, DIA
- Bonds: BND, TLT, AGG
- International: VEA, VWO, EWW, EFA
- Sectors: XLK, XLF, XLE, XLV, XLI
- Commodities: GLD, SLV, USO
- Popular: ARKK, VNQ, SCHD, JEPI

**Manual execution:**
```bash
# Run ETF collector manually
python -m app.collectors.etf_collector

# Check remaining API calls
python -c "from app.collectors.etf_collector import ETFCollector; print(ETFCollector().get_remaining_calls())"
```

## Important Notes

- **psycopg3 not SQLAlchemy**: Uses native PostgreSQL driver with connection pooling
- **Pydantic v2**: Uses `model_config = ConfigDict(from_attributes=True)`
- **SQL Injection Prevention**: Uses `psycopg.sql.Identifier()` for dynamic column names
- **Rate Limiting**: ETF collector tracks API calls per day (25 max for free tier)
- **SOFIPOs**: scraping real de tasas.mx (la fuente no publica GAT nominal/real, solo tasa por plazo)
- **Reintentos**: llamadas HTTP externas usan tenacity (3 intentos, backoff exponencial)
- **CORS**: configurable vía `ALLOWED_ORIGINS` en `.env` (vacío = `*`, solo dev)
- **Scheduler**: Starts with API, controlled by `ENABLE_SCHEDULER` env var (5 jobs)

## Database Tables

| Table | Primary Key | Unique Constraint |
|-------|-------------|-------------------|
| cetes | id | (plazo, fecha_subasta) |
| sofipos | id | (nombre, fecha_actualizacion) |
| sofipo_plazos | id | (sofipo_id, plazo, fecha_actualizacion) |
| fondos_etfs | id | (ticker, fecha_actualizacion) |
| tipo_cambio | id | (fecha) |
| inflacion | id | (fecha) |

## API Endpoints Summary

- `GET /api/cetes` - List CETES rates
- `GET /api/cetes/actuales` - Current rates by term
- `GET /api/cetes/{plazo}` - Rate for specific term
- `GET /api/sofipos` - List SOFIPOs with pagination
- `GET /api/sofipos/top` - Top SOFIPOs by GAT
- `GET /api/fondos` - List ETFs with filters
- `GET /api/fondos/buscar` - Search ETFs
- `GET /api/indicadores/tipo-cambio/actual` - Latest USD/MXN FIX
- `GET /api/indicadores/tipo-cambio` - USD/MXN history
- `GET /api/indicadores/inflacion/actual` - Latest UDI/INPC
- `GET /api/indicadores/inflacion` - UDI/INPC history
- `GET /api/comparar` - Compare all instruments

## External APIs

| Service | Purpose | Rate Limit |
|---------|---------|------------|
| Banxico SIE | CETES, tipo de cambio (SF43718), UDI (SP68257), INPC (SP1) | No limit |
| Alpha Vantage | ETF prices | 25/day (free) |
| tasas.mx | SOFIPOs (/plazo/{30,91,182,365}) | N/A (scraping) |

## Configuration (.env)

```env
DATABASE_URL=postgresql://user:pass@host:5432/db
BANXICO_API_KEY=token
ALPHA_VANTAGE_API_KEY=key
ENVIRONMENT=development
LOG_LEVEL=INFO
ALLOWED_ORIGINS=          # orígenes CORS separados por coma; vacío = "*"
ENABLE_SCHEDULER=true
```

## Testing

```bash
# All tests
pytest

# With coverage
pytest --cov=app --cov-report=html

# Specific module
pytest tests/unit/test_banxico_collector.py -v
```

## Missing/TODO

- [x] APScheduler integration (scheduled collection)
- [x] Tipo de cambio (FIX) e inflación (UDI/INPC) desde Banxico
- [x] Reintentos con backoff en llamadas HTTP externas (tenacity)
- [x] CORS configurable vía ALLOWED_ORIGINS
- [ ] Alembic migrations
- [ ] Docker containerization
- [ ] HTTP rate limiting middleware
- [ ] Authentication/Authorization
- [ ] Redis caching
