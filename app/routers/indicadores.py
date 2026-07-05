"""Router de API para indicadores económicos (tipo de cambio, inflación)."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
import psycopg

from app.database import get_db
from app.schemas.indicadores import InflacionResponse, TipoCambioResponse

router = APIRouter(prefix="/indicadores", tags=["Indicadores"])


@router.get("/tipo-cambio/actual", response_model=TipoCambioResponse)
def tipo_cambio_actual(db: psycopg.Connection = Depends(get_db)):
    """Obtiene el tipo de cambio FIX (USD/MXN) más reciente."""
    with db.cursor() as cur:
        cur.execute("""
            SELECT id, valor, fecha
            FROM tipo_cambio
            ORDER BY fecha DESC
            LIMIT 1
        """)
        row = cur.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="No hay datos de tipo de cambio")

    return TipoCambioResponse(**row)


@router.get("/tipo-cambio", response_model=list[TipoCambioResponse])
def tipo_cambio_historico(
    fecha_inicio: date | None = Query(None, description="Fecha inicio (YYYY-MM-DD)"),
    fecha_fin: date | None = Query(None, description="Fecha fin (YYYY-MM-DD)"),
    limit: int = Query(30, le=200),
    db: psycopg.Connection = Depends(get_db),
):
    """Obtiene el histórico de tipo de cambio FIX."""
    with db.cursor() as cur:
        query = "SELECT id, valor, fecha FROM tipo_cambio WHERE 1=1"
        params = []

        if fecha_inicio:
            query += " AND fecha >= %s"
            params.append(fecha_inicio)

        if fecha_fin:
            query += " AND fecha <= %s"
            params.append(fecha_fin)

        query += " ORDER BY fecha DESC LIMIT %s"
        params.append(limit)

        cur.execute(query, params)
        rows = cur.fetchall()

    return [TipoCambioResponse(**row) for row in rows]


@router.get("/inflacion/actual", response_model=InflacionResponse)
def inflacion_actual(db: psycopg.Connection = Depends(get_db)):
    """Obtiene el dato de inflación (UDI/INPC) más reciente."""
    with db.cursor() as cur:
        cur.execute("""
            SELECT id, udi, inpc, fecha
            FROM inflacion
            ORDER BY fecha DESC
            LIMIT 1
        """)
        row = cur.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="No hay datos de inflación")

    return InflacionResponse(**row)


@router.get("/inflacion", response_model=list[InflacionResponse])
def inflacion_historico(
    fecha_inicio: date | None = Query(None, description="Fecha inicio (YYYY-MM-DD)"),
    fecha_fin: date | None = Query(None, description="Fecha fin (YYYY-MM-DD)"),
    limit: int = Query(30, le=200),
    db: psycopg.Connection = Depends(get_db),
):
    """Obtiene el histórico de inflación (UDI/INPC)."""
    with db.cursor() as cur:
        query = "SELECT id, udi, inpc, fecha FROM inflacion WHERE 1=1"
        params = []

        if fecha_inicio:
            query += " AND fecha >= %s"
            params.append(fecha_inicio)

        if fecha_fin:
            query += " AND fecha <= %s"
            params.append(fecha_fin)

        query += " ORDER BY fecha DESC LIMIT %s"
        params.append(limit)

        cur.execute(query, params)
        rows = cur.fetchall()

    return [InflacionResponse(**row) for row in rows]
