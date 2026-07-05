"""
Tests unitarios para el collector de ETFs (Alpha Vantage).
"""

import json
import pytest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch, Mock

from app.collectors.etf_collector import (
    ETFCollector,
    APILimitExceeded,
    ETFS_LIST,
    MAX_DAILY_CALLS,
)


class TestETFCollector:
    """Tests para ETFCollector."""

    def test_init_with_api_key(self):
        """Test de inicialización con API key."""
        with patch.object(ETFCollector, "_load_calls_count", return_value=0):
            collector = ETFCollector(api_key="test_key")
            assert collector.api_key == "test_key"

    def test_init_without_api_key_raises_error(self):
        """Test que falla sin API key."""
        with patch("app.collectors.etf_collector.settings") as mock_settings:
            mock_settings.ALPHA_VANTAGE_API_KEY = ""
            with pytest.raises(ValueError, match="ALPHA_VANTAGE_API_KEY no configurada"):
                ETFCollector()

    def test_etfs_list_contains_expected_etfs(self):
        """Test que la lista de ETFs contiene los esperados."""
        tickers = [etf["ticker"] for etf in ETFS_LIST]

        assert "SPY" in tickers
        assert "QQQ" in tickers
        assert "VOO" in tickers
        assert "EWW" in tickers  # ETF de México

    def test_get_remaining_calls(self):
        """Test de get_remaining_calls."""
        with patch.object(ETFCollector, "_load_calls_count", return_value=10):
            collector = ETFCollector(api_key="test_key")
            assert collector.get_remaining_calls() == 15  # 25 - 10

    def test_get_remaining_calls_at_limit(self):
        """Test de get_remaining_calls cuando está al límite."""
        with patch.object(ETFCollector, "_load_calls_count", return_value=25):
            collector = ETFCollector(api_key="test_key")
            assert collector.get_remaining_calls() == 0

    def test_check_limit_raises_when_exceeded(self):
        """Test que _check_limit lanza excepción cuando se excede el límite."""
        with patch.object(ETFCollector, "_load_calls_count", return_value=25):
            collector = ETFCollector(api_key="test_key")
            with pytest.raises(APILimitExceeded):
                collector._check_limit()

    def test_to_decimal_valid_values(self):
        """Test de _to_decimal con valores válidos."""
        with patch.object(ETFCollector, "_load_calls_count", return_value=0):
            collector = ETFCollector(api_key="test_key")

            assert collector._to_decimal("100.50") == Decimal("100.50")
            assert collector._to_decimal(100.50) == Decimal("100.50")
            assert collector._to_decimal("0") == Decimal("0.00")

    def test_to_decimal_invalid_values(self):
        """Test de _to_decimal con valores inválidos."""
        with patch.object(ETFCollector, "_load_calls_count", return_value=0):
            collector = ETFCollector(api_key="test_key")

            assert collector._to_decimal(None) is None
            assert collector._to_decimal("invalid") is None

    @patch("app.collectors.etf_collector.requests.get")
    def test_fetch_etf_data_success(self, mock_get, sample_alpha_vantage_response):
        """Test de fetch_etf_data exitoso."""
        mock_response = Mock()
        mock_response.json.return_value = sample_alpha_vantage_response
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        with patch.object(ETFCollector, "_load_calls_count", return_value=0):
            with patch.object(ETFCollector, "_save_calls_count"):
                collector = ETFCollector(api_key="test_key")
                result = collector.fetch_etf_data("SPY")

        assert result is not None
        assert result["precio_actual"] == Decimal("475.50")
        assert result["rendimiento_ytd"] == Decimal("0.53")

    @patch("app.collectors.etf_collector.requests.get")
    def test_fetch_etf_data_api_error(self, mock_get):
        """Test de fetch_etf_data con error de API."""
        mock_response = Mock()
        mock_response.json.return_value = {"Error Message": "Invalid symbol"}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        with patch.object(ETFCollector, "_load_calls_count", return_value=0):
            with patch.object(ETFCollector, "_save_calls_count"):
                collector = ETFCollector(api_key="test_key")
                result = collector.fetch_etf_data("INVALID")

        assert result is None

    @patch("app.collectors.etf_collector.requests.get")
    def test_fetch_etf_data_rate_limit(self, mock_get):
        """Test de fetch_etf_data con rate limit de API."""
        mock_response = Mock()
        mock_response.json.return_value = {"Note": "API limit exceeded"}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        with patch.object(ETFCollector, "_load_calls_count", return_value=0):
            with patch.object(ETFCollector, "_save_calls_count"):
                collector = ETFCollector(api_key="test_key")

                with pytest.raises(APILimitExceeded):
                    collector.fetch_etf_data("SPY")

    @patch("app.collectors.etf_collector.get_connection")
    def test_save_to_db_success(self, mock_get_conn):
        """Test de save_to_db exitoso."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_get_conn.return_value.__enter__ = Mock(return_value=mock_conn)
        mock_get_conn.return_value.__exit__ = Mock(return_value=False)

        etf_info = {
            "ticker": "SPY",
            "nombre": "SPDR S&P 500 ETF",
            "tipo": "ETF",
            "mercado": "US",
        }
        data = {
            "precio_actual": Decimal("475.50"),
            "rendimiento_anual": None,
            "rendimiento_ytd": Decimal("2.15"),
        }

        with patch.object(ETFCollector, "_load_calls_count", return_value=0):
            collector = ETFCollector(api_key="test_key")
            result = collector.save_to_db(etf_info, data)

        assert result is True
        mock_cursor.execute.assert_called_once()
        mock_conn.commit.assert_called_once()

    def test_collect_respects_remaining_calls(self):
        """Test que collect respeta las llamadas restantes."""
        with patch.object(ETFCollector, "_load_calls_count", return_value=25):
            collector = ETFCollector(api_key="test_key")
            result = collector.collect()

        assert result == 0  # No hay llamadas disponibles

    @patch("app.collectors.etf_collector.requests.get")
    @patch("app.collectors.etf_collector.get_connection")
    @patch("app.collectors.etf_collector.time.sleep")
    def test_collect_processes_etfs(self, mock_sleep, mock_get_conn, mock_requests_get, sample_alpha_vantage_response):
        """Test de collect procesando ETFs."""
        # Mock requests
        mock_response = Mock()
        mock_response.json.return_value = sample_alpha_vantage_response
        mock_response.raise_for_status = Mock()
        mock_requests_get.return_value = mock_response

        # Mock database
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_get_conn.return_value.__enter__ = Mock(return_value=mock_conn)
        mock_get_conn.return_value.__exit__ = Mock(return_value=False)

        with patch.object(ETFCollector, "_load_calls_count", return_value=0):
            with patch.object(ETFCollector, "_save_calls_count"):
                collector = ETFCollector(api_key="test_key")
                result = collector.collect(max_etfs=3)

        assert result == 3
        assert mock_requests_get.call_count == 3

    def test_load_calls_count_no_file(self, tmp_path):
        """Test de _load_calls_count sin archivo."""
        with patch("app.collectors.etf_collector.CALLS_FILE", tmp_path / "nonexistent.json"):
            collector = ETFCollector(api_key="test_key")
            assert collector.calls_today == 0

    def test_load_calls_count_different_date(self, tmp_path):
        """Test de _load_calls_count con fecha diferente."""
        calls_file = tmp_path / "api_calls.json"
        calls_file.write_text(json.dumps({"date": "2020-01-01", "calls": 10}))

        with patch("app.collectors.etf_collector.CALLS_FILE", calls_file):
            collector = ETFCollector(api_key="test_key")
            assert collector.calls_today == 0  # Se reinicia porque es otro día
