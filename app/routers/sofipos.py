"""Router de API para SOFIPOs."""

from fastapi import APIRouter, Depends, HTTPException, Query
import psycopg
from psycopg import sql

from app.database import get_db
from app.schemas.sofipos import SofipoResponse

router = APIRouter(prefix="/sofipos", tags=["SOFIPOs"])

# Columnas válidas para ordenamiento (previene SQL injection)
VALID_ORDER_COLUMNS = {
    "gat_nominal": "gat_nominal",
    "gat_real": "gat_real",
    "nombre": "nombre",
}


@router.get("", response_model=list[SofipoResponse])
def listar_sofipos(
    limit: int = Query(20, le=100),
    offset: int = Query(0, ge=0),
    ordenar_por: str = Query("gat_nominal", regex="^(gat_nominal|gat_real|nombre)$"),
    db: psycopg.Connection = Depends(get_db),
):
    """
    Lista todas las SOFIPOs con paginación.

    Ordenar por: gat_nominal, gat_real, nombre
    """
    # Usar mapeo seguro para columna de orden
    order_column = VALID_ORDER_COLUMNS.get(ordenar_por, "gat_nominal")

    with db.cursor() as cur:
        query = sql.SQL("""
            SELECT id, nombre, gat_nominal, gat_real, fecha_actualizacion
            FROM sofipos
            ORDER BY {} DESC NULLS LAST
            LIMIT %s OFFSET %s
        """).format(sql.Identifier(order_column))
        cur.execute(query, (limit, offset))
        rows = cur.fetchall()

    return [SofipoResponse(**row) for row in rows]


@router.get("/top", response_model=list[SofipoResponse])
def top_sofipos(
    plazo: int = Query(365, description="Plazo en días a comparar (30/91/182/365, según publica la fuente)"),
    limit: int = Query(10, le=50),
    db: psycopg.Connection = Depends(get_db),
):
    """
    Obtiene las SOFIPOs con mejor tasa para el plazo indicado.

    Nota: la fuente actual (tasas.mx) no publica GAT nominal/real por
    institución, solo una tasa por plazo consolidado — por eso el ranking
    usa `sofipo_plazos` en vez de `gat_nominal`.
    """
    with db.cursor() as cur:
        cur.execute("""
            SELECT s.id, s.nombre, s.gat_nominal, s.gat_real, s.fecha_actualizacion
            FROM sofipos s
            JOIN LATERAL (
                SELECT tasa
                FROM sofipo_plazos sp
                WHERE sp.sofipo_id = s.id AND sp.plazo = %s
                ORDER BY sp.fecha_actualizacion DESC
                LIMIT 1
            ) mejor_plazo ON true
            ORDER BY mejor_plazo.tasa DESC
            LIMIT %s
        """, (plazo, limit))
        rows = cur.fetchall()

    return [SofipoResponse(**row) for row in rows]


@router.get("/{sofipo_id}", response_model=SofipoResponse)
def obtener_sofipo(
    sofipo_id: int,
    db: psycopg.Connection = Depends(get_db),
):
    """Obtiene una SOFIPO por su ID."""
    with db.cursor() as cur:
        cur.execute("""
            SELECT id, nombre, gat_nominal, gat_real, fecha_actualizacion
            FROM sofipos
            WHERE id = %s
        """, (sofipo_id,))
        row = cur.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="SOFIPO no encontrada")

    return SofipoResponse(**row)
