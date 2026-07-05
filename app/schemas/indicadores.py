"""Schemas Pydantic para indicadores económicos (tipo de cambio, inflación)."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class TipoCambioBase(BaseModel):
    """Schema base de tipo de cambio."""
    valor: Decimal = Field(..., description="Pesos por dólar (FIX)")
    fecha: date


class TipoCambioResponse(TipoCambioBase):
    """Schema de respuesta de tipo de cambio."""
    id: int

    model_config = ConfigDict(from_attributes=True)


class InflacionBase(BaseModel):
    """Schema base de inflación (UDI/INPC)."""
    udi: Decimal | None = Field(None, description="Valor de la UDI")
    inpc: Decimal | None = Field(None, description="Índice Nacional de Precios al Consumidor")
    fecha: date


class InflacionResponse(InflacionBase):
    """Schema de respuesta de inflación."""
    id: int

    model_config = ConfigDict(from_attributes=True)
