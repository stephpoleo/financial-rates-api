# Financial Rates API

API REST para consultar rendimientos financieros en México. Recopila y expone datos de CETES, SOFIPOs y ETFs internacionales.

## Descripcion

Este sistema automatiza la recopilacion de tasas de interes y rendimientos de diferentes instrumentos financieros:

- **CETES**: Certificados de la Tesoreria de Mexico (plazos 28, 91, 182 y 364 dias)
- **SOFIPOs**: Sociedades Financieras Populares reguladas (scraping de tasas.mx por plazo)
- **ETFs**: Fondos cotizados en bolsa (principalmente del mercado estadounidense)
- **Indicadores**: Tipo de cambio USD/MXN (FIX) e inflacion (UDI e INPC) desde Banxico

La recoleccion diaria esta automatizada con APScheduler y todas las llamadas HTTP
externas usan reintentos con backoff exponencial (tenacity) ante fallas transitorias.

## Arquitectura

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Banxico API   │    │   Tasas.mx      │    │ Alpha Vantage   │
│   (CETES)       │    │   (SOFIPOs)     │    │    (ETFs)       │
└────────┬────────┘    └────────┬────────┘    └────────┬────────┘
         │                      │                      │
         ▼                      ▼                      ▼
┌─────────────────────────────────────────────────────────────────┐
│                         Collectors                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │   Banxico    │  │   SOFIPO     │  │     ETF      │          │
│  │  Collector   │  │   Scraper    │  │  Collector   │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
                    ┌─────────────────┐
                    │   PostgreSQL    │
                    │    Database     │
                    └────────┬────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │    FastAPI      │
                    │   REST API      │
                    └─────────────────┘
```

## Stack Tecnologico

- **Python 3.11+**
- **FastAPI** - Framework web asincrono
- **Pydantic v2** - Validacion de datos
- **psycopg3** - Driver PostgreSQL nativo
- **PostgreSQL** - Base de datos
- **BeautifulSoup4** - Web scraping
- **APScheduler** - Recoleccion diaria programada
- **tenacity** - Reintentos ante fallas transitorias de red
- **loguru** - Logging
- **pytest** - Testing

## Instalacion

### Requisitos previos

- Python 3.11 o superior
- PostgreSQL 14 o superior
- API Key de Banxico SIE
- API Key de Alpha Vantage

### Configuracion

1. Clonar el repositorio:

```bash
git clone https://github.com/tu-usuario/financial-rates-api.git
cd financial-rates-api
```

2. Crear entorno virtual:

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

3. Instalar dependencias:

```bash
pip install -r requirements.txt
```

4. Configurar variables de entorno:

```bash
cp .env.example .env
```

Editar `.env` con tus credenciales:

```env
DATABASE_URL=postgresql://usuario:password@localhost:5432/financial_rates
BANXICO_API_KEY=tu_token_banxico
ALPHA_VANTAGE_API_KEY=tu_key_alpha_vantage
ENVIRONMENT=development
LOG_LEVEL=INFO
# Orígenes CORS permitidos (separados por coma); vacío = "*" (solo dev)
ALLOWED_ORIGINS=
ENABLE_SCHEDULER=true
```

5. Crear la base de datos:

```bash
# Crear base de datos
createdb financial_rates

# Aplicar esquema
psql -U postgres -d financial_rates -f database/schema.sql
```

## Uso

### Iniciar el servidor

```bash
# Desarrollo (con auto-reload)
uvicorn app.main:app --reload

# Produccion
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Ejecutar collectors manualmente

```bash
# CETES + tipo de cambio + inflacion (todo desde Banxico)
python -m app.collectors.banxico_collector

# SOFIPOs
python -m app.collectors.sofipo_scraper

# ETFs
python -m app.collectors.etf_collector
```

> El collector de Banxico ejecuta CETES por defecto. Tipo de cambio e inflacion
> se recolectan mediante los jobs del scheduler (`run_tipo_cambio_collector`,
> `run_inflacion_collector`) o llamando a `BanxicoCollector().collect_tipo_cambio()`
> y `.collect_inflacion()`.

### Documentacion de la API

Una vez iniciado el servidor:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Endpoints de la API

### CETES

| Metodo | Endpoint | Descripcion |
|--------|----------|-------------|
| GET | `/api/cetes` | Lista tasas de CETES (filtro opcional por plazo) |
| GET | `/api/cetes/actuales` | Tasas mas recientes por plazo |
| GET | `/api/cetes/historico` | Historico con rango de fechas |
| GET | `/api/cetes/{plazo}` | Tasa actual para un plazo especifico |

### SOFIPOs

| Metodo | Endpoint | Descripcion |
|--------|----------|-------------|
| GET | `/api/sofipos` | Lista SOFIPOs con paginacion |
| GET | `/api/sofipos/top` | Mejores SOFIPOs por tasa (parametro `plazo`, default 365) |
| GET | `/api/sofipos/{id}` | Detalle de una SOFIPO |

### Fondos/ETFs

| Metodo | Endpoint | Descripcion |
|--------|----------|-------------|
| GET | `/api/fondos` | Lista fondos (filtros por tipo/mercado) |
| GET | `/api/fondos/buscar` | Busqueda por ticker o nombre |
| GET | `/api/fondos/top` | Mejores ETFs por rendimiento YTD |
| GET | `/api/fondos/{ticker}` | Detalle de un fondo |

### Indicadores

| Metodo | Endpoint | Descripcion |
|--------|----------|-------------|
| GET | `/api/indicadores/tipo-cambio/actual` | Tipo de cambio FIX (USD/MXN) mas reciente |
| GET | `/api/indicadores/tipo-cambio` | Historico de tipo de cambio con rango de fechas |
| GET | `/api/indicadores/inflacion/actual` | UDI e INPC mas recientes |
| GET | `/api/indicadores/inflacion` | Historico de inflacion (UDI/INPC) |

### Comparacion

| Metodo | Endpoint | Descripcion |
|--------|----------|-------------|
| GET | `/api/comparar` | Comparativa de mejores instrumentos |

## Estructura del Proyecto

```
financial-rates-api/
├── app/
│   ├── __init__.py
│   ├── main.py              # Aplicacion FastAPI
│   ├── config.py            # Configuracion con Pydantic Settings
│   ├── database.py          # Conexion a PostgreSQL
│   ├── scheduler.py         # Jobs diarios con APScheduler
│   ├── collectors/
│   │   ├── banxico_collector.py    # Collector CETES, tipo de cambio e inflacion
│   │   ├── sofipo_scraper.py       # Scraper SOFIPOs (tasas.mx por plazo)
│   │   └── etf_collector.py        # Collector ETFs
│   ├── routers/
│   │   ├── cetes.py         # Endpoints CETES
│   │   ├── sofipos.py       # Endpoints SOFIPOs
│   │   ├── fondos.py        # Endpoints Fondos/ETFs
│   │   ├── indicadores.py   # Endpoints tipo de cambio e inflacion
│   │   └── comparar.py      # Endpoint comparacion
│   └── schemas/
│       ├── cetes.py         # Schemas Pydantic CETES
│       ├── sofipos.py       # Schemas Pydantic SOFIPOs
│       ├── fondos.py        # Schemas Pydantic Fondos
│       └── indicadores.py   # Schemas Pydantic indicadores
├── database/
│   └── schema.sql           # Esquema de base de datos
├── tests/
│   ├── conftest.py          # Fixtures pytest
│   ├── unit/
│   │   ├── test_banxico_collector.py
│   │   ├── test_sofipo_scraper.py
│   │   ├── test_etf_collector.py
│   │   ├── test_routers.py
│   │   ├── test_scheduler.py
│   │   └── test_schemas.py
│   └── integration/
├── planes/                   # Documentacion de implementacion
├── requirements.txt
├── .env.example
└── README.md
```

## Testing

Asegurate de tener el entorno virtual activado antes de ejecutar tests:

```bash
# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

Luego ejecuta los tests:

```bash
# Ejecutar todos los tests
pytest

# Alternativa sin activar venv (Windows)
python -m pytest

# Con cobertura
pytest --cov=app --cov-report=html

# Solo tests unitarios
pytest tests/unit/ -v

# Test especifico
pytest tests/unit/test_banxico_collector.py -v
```

## Base de Datos

### Esquema

**Tabla `cetes`**
- `id`: Serial PK
- `plazo`: Integer (28, 91, 182, 364)
- `tasa`: Decimal (tasa de rendimiento)
- `fecha_subasta`: Date
- `fecha_vencimiento`: Date (opcional)
- `created_at`: Timestamp

**Tabla `sofipos`**
- `id`: Serial PK
- `nombre`: Varchar(200)
- `gat_nominal`: Decimal (opcional; la fuente actual no lo publica)
- `gat_real`: Decimal (opcional)
- `fecha_actualizacion`: Date
- `created_at`: Timestamp
- Constraint unico: `(nombre, fecha_actualizacion)`

**Tabla `sofipo_plazos`**
- `id`: Serial PK
- `sofipo_id`: FK a sofipos
- `plazo`: Integer (30, 91, 182, 365 segun tasas.mx)
- `tasa`: Decimal
- `fecha_actualizacion`: Date
- `created_at`: Timestamp
- Constraint unico: `(sofipo_id, plazo, fecha_actualizacion)`

**Tabla `fondos_etfs`**
- `id`: Serial PK
- `ticker`: Varchar(20)
- `nombre`: Varchar(200)
- `tipo`: Varchar(50)
- `mercado`: Varchar(20)
- `precio_actual`: Decimal
- `rendimiento_anual`: Decimal
- `rendimiento_ytd`: Decimal
- `fecha_actualizacion`: Date
- `created_at`: Timestamp

**Tabla `tipo_cambio`**
- `id`: Serial PK
- `valor`: Decimal(10,4) (pesos por dolar, FIX)
- `fecha`: Date
- `created_at`: Timestamp
- Constraint unico: `(fecha)`

**Tabla `inflacion`**
- `id`: Serial PK
- `udi`: Decimal(10,6) (opcional)
- `inpc`: Decimal(10,4) (opcional)
- `fecha`: Date
- `created_at`: Timestamp
- Constraint unico: `(fecha)`

> **Migracion de bases existentes**: los constraints unicos de `sofipos`/`sofipo_plazos`
> y las tablas `tipo_cambio`/`inflacion` se agregaron despues del esquema inicial.
> Ver las instrucciones de `ALTER TABLE` y limpieza de duplicados al final de
> `database/schema.sql`.

## APIs Externas

### Banxico SIE

- **URL**: https://www.banxico.org.mx/SieAPIRest/
- **Registro**: Gratuito, token enviado por email
- **Series CETES**:
  - SF43936: 28 dias
  - SF43939: 91 dias
  - SF43942: 182 dias
  - SF43945: 364 dias
- **Otras series** (verificadas en vivo contra la API):
  - SF43718: Tipo de cambio FIX (pesos por dolar)
  - SP68257: Valor de UDIS
  - SP1: INPC, indice general nacional

### Alpha Vantage

- **URL**: https://www.alphavantage.co/
- **Registro**: Gratuito (25 requests/dia)
- **Endpoint**: GLOBAL_QUOTE

### tasas.mx (SOFIPOs)

- **URL**: https://www.tasas.mx/
- **Sin API**: scraping de las tablas consolidadas por plazo (`/plazo/30`, `/plazo/91`, `/plazo/182`, `/plazo/365`)
- **robots.txt**: permite `/plazo/*` (solo bloquea `/api/`)
- Se filtran unicamente las instituciones etiquetadas como `SOFIPO` (la tabla mezcla CETES/Gobierno)
- Rate limiting de 1.5s entre requests

## Limitaciones

- Alpha Vantage tiene un limite de 25 llamadas diarias en el tier gratuito
- Los plazos de SOFIPOs de tasas.mx (30 dias) no coinciden 1:1 con los de CETES (28 dias)
- La fuente actual de SOFIPOs no publica GAT nominal/real, solo tasa por plazo
- Sin autenticacion ni rate limiting en los endpoints publicos (pendiente)

## Mejoras Futuras

- [x] Implementar APScheduler para recoleccion automatica
- [x] Recoleccion de tipo de cambio USD/MXN e inflacion (UDI/INPC)
- [x] Reintentos con backoff en llamadas HTTP externas
- [ ] Agregar autenticacion JWT
- [ ] Dockerizar la aplicacion
- [ ] Implementar rate limiting en endpoints
- [ ] Agregar migraciones con Alembic
- [ ] Cache de respuestas con Redis

## Licencia

MIT License

## Contribuciones

Las contribuciones son bienvenidas. Por favor:

1. Haz fork del repositorio
2. Crea una rama para tu feature (`git checkout -b feature/nueva-funcionalidad`)
3. Commit tus cambios (`git commit -m 'Agregar nueva funcionalidad'`)
4. Push a la rama (`git push origin feature/nueva-funcionalidad`)
5. Abre un Pull Request
