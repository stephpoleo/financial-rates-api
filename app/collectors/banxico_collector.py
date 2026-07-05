"""
Collector para obtener tasas de CETES, tipo de cambio e inflación desde la
API de Banxico SIE.

Series de CETES:
- SF43936: CETES 28 días
- SF43939: CETES 91 días
- SF43942: CETES 182 días
- SF43945: CETES 364 días

Series de tipo de cambio e inflación (verificadas contra la API en vivo el
2026-07-04, confirmando el campo "titulo" de cada serie):
- SF43718: Tipo de cambio FIX (pesos por dólar)
- SP68257: Valor de UDIS
- SP1: INPC, Índice general nacional

Nota: el INPC se publica con menor frecuencia que el tipo de cambio (no es
diario), por lo que su collector usa una ventana de días más amplia por
default para asegurar capturar al menos un dato.
"""

from datetime import datetime, timedelta
from decimal import Decimal

import requests
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import settings
from app.database import get_connection


# Series de CETES en Banxico SIE
CETES_SERIES = {
    28: "SF43936",
    91: "SF43939",
    182: "SF43942",
    364: "SF43945",
}

# Series de tipo de cambio e inflación en Banxico SIE
FX_SERIE = "SF43718"
UDI_SERIE = "SP68257"
INPC_SERIE = "SP1"

BASE_URL = "https://www.banxico.org.mx/SieAPIRest/service/v1/series"


class BanxicoCollector:
    """Recopilador de datos de CETES desde Banxico."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or settings.BANXICO_API_KEY
        if not self.api_key:
            raise ValueError("BANXICO_API_KEY no configurada")

        self.headers = {
            "Bmx-Token": self.api_key,
            "Accept": "application/json",
        }

    @retry(
        retry=retry_if_exception_type(requests.RequestException),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _get(self, url: str) -> requests.Response:
        response = requests.get(url, headers=self.headers, timeout=30)
        response.raise_for_status()
        return response

    def fetch_serie(self, serie_id: str, dias: int = 30) -> list[dict]:
        """
        Obtiene datos de una serie de Banxico, con reintentos ante fallas transitorias.

        Args:
            serie_id: ID de la serie (ej: SF43936)
            dias: Días hacia atrás para consultar

        Returns:
            Lista de registros con fecha y valor
        """
        fecha_fin = datetime.now()
        fecha_inicio = fecha_fin - timedelta(days=dias)

        url = f"{BASE_URL}/{serie_id}/datos/{fecha_inicio:%Y-%m-%d}/{fecha_fin:%Y-%m-%d}"

        logger.debug(f"Consultando Banxico: {url}")

        response = self._get(url)

        data = response.json()

        # Extraer datos de la respuesta
        series = data.get("bmx", {}).get("series", [])
        if not series:
            logger.warning(f"No hay datos para serie {serie_id}")
            return []

        datos = series[0].get("datos", [])
        return datos

    def fetch_all_cetes(self, dias: int = 30) -> dict[int, list[dict]]:
        """
        Obtiene datos de todas las series de CETES.

        Returns:
            Diccionario {plazo: [datos]}
        """
        resultados = {}

        for plazo, serie_id in CETES_SERIES.items():
            try:
                datos = self.fetch_serie(serie_id, dias)
                resultados[plazo] = datos
                logger.info(f"CETES {plazo} días: {len(datos)} registros obtenidos")
            except requests.RequestException as e:
                logger.error(f"Error obteniendo CETES {plazo} días: {e}")
                resultados[plazo] = []

        return resultados

    def save_to_db(self, plazo: int, datos: list[dict]) -> int:
        """
        Guarda los datos de CETES en la base de datos.

        Args:
            plazo: Plazo en días (28, 91, 182, 364)
            datos: Lista de registros de Banxico

        Returns:
            Número de registros insertados
        """
        if not datos:
            return 0

        insertados = 0

        with get_connection() as conn:
            with conn.cursor() as cur:
                for registro in datos:
                    # Parsear fecha (formato: dd/mm/yyyy)
                    fecha_str = registro.get("fecha", "")
                    valor_str = registro.get("dato", "")

                    if not fecha_str or valor_str == "N/E":
                        continue

                    try:
                        fecha = datetime.strptime(fecha_str, "%d/%m/%Y").date()
                        tasa = Decimal(valor_str)
                    except (ValueError, TypeError) as e:
                        logger.warning(f"Error parseando registro: {registro} - {e}")
                        continue

                    # Insertar con ON CONFLICT para evitar duplicados
                    try:
                        cur.execute("""
                            INSERT INTO cetes (plazo, tasa, fecha_subasta)
                            VALUES (%s, %s, %s)
                            ON CONFLICT (plazo, fecha_subasta) DO NOTHING
                        """, (plazo, tasa, fecha))

                        if cur.rowcount > 0:
                            insertados += 1
                    except Exception as e:
                        logger.error(f"Error insertando CETES: {e}")
                        conn.rollback()
                        continue

                conn.commit()

        logger.info(f"CETES {plazo} días: {insertados} registros nuevos insertados")
        return insertados

    def collect(self, dias: int = 30) -> int:
        """
        Recopila y guarda todos los datos de CETES.

        Args:
            dias: Días hacia atrás para consultar

        Returns:
            Total de registros insertados
        """
        logger.info("Iniciando recopilación de CETES...")

        todos_los_datos = self.fetch_all_cetes(dias)
        total_insertados = 0

        for plazo, datos in todos_los_datos.items():
            insertados = self.save_to_db(plazo, datos)
            total_insertados += insertados

        logger.info(f"Recopilación de CETES completada: {total_insertados} registros nuevos")
        return total_insertados

    def save_tipo_cambio(self, datos: list[dict]) -> int:
        """Guarda el tipo de cambio FIX en la tabla tipo_cambio (upsert por fecha)."""
        if not datos:
            return 0

        procesados = 0

        with get_connection() as conn:
            with conn.cursor() as cur:
                for registro in datos:
                    fecha_str = registro.get("fecha", "")
                    valor_str = registro.get("dato", "")

                    if not fecha_str or valor_str == "N/E":
                        continue

                    try:
                        fecha = datetime.strptime(fecha_str, "%d/%m/%Y").date()
                        valor = Decimal(valor_str)
                    except (ValueError, TypeError) as e:
                        logger.warning(f"Error parseando registro de tipo de cambio: {registro} - {e}")
                        continue

                    try:
                        cur.execute("""
                            INSERT INTO tipo_cambio (valor, fecha)
                            VALUES (%s, %s)
                            ON CONFLICT (fecha) DO UPDATE SET valor = EXCLUDED.valor
                        """, (valor, fecha))
                        procesados += 1
                    except Exception as e:
                        logger.error(f"Error insertando tipo de cambio: {e}")
                        conn.rollback()
                        continue

                conn.commit()

        logger.info(f"Tipo de cambio: {procesados} registros guardados")
        return procesados

    def collect_tipo_cambio(self, dias: int = 30) -> int:
        """Recopila y guarda el tipo de cambio FIX (USD/MXN)."""
        logger.info("Iniciando recopilación de tipo de cambio...")
        try:
            datos = self.fetch_serie(FX_SERIE, dias)
        except requests.RequestException as e:
            logger.error(f"Error obteniendo tipo de cambio: {e}")
            return 0

        return self.save_tipo_cambio(datos)

    def fetch_inflacion(self, dias: int = 60) -> dict[str, dict]:
        """
        Obtiene UDI e INPC y los combina por fecha.

        El INPC se publica con menor frecuencia que el tipo de cambio, por
        eso el default de `dias` es mayor que en `fetch_serie`/CETES/FX.

        Returns:
            Diccionario {fecha_str: {"udi": Decimal | None, "inpc": Decimal | None}}
        """
        combinados: dict[str, dict] = {}

        try:
            datos_udi = self.fetch_serie(UDI_SERIE, dias)
            for registro in datos_udi:
                fecha_str = registro.get("fecha", "")
                if fecha_str:
                    combinados.setdefault(fecha_str, {})["udi"] = registro.get("dato")
        except requests.RequestException as e:
            logger.error(f"Error obteniendo UDI: {e}")

        try:
            datos_inpc = self.fetch_serie(INPC_SERIE, dias)
            for registro in datos_inpc:
                fecha_str = registro.get("fecha", "")
                if fecha_str:
                    combinados.setdefault(fecha_str, {})["inpc"] = registro.get("dato")
        except requests.RequestException as e:
            logger.error(f"Error obteniendo INPC: {e}")

        return combinados

    def save_inflacion(self, combinados: dict[str, dict]) -> int:
        """Guarda UDI/INPC combinados por fecha en la tabla inflacion (upsert por fecha)."""
        if not combinados:
            return 0

        procesados = 0

        with get_connection() as conn:
            with conn.cursor() as cur:
                for fecha_str, valores in combinados.items():
                    udi_str = valores.get("udi")
                    inpc_str = valores.get("inpc")

                    if not udi_str and not inpc_str:
                        continue
                    if udi_str == "N/E":
                        udi_str = None
                    if inpc_str == "N/E":
                        inpc_str = None

                    try:
                        fecha = datetime.strptime(fecha_str, "%d/%m/%Y").date()
                        udi = Decimal(udi_str) if udi_str else None
                        inpc = Decimal(inpc_str) if inpc_str else None
                    except (ValueError, TypeError) as e:
                        logger.warning(f"Error parseando registro de inflación en {fecha_str}: {e}")
                        continue

                    try:
                        cur.execute("""
                            INSERT INTO inflacion (udi, inpc, fecha)
                            VALUES (%s, %s, %s)
                            ON CONFLICT (fecha) DO UPDATE
                                SET udi = COALESCE(EXCLUDED.udi, inflacion.udi),
                                    inpc = COALESCE(EXCLUDED.inpc, inflacion.inpc)
                        """, (udi, inpc, fecha))
                        procesados += 1
                    except Exception as e:
                        logger.error(f"Error insertando inflación: {e}")
                        conn.rollback()
                        continue

                conn.commit()

        logger.info(f"Inflación: {procesados} registros guardados")
        return procesados

    def collect_inflacion(self, dias: int = 60) -> int:
        """Recopila y guarda UDI e INPC."""
        logger.info("Iniciando recopilación de inflación (UDI/INPC)...")
        combinados = self.fetch_inflacion(dias)
        return self.save_inflacion(combinados)


def run_collector():
    """Ejecuta el collector de CETES."""
    try:
        collector = BanxicoCollector()
        collector.collect()
    except ValueError as e:
        logger.error(f"Error de configuración: {e}")
    except Exception as e:
        logger.exception(f"Error ejecutando collector: {e}")


if __name__ == "__main__":
    run_collector()
