"""
Tests unitarios para el scraper de SOFIPOs.
"""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, Mock, patch

from app.collectors.sofipo_scraper import PLAZOS_URLS, SofipoScraper

SAMPLE_PLAZO_HTML = """
<html>
<body>
    <table>
        <thead>
            <tr><th>Institución</th><th>Tipo</th><th>Tasa</th><th>Cobertura</th><th>Fuente</th></tr>
        </thead>
        <tbody>
            <tr>
                <td>Cetes</td>
                <td><span>Gobierno</span></td>
                <td>6.30%</td>
                <td>$0</td>
                <td><a href="#">Sitio</a></td>
            </tr>
            <tr>
                <td>Finsus</td>
                <td><span>SOFIPO</span></td>
                <td>7.19%</td>
                <td>$220,253</td>
                <td><a href="#">Sitio</a></td>
            </tr>
            <tr>
                <td>Klar</td>
                <td><span>SOFIPO</span></td>
                <td>8.20%</td>
                <td>$25,000</td>
                <td><a href="#">Sitio</a></td>
            </tr>
        </tbody>
    </table>
</body>
</html>
"""


class TestSofipoScraper:
    """Tests para SofipoScraper."""

    def test_init_creates_session(self):
        """Test que la inicialización crea una sesión con headers."""
        scraper = SofipoScraper()
        assert scraper.session is not None
        assert "User-Agent" in scraper.session.headers

    def test_parse_decimal_valid_values(self):
        """Test de parse_decimal con valores válidos."""
        scraper = SofipoScraper()

        assert scraper.parse_decimal("12.50") == Decimal("12.50")
        assert scraper.parse_decimal("12,50") == Decimal("12.50")
        assert scraper.parse_decimal("12.50%") == Decimal("12.50")
        assert scraper.parse_decimal(" 12.50 ") == Decimal("12.50")

    def test_parse_decimal_invalid_values(self):
        """Test de parse_decimal con valores inválidos."""
        scraper = SofipoScraper()

        assert scraper.parse_decimal("") is None
        assert scraper.parse_decimal(None) is None
        assert scraper.parse_decimal("-") is None
        assert scraper.parse_decimal("N/A") is None
        assert scraper.parse_decimal("invalid") is None

    @patch.object(SofipoScraper, "_get")
    def test_fetch_page_success(self, mock_get):
        """Test de fetch_page exitoso."""
        mock_response = Mock()
        mock_response.text = "<html><body>Test</body></html>"
        mock_get.return_value = mock_response

        scraper = SofipoScraper()
        result = scraper.fetch_page("https://test.com")

        assert result == "<html><body>Test</body></html>"

    @patch.object(SofipoScraper, "_get")
    def test_fetch_page_failure_returns_none(self, mock_get):
        """Test que fetch_page devuelve None si la request falla tras reintentos."""
        import requests

        mock_get.side_effect = requests.RequestException("timeout")

        scraper = SofipoScraper()
        result = scraper.fetch_page("https://test.com")

        assert result is None

    def test_plazos_urls_use_real_tasas_mx_terms(self):
        """Test que los plazos usados son los que realmente publica tasas.mx."""
        assert set(PLAZOS_URLS.keys()) == {30, 91, 182, 365}
        assert PLAZOS_URLS[30] == "https://www.tasas.mx/plazo/30"

    def test_parse_plazo_page_filters_only_sofipo(self):
        """Test que parse_plazo_page solo regresa filas con tipo SOFIPO."""
        scraper = SofipoScraper()
        result = scraper.parse_plazo_page(SAMPLE_PLAZO_HTML)

        assert len(result) == 2
        nombres = [r["nombre"] for r in result]
        assert "Cetes" not in nombres  # es Gobierno, no SOFIPO
        assert "Finsus" in nombres
        assert "Klar" in nombres
        assert result[0]["tasa"] == Decimal("7.19")

    def test_parse_plazo_page_no_table(self):
        """Test de parse_plazo_page sin tabla devuelve lista vacía."""
        html = "<html><body><p>No hay tabla</p></body></html>"

        scraper = SofipoScraper()
        result = scraper.parse_plazo_page(html)

        assert result == []

    @patch("app.collectors.sofipo_scraper.get_connection")
    def test_save_to_db_success(self, mock_get_conn):
        """Test de save_to_db exitoso: upsert de institución + plazo."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"id": 1}
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_get_conn.return_value.__enter__ = Mock(return_value=mock_conn)
        mock_get_conn.return_value.__exit__ = Mock(return_value=False)

        plazo_resultados = {
            91: [
                {"nombre": "Finsus", "tasa": Decimal("7.19")},
                {"nombre": "Klar", "tasa": Decimal("8.20")},
            ]
        }

        scraper = SofipoScraper()
        result = scraper.save_to_db(plazo_resultados, date(2026, 7, 4))

        assert result == 2
        # 2 institutiones * 2 statements (upsert sofipo + upsert plazo) = 4 execute calls
        assert mock_cursor.execute.call_count == 4
        mock_conn.commit.assert_called_once()

    def test_save_to_db_empty_dict(self):
        """Test de save_to_db con diccionario vacío."""
        scraper = SofipoScraper()
        result = scraper.save_to_db({}, date(2026, 7, 4))
        assert result == 0

    @patch.object(SofipoScraper, "fetch_page")
    @patch("app.collectors.sofipo_scraper.get_connection")
    def test_collect_full_workflow(self, mock_get_conn, mock_fetch_page):
        """Test del flujo completo de collect contra los 4 plazos."""
        mock_fetch_page.return_value = SAMPLE_PLAZO_HTML

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"id": 1}
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_get_conn.return_value.__enter__ = Mock(return_value=mock_conn)
        mock_get_conn.return_value.__exit__ = Mock(return_value=False)

        scraper = SofipoScraper()
        result = scraper.collect()

        # 4 plazos * 2 SOFIPOs (Finsus, Klar) por plazo = 8
        assert result == 8
        assert mock_fetch_page.call_count == 4

    @patch.object(SofipoScraper, "fetch_page")
    def test_collect_returns_zero_when_all_plazos_fail(self, mock_fetch_page):
        """Test que collect no inserta datos fabricados si todos los plazos fallan."""
        mock_fetch_page.return_value = None

        scraper = SofipoScraper()
        result = scraper.collect()

        assert result == 0

    @patch.object(SofipoScraper, "fetch_page")
    @patch("app.collectors.sofipo_scraper.get_connection")
    def test_collect_skips_failed_plazo_without_fabricating_data(self, mock_get_conn, mock_fetch_page):
        """Test que un plazo fallido se omite sin afectar los plazos que sí funcionaron."""
        # El primer plazo falla (None), el resto responde con datos válidos
        mock_fetch_page.side_effect = [None, SAMPLE_PLAZO_HTML, SAMPLE_PLAZO_HTML, SAMPLE_PLAZO_HTML]

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"id": 1}
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_get_conn.return_value.__enter__ = Mock(return_value=mock_conn)
        mock_get_conn.return_value.__exit__ = Mock(return_value=False)

        scraper = SofipoScraper()
        result = scraper.collect()

        # Solo 3 plazos exitosos * 2 SOFIPOs = 6
        assert result == 6
