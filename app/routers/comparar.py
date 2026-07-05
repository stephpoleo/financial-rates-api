"""Router de API para comparación de instrumentos."""

from pydantic import BaseModel
from fastapi import APIRouter, Depends
import psycopg

from app.database import get_db


class CeteComparacion(BaseModel):
    """CETE para comparación."""
    plazo: int
    tasa: float
    fecha: str


class SofipoComparacion(BaseModel):
    """SOFIPO para comparación."""
    nombre: str
    tasa: float
    plazo: int


class FondoComparacion(BaseModel):
    """Fondo/ETF para comparación."""
    ticker: str
    nombre: str
    precio: float | None
    rendimiento_ytd: float | None


class MejorCete(BaseModel):
    """Mejor CETE."""
    plazo: int
    tasa: float


class MejorSofipo(BaseModel):
    """Mejor SOFIPO."""
    nombre: str
    tasa: float
    plazo: int


class MejorFondo(BaseModel):
    """Mejor Fondo."""
    ticker: str
    rendimiento_ytd: float | None


class ResumenComparacion(BaseModel):
    """Resumen de la comparación."""
    mejor_cete: MejorCete | None
    mejor_sofipo: MejorSofipo | None
    mejor_fondo: MejorFondo | None
    nota: str


class ComparacionResponse(BaseModel):
    """Respuesta del endpoint de comparación."""
    cetes: list[CeteComparacion]
    sofipos_top: list[SofipoComparacion]
    fondos_top: list[FondoComparacion]
    resumen: ResumenComparacion


router = APIRouter(prefix="/comparar", tags=["Comparación"])

# Plazo usado para comparar SOFIPOs entre sí (la fuente no publica GAT nominal
# por institución, solo tasa por plazo consolidado; 365 es el más comparable
# a un rendimiento anualizado)
SOFIPO_COMPARAR_PLAZO = 365


@router.get("", response_model=ComparacionResponse)
def comparar_instrumentos(db: psycopg.Connection = Depends(get_db)):
    """
    Compara rendimientos actuales de CETES, SOFIPOs y ETFs.

    Retorna un resumen de los mejores instrumentos en cada categoría.
    """
    with db.cursor() as cur:
        # Obtener CETES actuales
        cur.execute("""
            SELECT DISTINCT ON (plazo) plazo, tasa, fecha_subasta
            FROM cetes
            ORDER BY plazo, fecha_subasta DESC
        """)
        cetes = cur.fetchall()

        # Obtener top 5 SOFIPOs por tasa del plazo de referencia
        cur.execute("""
            SELECT s.nombre, mejor_plazo.tasa, mejor_plazo.plazo
            FROM sofipos s
            JOIN LATERAL (
                SELECT tasa, plazo
                FROM sofipo_plazos sp
                WHERE sp.sofipo_id = s.id AND sp.plazo = %s
                ORDER BY sp.fecha_actualizacion DESC
                LIMIT 1
            ) mejor_plazo ON true
            ORDER BY mejor_plazo.tasa DESC
            LIMIT 5
        """, (SOFIPO_COMPARAR_PLAZO,))
        sofipos = cur.fetchall()

        # Obtener top 5 ETFs por rendimiento
        cur.execute("""
            SELECT ticker, nombre, precio_actual, rendimiento_ytd
            FROM fondos_etfs
            WHERE precio_actual IS NOT NULL
            ORDER BY rendimiento_ytd DESC NULLS LAST
            LIMIT 5
        """)
        fondos = cur.fetchall()

    # Calcular mejor opción
    mejor_cete = max(cetes, key=lambda x: float(x["tasa"])) if cetes else None
    mejor_sofipo = sofipos[0] if sofipos else None
    mejor_fondo = fondos[0] if fondos else None

    return {
        "cetes": [
            {
                "plazo": c["plazo"],
                "tasa": float(c["tasa"]),
                "fecha": str(c["fecha_subasta"]),
            }
            for c in cetes
        ],
        "sofipos_top": [
            {
                "nombre": s["nombre"],
                "tasa": float(s["tasa"]),
                "plazo": s["plazo"],
            }
            for s in sofipos
        ],
        "fondos_top": [
            {
                "ticker": f["ticker"],
                "nombre": f["nombre"],
                "precio": float(f["precio_actual"]) if f["precio_actual"] else None,
                "rendimiento_ytd": float(f["rendimiento_ytd"]) if f["rendimiento_ytd"] else None,
            }
            for f in fondos
        ],
        "resumen": {
            "mejor_cete": {
                "plazo": mejor_cete["plazo"],
                "tasa": float(mejor_cete["tasa"]),
            } if mejor_cete else None,
            "mejor_sofipo": {
                "nombre": mejor_sofipo["nombre"],
                "tasa": float(mejor_sofipo["tasa"]),
                "plazo": mejor_sofipo["plazo"],
            } if mejor_sofipo else None,
            "mejor_fondo": {
                "ticker": mejor_fondo["ticker"],
                "rendimiento_ytd": float(mejor_fondo["rendimiento_ytd"]) if mejor_fondo and mejor_fondo["rendimiento_ytd"] else None,
            } if mejor_fondo else None,
            "nota": "CETES y SOFIPOs son inversiones de bajo riesgo. ETFs tienen mayor riesgo pero potencialmente mayor rendimiento.",
        },
    }
