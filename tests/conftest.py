"""
Configuración de pytest y fixtures compartidos.
"""

import pytest
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


@pytest.fixture
def mock_db_connection():
    """Mock de conexión a base de datos."""
    conn = MagicMock()
    cursor = MagicMock()
    conn.cursor.return_value.__enter__ = MagicMock(return_value=cursor)
    conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
    return conn, cursor


@pytest.fixture
def sample_cetes_data():
    """Datos de ejemplo de CETES."""
    return [
        {
            "id": 1,
            "plazo": 28,
            "tasa": Decimal("11.25"),
            "fecha_subasta": date(2024, 1, 15),
            "fecha_vencimiento": date(2024, 2, 12),
        },
        {
            "id": 2,
            "plazo": 91,
            "tasa": Decimal("11.45"),
            "fecha_subasta": date(2024, 1, 15),
            "fecha_vencimiento": date(2024, 4, 15),
        },
        {
            "id": 3,
            "plazo": 182,
            "tasa": Decimal("11.35"),
            "fecha_subasta": date(2024, 1, 15),
            "fecha_vencimiento": date(2024, 7, 15),
        },
        {
            "id": 4,
            "plazo": 364,
            "tasa": Decimal("11.20"),
            "fecha_subasta": date(2024, 1, 15),
            "fecha_vencimiento": date(2025, 1, 14),
        },
    ]


@pytest.fixture
def sample_sofipos_data():
    """Datos de ejemplo de SOFIPOs."""
    return [
        {
            "id": 1,
            "nombre": "Supertasas",
            "gat_nominal": Decimal("14.20"),
            "gat_real": Decimal("9.80"),
            "fecha_actualizacion": date(2024, 1, 15),
        },
        {
            "id": 2,
            "nombre": "Kubo Financiero",
            "gat_nominal": Decimal("13.50"),
            "gat_real": Decimal("9.10"),
            "fecha_actualizacion": date(2024, 1, 15),
        },
    ]


@pytest.fixture
def sample_sofipos_comparacion_data():
    """Datos de ejemplo de SOFIPOs con tasa por plazo (shape usado por /comparar y /sofipos/top)."""
    return [
        {"nombre": "Klar", "tasa": Decimal("8.20"), "plazo": 365},
        {"nombre": "Finsus", "tasa": Decimal("7.19"), "plazo": 365},
    ]


@pytest.fixture
def sample_fondos_data():
    """Datos de ejemplo de Fondos/ETFs."""
    return [
        {
            "id": 1,
            "ticker": "SPY",
            "nombre": "SPDR S&P 500 ETF",
            "tipo": "ETF",
            "mercado": "US",
            "precio_actual": Decimal("475.50"),
            "rendimiento_anual": Decimal("25.30"),
            "rendimiento_ytd": Decimal("2.15"),
            "fecha_actualizacion": date(2024, 1, 15),
        },
        {
            "id": 2,
            "ticker": "QQQ",
            "nombre": "Invesco QQQ Trust",
            "tipo": "ETF",
            "mercado": "US",
            "precio_actual": Decimal("405.25"),
            "rendimiento_anual": Decimal("52.10"),
            "rendimiento_ytd": Decimal("3.45"),
            "fecha_actualizacion": date(2024, 1, 15),
        },
    ]


@pytest.fixture
def sample_tipo_cambio_data():
    """Datos de ejemplo de tipo de cambio."""
    return [
        {"id": 1, "valor": Decimal("17.4725"), "fecha": date(2026, 7, 3)},
        {"id": 2, "valor": Decimal("17.5368"), "fecha": date(2026, 7, 1)},
    ]


@pytest.fixture
def sample_inflacion_data():
    """Datos de ejemplo de inflación (UDI/INPC)."""
    return [
        {"id": 1, "udi": Decimal("8.812670"), "inpc": Decimal("142.501"), "fecha": date(2026, 7, 4)},
        {"id": 2, "udi": Decimal("8.813309"), "inpc": None, "fecha": date(2026, 7, 3)},
    ]


@pytest.fixture
def sample_banxico_fx_response():
    """Respuesta de ejemplo de Banxico para la serie de tipo de cambio (FIX)."""
    return {
        "bmx": {
            "series": [
                {
                    "idSerie": "SF43718",
                    "titulo": "Tipo de cambio FIX",
                    "datos": [
                        {"fecha": "03/07/2026", "dato": "17.4725"},
                        {"fecha": "01/07/2026", "dato": "17.5368"},
                    ]
                }
            ]
        }
    }


@pytest.fixture
def sample_banxico_udi_response():
    """Respuesta de ejemplo de Banxico para la serie de UDI."""
    return {
        "bmx": {
            "series": [
                {
                    "idSerie": "SP68257",
                    "titulo": "Valor de UDIS",
                    "datos": [
                        {"fecha": "04/07/2026", "dato": "8.812670"},
                        {"fecha": "03/07/2026", "dato": "8.813309"},
                    ]
                }
            ]
        }
    }


@pytest.fixture
def sample_banxico_inpc_response():
    """Respuesta de ejemplo de Banxico para la serie de INPC."""
    return {
        "bmx": {
            "series": [
                {
                    "idSerie": "SP1",
                    "titulo": "IPC Indice General",
                    "datos": [
                        {"fecha": "04/07/2026", "dato": "142.501"},
                    ]
                }
            ]
        }
    }


@pytest.fixture
def sample_banxico_response():
    """Respuesta de ejemplo de la API de Banxico."""
    return {
        "bmx": {
            "series": [
                {
                    "idSerie": "SF43936",
                    "titulo": "CETES 28 días",
                    "datos": [
                        {"fecha": "15/01/2024", "dato": "11.25"},
                        {"fecha": "08/01/2024", "dato": "11.30"},
                    ]
                }
            ]
        }
    }


@pytest.fixture
def sample_alpha_vantage_response():
    """Respuesta de ejemplo de Alpha Vantage."""
    return {
        "Global Quote": {
            "01. symbol": "SPY",
            "02. open": "473.50",
            "03. high": "476.00",
            "04. low": "472.50",
            "05. price": "475.50",
            "06. volume": "50000000",
            "07. latest trading day": "2024-01-15",
            "08. previous close": "473.00",
            "09. change": "2.50",
            "10. change percent": "0.5285%",
        }
    }


@pytest.fixture
def app_client():
    """Cliente de prueba para FastAPI."""
    from app.main import app

    # Mock del pool de conexiones
    with patch("app.database.pool") as mock_pool:
        mock_pool.connection.return_value.__enter__ = MagicMock()
        mock_pool.connection.return_value.__exit__ = MagicMock()

        client = TestClient(app)
        yield client
