"""
Tests unitarios para los routers de la API.
"""

import pytest
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch, Mock

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.routers.cetes import router as cetes_router, PLAZOS_VALIDOS
from app.routers.sofipos import router as sofipos_router, VALID_ORDER_COLUMNS
from app.routers.fondos import router as fondos_router
from app.routers.comparar import router as comparar_router
from app.routers.indicadores import router as indicadores_router


class TestCetesRouter:
    """Tests para el router de CETES."""

    def test_plazos_validos_constant(self):
        """Test que PLAZOS_VALIDOS contiene los valores correctos."""
        assert PLAZOS_VALIDOS == (28, 91, 182, 364)

    def test_listar_cetes_without_filter(self, sample_cetes_data):
        """Test de listar_cetes sin filtro."""
        from app.routers.cetes import listar_cetes

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = sample_cetes_data
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = listar_cetes(plazo=None, db=mock_conn)

        assert len(result) == 4
        assert all(hasattr(r, "plazo") for r in result)
        assert all(hasattr(r, "tasa") for r in result)

    def test_listar_cetes_with_filter(self, sample_cetes_data):
        """Test de listar_cetes con filtro de plazo."""
        from app.routers.cetes import listar_cetes

        filtered_data = [d for d in sample_cetes_data if d["plazo"] == 28]

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = filtered_data
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = listar_cetes(plazo=28, db=mock_conn)

        assert len(result) == 1
        assert result[0].plazo == 28

    def test_obtener_cete_por_plazo_success(self, sample_cetes_data):
        """Test de obtener_cete_por_plazo exitoso."""
        from app.routers.cetes import obtener_cete_por_plazo

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = sample_cetes_data[0]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = obtener_cete_por_plazo(plazo=28, db=mock_conn)

        assert result.plazo == 28
        assert result.tasa == Decimal("11.25")

    def test_obtener_cete_por_plazo_invalid(self):
        """Test de obtener_cete_por_plazo con plazo inválido."""
        from app.routers.cetes import obtener_cete_por_plazo

        mock_conn = MagicMock()

        with pytest.raises(HTTPException) as exc_info:
            obtener_cete_por_plazo(plazo=30, db=mock_conn)

        assert exc_info.value.status_code == 400
        assert "Plazo debe ser uno de" in exc_info.value.detail

    def test_obtener_cete_por_plazo_not_found(self):
        """Test de obtener_cete_por_plazo cuando no hay datos."""
        from app.routers.cetes import obtener_cete_por_plazo

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        with pytest.raises(HTTPException) as exc_info:
            obtener_cete_por_plazo(plazo=28, db=mock_conn)

        assert exc_info.value.status_code == 404

    def test_tasas_actuales(self, sample_cetes_data):
        """Test de tasas_actuales."""
        from app.routers.cetes import tasas_actuales

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = sample_cetes_data
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = tasas_actuales(db=mock_conn)

        assert len(result) == 4
        plazos = [r.plazo for r in result]
        assert 28 in plazos
        assert 364 in plazos


class TestSofiposRouter:
    """Tests para el router de SOFIPOs."""

    def test_valid_order_columns(self):
        """Test que VALID_ORDER_COLUMNS contiene las columnas correctas."""
        assert "gat_nominal" in VALID_ORDER_COLUMNS
        assert "gat_real" in VALID_ORDER_COLUMNS
        assert "nombre" in VALID_ORDER_COLUMNS

    def test_listar_sofipos(self, sample_sofipos_data):
        """Test de listar_sofipos."""
        from app.routers.sofipos import listar_sofipos

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = sample_sofipos_data
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = listar_sofipos(limit=20, offset=0, ordenar_por="gat_nominal", db=mock_conn)

        assert len(result) == 2
        assert result[0].nombre == "Supertasas"

    def test_top_sofipos(self, sample_sofipos_data):
        """Test de top_sofipos."""
        from app.routers.sofipos import top_sofipos

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = sample_sofipos_data
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = top_sofipos(limit=10, db=mock_conn)

        assert len(result) == 2
        assert result[0].gat_nominal == Decimal("14.20")

    def test_obtener_sofipo_success(self, sample_sofipos_data):
        """Test de obtener_sofipo exitoso."""
        from app.routers.sofipos import obtener_sofipo

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = sample_sofipos_data[0]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = obtener_sofipo(sofipo_id=1, db=mock_conn)

        assert result.id == 1
        assert result.nombre == "Supertasas"

    def test_obtener_sofipo_not_found(self):
        """Test de obtener_sofipo cuando no existe."""
        from app.routers.sofipos import obtener_sofipo

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        with pytest.raises(HTTPException) as exc_info:
            obtener_sofipo(sofipo_id=999, db=mock_conn)

        assert exc_info.value.status_code == 404


class TestFondosRouter:
    """Tests para el router de Fondos/ETFs."""

    def test_listar_fondos_without_filters(self, sample_fondos_data):
        """Test de listar_fondos sin filtros."""
        from app.routers.fondos import listar_fondos

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = sample_fondos_data
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = listar_fondos(tipo=None, mercado=None, limit=20, offset=0, db=mock_conn)

        assert len(result) == 2

    def test_listar_fondos_with_type_filter(self, sample_fondos_data):
        """Test de listar_fondos con filtro de tipo."""
        from app.routers.fondos import listar_fondos

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = sample_fondos_data
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = listar_fondos(tipo="ETF", mercado=None, limit=20, offset=0, db=mock_conn)

        assert len(result) == 2
        assert all(r.tipo == "ETF" for r in result)

    def test_buscar_fondos(self, sample_fondos_data):
        """Test de buscar_fondos."""
        from app.routers.fondos import buscar_fondos

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [sample_fondos_data[0]]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = buscar_fondos(q="SPY", limit=10, db=mock_conn)

        assert len(result) == 1
        assert result[0].ticker == "SPY"

    def test_top_fondos(self, sample_fondos_data):
        """Test de top_fondos."""
        from app.routers.fondos import top_fondos

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = sample_fondos_data
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = top_fondos(limit=10, db=mock_conn)

        assert len(result) == 2

    def test_obtener_fondo_success(self, sample_fondos_data):
        """Test de obtener_fondo exitoso."""
        from app.routers.fondos import obtener_fondo

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = sample_fondos_data[0]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = obtener_fondo(ticker="SPY", db=mock_conn)

        assert result.ticker == "SPY"

    def test_obtener_fondo_not_found(self):
        """Test de obtener_fondo cuando no existe."""
        from app.routers.fondos import obtener_fondo

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        with pytest.raises(HTTPException) as exc_info:
            obtener_fondo(ticker="INVALID", db=mock_conn)

        assert exc_info.value.status_code == 404


class TestIndicadoresRouter:
    """Tests para el router de indicadores (tipo de cambio, inflación)."""

    def test_tipo_cambio_actual(self, sample_tipo_cambio_data):
        """Test de tipo_cambio_actual."""
        from app.routers.indicadores import tipo_cambio_actual

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = sample_tipo_cambio_data[0]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = tipo_cambio_actual(db=mock_conn)

        assert result.valor == Decimal("17.4725")

    def test_tipo_cambio_actual_not_found(self):
        """Test de tipo_cambio_actual cuando no hay datos."""
        from app.routers.indicadores import tipo_cambio_actual

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        with pytest.raises(HTTPException) as exc_info:
            tipo_cambio_actual(db=mock_conn)

        assert exc_info.value.status_code == 404

    def test_tipo_cambio_historico(self, sample_tipo_cambio_data):
        """Test de tipo_cambio_historico."""
        from app.routers.indicadores import tipo_cambio_historico

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = sample_tipo_cambio_data
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = tipo_cambio_historico(fecha_inicio=None, fecha_fin=None, limit=30, db=mock_conn)

        assert len(result) == 2

    def test_inflacion_actual(self, sample_inflacion_data):
        """Test de inflacion_actual."""
        from app.routers.indicadores import inflacion_actual

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = sample_inflacion_data[0]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = inflacion_actual(db=mock_conn)

        assert result.inpc == Decimal("142.501")

    def test_inflacion_actual_not_found(self):
        """Test de inflacion_actual cuando no hay datos."""
        from app.routers.indicadores import inflacion_actual

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        with pytest.raises(HTTPException) as exc_info:
            inflacion_actual(db=mock_conn)

        assert exc_info.value.status_code == 404

    def test_inflacion_historico(self, sample_inflacion_data):
        """Test de inflacion_historico."""
        from app.routers.indicadores import inflacion_historico

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = sample_inflacion_data
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = inflacion_historico(fecha_inicio=None, fecha_fin=None, limit=30, db=mock_conn)

        assert len(result) == 2
        assert result[1].inpc is None


class TestCompararRouter:
    """Tests para el router de comparación."""

    def test_comparar_instrumentos(self, sample_cetes_data, sample_sofipos_comparacion_data, sample_fondos_data):
        """Test de comparar_instrumentos."""
        from app.routers.comparar import comparar_instrumentos

        mock_conn = MagicMock()
        mock_cursor = MagicMock()

        # El cursor retorna diferentes datos en cada llamada
        mock_cursor.fetchall.side_effect = [
            sample_cetes_data,  # CETES
            sample_sofipos_comparacion_data,  # SOFIPOs
            sample_fondos_data,  # Fondos
        ]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = comparar_instrumentos(db=mock_conn)

        assert "cetes" in result
        assert "sofipos_top" in result
        assert "fondos_top" in result
        assert "resumen" in result

        assert len(result["cetes"]) == 4
        assert len(result["sofipos_top"]) == 2
        assert len(result["fondos_top"]) == 2

    def test_comparar_instrumentos_resumen(self, sample_cetes_data, sample_sofipos_comparacion_data, sample_fondos_data):
        """Test del resumen de comparar_instrumentos."""
        from app.routers.comparar import comparar_instrumentos

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.side_effect = [
            sample_cetes_data,
            sample_sofipos_comparacion_data,
            sample_fondos_data,
        ]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = comparar_instrumentos(db=mock_conn)

        resumen = result["resumen"]
        assert resumen["mejor_cete"] is not None
        assert resumen["mejor_sofipo"] is not None
        assert resumen["mejor_fondo"] is not None
        assert "nota" in resumen

    def test_comparar_instrumentos_empty_data(self):
        """Test de comparar_instrumentos con datos vacíos."""
        from app.routers.comparar import comparar_instrumentos

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.side_effect = [[], [], []]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)

        result = comparar_instrumentos(db=mock_conn)

        assert result["cetes"] == []
        assert result["sofipos_top"] == []
        assert result["fondos_top"] == []
        assert result["resumen"]["mejor_cete"] is None
