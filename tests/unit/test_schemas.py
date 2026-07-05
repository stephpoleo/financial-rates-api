"""
Tests unitarios para los schemas Pydantic.
"""

import pytest
from datetime import date
from decimal import Decimal

from pydantic import ValidationError

from app.schemas.cetes import CetesBase, CetesCreate, CetesResponse
from app.schemas.sofipos import (
    SofipoPlazoBase,
    SofipoPlazoCreate,
    SofipoPlazoResponse,
    SofipoBase,
    SofipoCreate,
    SofipoResponse,
    SofipoWithPlazos,
)
from app.schemas.fondos import (
    TipoFondo,
    Mercado,
    FondoBase,
    FondoCreate,
    FondoResponse,
)


class TestCetesSchemas:
    """Tests para schemas de CETES."""

    def test_cetes_base_valid(self):
        """Test de CetesBase con datos válidos."""
        cetes = CetesBase(
            plazo=28,
            tasa=Decimal("11.25"),
            fecha_subasta=date(2024, 1, 15),
            fecha_vencimiento=date(2024, 2, 12),
        )

        assert cetes.plazo == 28
        assert cetes.tasa == Decimal("11.25")
        assert cetes.fecha_subasta == date(2024, 1, 15)

    def test_cetes_base_without_vencimiento(self):
        """Test de CetesBase sin fecha de vencimiento."""
        cetes = CetesBase(
            plazo=28,
            tasa=Decimal("11.25"),
            fecha_subasta=date(2024, 1, 15),
        )

        assert cetes.fecha_vencimiento is None

    def test_cetes_response_with_id(self):
        """Test de CetesResponse con ID."""
        cetes = CetesResponse(
            id=1,
            plazo=28,
            tasa=Decimal("11.25"),
            fecha_subasta=date(2024, 1, 15),
            fecha_vencimiento=None,
        )

        assert cetes.id == 1

    def test_cetes_base_missing_required(self):
        """Test que CetesBase falla con campos requeridos faltantes."""
        with pytest.raises(ValidationError):
            CetesBase(plazo=28)  # Falta tasa y fecha_subasta


class TestSofipoSchemas:
    """Tests para schemas de SOFIPOs."""

    def test_sofipo_base_valid(self):
        """Test de SofipoBase con datos válidos."""
        sofipo = SofipoBase(
            nombre="Supertasas",
            gat_nominal=Decimal("14.20"),
            gat_real=Decimal("9.80"),
            fecha_actualizacion=date(2024, 1, 15),
        )

        assert sofipo.nombre == "Supertasas"
        assert sofipo.gat_nominal == Decimal("14.20")

    def test_sofipo_base_without_gat(self):
        """Test de SofipoBase sin GAT."""
        sofipo = SofipoBase(
            nombre="Test SOFIPO",
            fecha_actualizacion=date(2024, 1, 15),
        )

        assert sofipo.gat_nominal is None
        assert sofipo.gat_real is None

    def test_sofipo_with_plazos(self):
        """Test de SofipoWithPlazos con plazos anidados."""
        plazo = SofipoPlazoResponse(
            id=1,
            plazo=30,
            tasa=Decimal("12.00"),
            fecha_actualizacion=date(2024, 1, 15),
        )

        sofipo = SofipoWithPlazos(
            id=1,
            nombre="Supertasas",
            gat_nominal=Decimal("14.20"),
            gat_real=Decimal("9.80"),
            fecha_actualizacion=date(2024, 1, 15),
            plazos=[plazo],
        )

        assert len(sofipo.plazos) == 1
        assert sofipo.plazos[0].plazo == 30

    def test_sofipo_plazo_create_with_sofipo_id(self):
        """Test de SofipoPlazoCreate con sofipo_id."""
        plazo = SofipoPlazoCreate(
            sofipo_id=1,
            plazo=30,
            tasa=Decimal("12.00"),
            fecha_actualizacion=date(2024, 1, 15),
        )

        assert plazo.sofipo_id == 1

    def test_sofipo_nombre_max_length(self):
        """Test que el nombre de SOFIPO tiene límite de longitud."""
        # 200 caracteres es el máximo
        long_name = "A" * 201
        with pytest.raises(ValidationError):
            SofipoBase(
                nombre=long_name,
                fecha_actualizacion=date(2024, 1, 15),
            )


class TestFondosSchemas:
    """Tests para schemas de Fondos/ETFs."""

    def test_tipo_fondo_enum(self):
        """Test del enum TipoFondo."""
        assert TipoFondo.ETF == "ETF"
        assert TipoFondo.MUTUAL_FUND == "MUTUAL_FUND"
        assert TipoFondo.INDEX_FUND == "INDEX_FUND"

    def test_mercado_enum(self):
        """Test del enum Mercado."""
        assert Mercado.US == "US"
        assert Mercado.MX == "MX"
        assert Mercado.EU == "EU"
        assert Mercado.GLOBAL == "GLOBAL"

    def test_fondo_base_valid(self):
        """Test de FondoBase con datos válidos."""
        fondo = FondoBase(
            ticker="SPY",
            nombre="SPDR S&P 500 ETF",
            tipo="ETF",
            mercado="US",
            precio_actual=Decimal("475.50"),
            rendimiento_anual=Decimal("25.30"),
            rendimiento_ytd=Decimal("2.15"),
            fecha_actualizacion=date(2024, 1, 15),
        )

        assert fondo.ticker == "SPY"
        assert fondo.tipo == "ETF"
        assert fondo.mercado == "US"

    def test_fondo_base_with_enum(self):
        """Test de FondoBase usando enums."""
        fondo = FondoBase(
            ticker="SPY",
            tipo=TipoFondo.ETF,
            mercado=Mercado.US,
            fecha_actualizacion=date(2024, 1, 15),
        )

        assert fondo.tipo == TipoFondo.ETF

    def test_fondo_base_optional_fields(self):
        """Test de FondoBase con campos opcionales."""
        fondo = FondoBase(
            ticker="SPY",
            fecha_actualizacion=date(2024, 1, 15),
        )

        assert fondo.nombre is None
        assert fondo.precio_actual is None
        assert fondo.rendimiento_anual is None

    def test_fondo_response_with_id(self):
        """Test de FondoResponse con ID."""
        fondo = FondoResponse(
            id=1,
            ticker="SPY",
            nombre="SPDR S&P 500 ETF",
            tipo="ETF",
            mercado="US",
            precio_actual=Decimal("475.50"),
            rendimiento_anual=None,
            rendimiento_ytd=Decimal("2.15"),
            fecha_actualizacion=date(2024, 1, 15),
        )

        assert fondo.id == 1

    def test_fondo_ticker_max_length(self):
        """Test que el ticker tiene límite de longitud."""
        long_ticker = "A" * 21
        with pytest.raises(ValidationError):
            FondoBase(
                ticker=long_ticker,
                fecha_actualizacion=date(2024, 1, 15),
            )

    def test_fondo_create_inherits_base(self):
        """Test que FondoCreate hereda de FondoBase."""
        fondo = FondoCreate(
            ticker="QQQ",
            nombre="Invesco QQQ Trust",
            fecha_actualizacion=date(2024, 1, 15),
        )

        assert fondo.ticker == "QQQ"
