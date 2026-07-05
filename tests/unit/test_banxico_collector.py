"""
Tests unitarios para el collector de Banxico (CETES).
"""

import pytest
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch, Mock

from app.collectors.banxico_collector import (
    BanxicoCollector,
    CETES_SERIES,
    BASE_URL,
    FX_SERIE,
    UDI_SERIE,
    INPC_SERIE,
)


class TestBanxicoCollector:
    """Tests para BanxicoCollector."""

    def test_init_with_api_key(self):
        """Test de inicialización con API key."""
        collector = BanxicoCollector(api_key="test_key")
        assert collector.api_key == "test_key"
        assert collector.headers["Bmx-Token"] == "test_key"

    def test_init_without_api_key_raises_error(self):
        """Test que falla sin API key."""
        with patch("app.collectors.banxico_collector.settings") as mock_settings:
            mock_settings.BANXICO_API_KEY = ""
            with pytest.raises(ValueError, match="BANXICO_API_KEY no configurada"):
                BanxicoCollector()

    def test_cetes_series_contains_all_terms(self):
        """Test que las series incluyen todos los plazos."""
        expected_plazos = [28, 91, 182, 364]
        assert list(CETES_SERIES.keys()) == expected_plazos

    @patch("app.collectors.banxico_collector.requests.get")
    def test_fetch_serie_success(self, mock_get, sample_banxico_response):
        """Test de fetch_serie exitoso."""
        mock_response = Mock()
        mock_response.json.return_value = sample_banxico_response
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        collector = BanxicoCollector(api_key="test_key")
        result = collector.fetch_serie("SF43936", dias=30)

        assert len(result) == 2
        assert result[0]["fecha"] == "15/01/2024"
        assert result[0]["dato"] == "11.25"
        mock_get.assert_called_once()

    @patch("app.collectors.banxico_collector.requests.get")
    def test_fetch_serie_empty_response(self, mock_get):
        """Test de fetch_serie con respuesta vacía."""
        mock_response = Mock()
        mock_response.json.return_value = {"bmx": {"series": []}}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        collector = BanxicoCollector(api_key="test_key")
        result = collector.fetch_serie("SF43936")

        assert result == []

    @patch("app.collectors.banxico_collector.requests.get")
    def test_fetch_all_cetes(self, mock_get, sample_banxico_response):
        """Test de fetch_all_cetes."""
        mock_response = Mock()
        mock_response.json.return_value = sample_banxico_response
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        collector = BanxicoCollector(api_key="test_key")
        result = collector.fetch_all_cetes(dias=30)

        # Debe haber datos para los 4 plazos
        assert len(result) == 4
        assert all(plazo in result for plazo in [28, 91, 182, 364])

    @patch("app.collectors.banxico_collector.get_connection")
    def test_save_to_db_success(self, mock_get_conn):
        """Test de save_to_db exitoso."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.rowcount = 1
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_get_conn.return_value.__enter__ = Mock(return_value=mock_conn)
        mock_get_conn.return_value.__exit__ = Mock(return_value=False)

        datos = [
            {"fecha": "15/01/2024", "dato": "11.25"},
            {"fecha": "08/01/2024", "dato": "11.30"},
        ]

        collector = BanxicoCollector(api_key="test_key")
        result = collector.save_to_db(28, datos)

        assert result == 2
        assert mock_cursor.execute.call_count == 2
        mock_conn.commit.assert_called_once()

    @patch("app.collectors.banxico_collector.get_connection")
    def test_save_to_db_skips_invalid_data(self, mock_get_conn):
        """Test que save_to_db omite datos inválidos."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.rowcount = 1
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_get_conn.return_value.__enter__ = Mock(return_value=mock_conn)
        mock_get_conn.return_value.__exit__ = Mock(return_value=False)

        datos = [
            {"fecha": "15/01/2024", "dato": "11.25"},
            {"fecha": "", "dato": "N/E"},  # Dato inválido
            {"fecha": "08/01/2024", "dato": "N/E"},  # N/E se omite
        ]

        collector = BanxicoCollector(api_key="test_key")
        result = collector.save_to_db(28, datos)

        assert result == 1  # Solo 1 registro válido

    def test_save_to_db_empty_list(self):
        """Test de save_to_db con lista vacía."""
        collector = BanxicoCollector(api_key="test_key")
        result = collector.save_to_db(28, [])
        assert result == 0

    @patch("app.collectors.banxico_collector.requests.get")
    @patch("app.collectors.banxico_collector.get_connection")
    def test_collect_full_workflow(self, mock_get_conn, mock_requests_get, sample_banxico_response):
        """Test del flujo completo de collect."""
        # Mock requests
        mock_response = Mock()
        mock_response.json.return_value = sample_banxico_response
        mock_response.raise_for_status = Mock()
        mock_requests_get.return_value = mock_response

        # Mock database
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.rowcount = 1
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_get_conn.return_value.__enter__ = Mock(return_value=mock_conn)
        mock_get_conn.return_value.__exit__ = Mock(return_value=False)

        collector = BanxicoCollector(api_key="test_key")
        result = collector.collect(dias=30)

        # 4 plazos * 2 registros cada uno = 8 registros
        assert result == 8

    def test_series_ids_verified_against_live_api(self):
        """Test de que las constantes de serie son las verificadas (ver docstring del módulo)."""
        assert FX_SERIE == "SF43718"
        assert UDI_SERIE == "SP68257"
        assert INPC_SERIE == "SP1"

    @patch("app.collectors.banxico_collector.requests.get")
    def test_collect_tipo_cambio(self, mock_get, sample_banxico_fx_response):
        """Test de collect_tipo_cambio: fetch + save."""
        mock_response = Mock()
        mock_response.json.return_value = sample_banxico_fx_response
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        with patch("app.collectors.banxico_collector.get_connection") as mock_get_conn:
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
            mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
            mock_get_conn.return_value.__enter__ = Mock(return_value=mock_conn)
            mock_get_conn.return_value.__exit__ = Mock(return_value=False)

            collector = BanxicoCollector(api_key="test_key")
            result = collector.collect_tipo_cambio(dias=30)

            assert result == 2
            mock_get.assert_called_once()
            assert FX_SERIE in mock_get.call_args[0][0]

    @patch("app.collectors.banxico_collector.requests.get")
    def test_fetch_inflacion_combines_udi_e_inpc_by_fecha(
        self, mock_get, sample_banxico_udi_response, sample_banxico_inpc_response
    ):
        """Test de fetch_inflacion: combina UDI e INPC por fecha, incluso si una serie
        tiene menos fechas que la otra (INPC se publica con menor frecuencia)."""
        mock_response_udi = Mock()
        mock_response_udi.json.return_value = sample_banxico_udi_response
        mock_response_udi.raise_for_status = Mock()

        mock_response_inpc = Mock()
        mock_response_inpc.json.return_value = sample_banxico_inpc_response
        mock_response_inpc.raise_for_status = Mock()

        mock_get.side_effect = [mock_response_udi, mock_response_inpc]

        collector = BanxicoCollector(api_key="test_key")
        result = collector.fetch_inflacion(dias=60)

        assert "04/07/2026" in result
        assert result["04/07/2026"]["udi"] == "8.812670"
        assert result["04/07/2026"]["inpc"] == "142.501"
        # 03/07/2026 solo tiene UDI, no INPC (frecuencia distinta)
        assert "03/07/2026" in result
        assert "inpc" not in result["03/07/2026"]

    def test_save_inflacion_upserts_by_fecha(self):
        """Test de save_inflacion con datos combinados."""
        with patch("app.collectors.banxico_collector.get_connection") as mock_get_conn:
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
            mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
            mock_get_conn.return_value.__enter__ = Mock(return_value=mock_conn)
            mock_get_conn.return_value.__exit__ = Mock(return_value=False)

            combinados = {
                "04/07/2026": {"udi": "8.812670", "inpc": "142.501"},
                "03/07/2026": {"udi": "8.813309"},
            }

            collector = BanxicoCollector(api_key="test_key")
            result = collector.save_inflacion(combinados)

            assert result == 2
            mock_conn.commit.assert_called_once()

    def test_save_inflacion_empty_dict(self):
        """Test de save_inflacion con diccionario vacío."""
        collector = BanxicoCollector(api_key="test_key")
        result = collector.save_inflacion({})
        assert result == 0
