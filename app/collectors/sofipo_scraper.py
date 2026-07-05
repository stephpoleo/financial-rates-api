"""
Scraper para obtener rendimientos de SOFIPOs desde Tasas.mx

Las SOFIPOs (Sociedades Financieras Populares) son instituciones de ahorro
reguladas que ofrecen rendimientos generalmente más altos que los bancos.

Tasas.mx publica una tabla consolidada por plazo (todas las instituciones
en una sola página) en /plazo/{dias}. Estos plazos son los que usa el sitio
y no coinciden exactamente con los de CETES (30 días en vez de 28, 365 en
vez de 364) — se guardan tal cual los publica la fuente en vez de forzar
que calcen con CETES, para no falsear el plazo real.
"""

import time
from datetime import date
from decimal import Decimal, InvalidOperation

import requests
from bs4 import BeautifulSoup
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.database import get_connection


BASE_URL = "https://www.tasas.mx"

# Plazos publicados por tasas.mx (no calzan 1:1 con los de CETES, ver docstring)
PLAZOS_URLS = {
    30: f"{BASE_URL}/plazo/30",
    91: f"{BASE_URL}/plazo/91",
    182: f"{BASE_URL}/plazo/182",
    365: f"{BASE_URL}/plazo/365",
}

# Solo nos interesan instituciones etiquetadas como SOFIPO en el sitio
# (la tabla también incluye Cetes/Gobierno y en ocasiones bancos)
TIPO_SOFIPO = "SOFIPO"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "es-MX,es;q=0.9,en;q=0.8",
}


class SofipoScraper:
    """Scraper para datos de SOFIPOs."""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    @retry(
        retry=retry_if_exception_type(requests.RequestException),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _get(self, url: str) -> requests.Response:
        response = self.session.get(url, timeout=30)
        response.raise_for_status()
        return response

    def fetch_page(self, url: str) -> str | None:
        """
        Obtiene el HTML de una página, con reintentos ante fallas transitorias.

        Args:
            url: URL a consultar

        Returns:
            HTML de la página o None si falla tras los reintentos
        """
        try:
            logger.debug(f"Obteniendo: {url}")
            response = self._get(url)
            return response.text
        except requests.RequestException as e:
            logger.error(f"Error obteniendo {url} tras reintentos: {e}")
            return None

    def parse_decimal(self, text: str) -> Decimal | None:
        """Convierte texto a Decimal, manejando formatos varios."""
        if not text:
            return None

        # Limpiar texto
        text = text.strip().replace("%", "").replace(",", ".").strip()

        if not text or text == "-" or text == "N/A":
            return None

        try:
            return Decimal(text)
        except InvalidOperation:
            logger.warning(f"No se pudo parsear: '{text}'")
            return None

    def parse_plazo_page(self, html: str) -> list[dict]:
        """
        Parsea la tabla consolidada de un plazo específico y extrae solo SOFIPOs.

        Estructura real de tasas.mx (verificada 2026-07-04): una <table> con
        <tbody><tr> por institución, columnas: Institución, Tipo (badge SOFIPO/
        Gobierno/etc.), Tasa del plazo, Cobertura, Fuente.

        Args:
            html: HTML de la página de un plazo (ej. /plazo/91)

        Returns:
            Lista de {"nombre": str, "tasa": Decimal} solo para filas tipo SOFIPO
        """
        soup = BeautifulSoup(html, "lxml")
        tabla = soup.find("table")

        if not tabla:
            logger.warning("No se encontró tabla de tasas en la página (posible cambio de estructura del sitio)")
            return []

        tbody = tabla.find("tbody")
        filas = tbody.find_all("tr") if tbody else tabla.find_all("tr")[1:]

        resultados = []
        for fila in filas:
            celdas = fila.find_all("td")
            if len(celdas) < 3:
                continue

            try:
                nombre = celdas[0].get_text(strip=True)

                tipo_span = celdas[1].find("span")
                tipo = tipo_span.get_text(strip=True) if tipo_span else celdas[1].get_text(strip=True)

                if tipo.strip().upper() != TIPO_SOFIPO:
                    continue

                tasa = self.parse_decimal(celdas[2].get_text(strip=True))

                if nombre and tasa is not None:
                    resultados.append({"nombre": nombre, "tasa": tasa})
            except Exception as e:
                logger.warning(f"Error parseando fila de SOFIPO: {e}")
                continue

        return resultados

    def save_to_db(self, plazo_resultados: dict[int, list[dict]], fecha: date) -> int:
        """
        Guarda las tasas de SOFIPOs por plazo en la base de datos.

        Mantiene actualizada la tabla maestro `sofipos` (una fila por
        institución y fecha) y llena `sofipo_plazos` con la tasa de cada
        plazo, usando upsert para no duplicar si el job corre más de una
        vez el mismo día.

        Args:
            plazo_resultados: {plazo: [{"nombre": ..., "tasa": ...}, ...]}
            fecha: fecha de actualización a usar para todos los registros

        Returns:
            Número de registros de plazo insertados/actualizados
        """
        if not plazo_resultados:
            return 0

        procesados = 0

        with get_connection() as conn:
            with conn.cursor() as cur:
                for plazo, sofipos in plazo_resultados.items():
                    for sofipo in sofipos:
                        try:
                            cur.execute(
                                """
                                INSERT INTO sofipos (nombre, fecha_actualizacion)
                                VALUES (%s, %s)
                                ON CONFLICT (nombre, fecha_actualizacion) DO UPDATE
                                    SET nombre = EXCLUDED.nombre
                                RETURNING id
                                """,
                                (sofipo["nombre"], fecha),
                            )
                            sofipo_id = cur.fetchone()["id"]

                            cur.execute(
                                """
                                INSERT INTO sofipo_plazos (sofipo_id, plazo, tasa, fecha_actualizacion)
                                VALUES (%s, %s, %s, %s)
                                ON CONFLICT (sofipo_id, plazo, fecha_actualizacion) DO UPDATE
                                    SET tasa = EXCLUDED.tasa
                                """,
                                (sofipo_id, plazo, sofipo["tasa"], fecha),
                            )

                            procesados += 1
                        except Exception as e:
                            logger.error(f"Error guardando SOFIPO {sofipo.get('nombre')} plazo {plazo}: {e}")
                            conn.rollback()
                            continue

                conn.commit()

        logger.info(f"SOFIPOs: {procesados} registros de plazo guardados")
        return procesados

    def collect(self) -> int:
        """
        Recopila las tasas de SOFIPOs de tasas.mx para todos los plazos publicados.

        Si un plazo falla (red o cambio de estructura), se omite ese plazo y
        se registra un error — nunca se insertan datos fabricados para
        cubrir la falla; el dato previo en la base queda con su fecha vieja,
        visible como tal.

        Returns:
            Total de registros de plazo guardados en esta corrida
        """
        logger.info("Iniciando recopilación de SOFIPOs...")
        fecha_hoy = date.today()
        plazo_resultados: dict[int, list[dict]] = {}

        for i, (plazo, url) in enumerate(PLAZOS_URLS.items()):
            if i > 0:
                time.sleep(1.5)  # rate limiting entre requests a tasas.mx

            html = self.fetch_page(url)
            if html is None:
                logger.error(f"No se pudo obtener SOFIPOs para plazo {plazo} (falla de red)")
                continue

            datos = self.parse_plazo_page(html)
            if not datos:
                logger.error(
                    f"Sin datos de SOFIPOs para plazo {plazo} — posible cambio de estructura en tasas.mx"
                )
                continue

            plazo_resultados[plazo] = datos
            logger.info(f"SOFIPOs plazo {plazo}: {len(datos)} instituciones encontradas")

        if not plazo_resultados:
            logger.error("No se pudo recopilar ningún dato de SOFIPOs en esta corrida")
            return 0

        return self.save_to_db(plazo_resultados, fecha_hoy)


def run_scraper():
    """Ejecuta el scraper de SOFIPOs."""
    try:
        scraper = SofipoScraper()
        scraper.collect()
    except Exception as e:
        logger.exception(f"Error ejecutando scraper: {e}")


if __name__ == "__main__":
    run_scraper()
