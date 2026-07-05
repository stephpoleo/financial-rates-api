"""
Scheduler para ejecutar collectors diariamente.

Usa APScheduler con zona horaria de México.
"""

from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

from app.config import settings


scheduler = BackgroundScheduler()


def run_etf_collector():
    """Ejecuta el collector de ETFs."""
    from app.collectors.etf_collector import ETFCollector

    logger.info("Iniciando recopilación programada de ETFs...")
    try:
        collector = ETFCollector()
        count = collector.collect()
        logger.info(f"Recopilación de ETFs completada: {count} guardados")
    except Exception as e:
        logger.exception(f"Error en recopilación de ETFs: {e}")


def run_cetes_collector():
    """Ejecuta el collector de CETES."""
    from app.collectors.banxico_collector import BanxicoCollector

    logger.info("Iniciando recopilación programada de CETES...")
    try:
        collector = BanxicoCollector()
        count = collector.collect()
        logger.info(f"Recopilación de CETES completada: {count} guardados")
    except Exception as e:
        logger.exception(f"Error en recopilación de CETES: {e}")


def run_sofipo_collector():
    """Ejecuta el collector de SOFIPOs."""
    from app.collectors.sofipo_scraper import SofipoScraper

    logger.info("Iniciando recopilación programada de SOFIPOs...")
    try:
        scraper = SofipoScraper()
        count = scraper.collect()
        logger.info(f"Recopilación de SOFIPOs completada: {count} guardados")
    except Exception as e:
        logger.exception(f"Error en recopilación de SOFIPOs: {e}")


def run_tipo_cambio_collector():
    """Ejecuta el collector de tipo de cambio (FIX). Job separado de CETES
    para que una falla en esta serie no bloquee la recopilación de CETES."""
    from app.collectors.banxico_collector import BanxicoCollector

    logger.info("Iniciando recopilación programada de tipo de cambio...")
    try:
        collector = BanxicoCollector()
        count = collector.collect_tipo_cambio()
        logger.info(f"Recopilación de tipo de cambio completada: {count} guardados")
    except Exception as e:
        logger.exception(f"Error en recopilación de tipo de cambio: {e}")


def run_inflacion_collector():
    """Ejecuta el collector de inflación (UDI/INPC). Job separado de CETES
    por la misma razón que el de tipo de cambio."""
    from app.collectors.banxico_collector import BanxicoCollector

    logger.info("Iniciando recopilación programada de inflación...")
    try:
        collector = BanxicoCollector()
        count = collector.collect_inflacion()
        logger.info(f"Recopilación de inflación completada: {count} guardados")
    except Exception as e:
        logger.exception(f"Error en recopilación de inflación: {e}")


def init_scheduler():
    """Inicializa y configura el scheduler."""
    if not settings.ENABLE_SCHEDULER:
        logger.info("Scheduler deshabilitado por configuración")
        return

    # ETFs: 7:00 AM México (después de apertura de mercados asiáticos, antes de US)
    scheduler.add_job(
        run_etf_collector,
        CronTrigger(hour=7, minute=0, timezone="America/Mexico_City"),
        id="etf_collector",
        name="Recopilación diaria de ETFs",
        replace_existing=True,
    )

    # CETES: 10:00 AM México (después de publicación de Banxico)
    scheduler.add_job(
        run_cetes_collector,
        CronTrigger(hour=10, minute=0, timezone="America/Mexico_City"),
        id="cetes_collector",
        name="Recopilación diaria de CETES",
        replace_existing=True,
    )

    # SOFIPOs: 12:00 PM México
    scheduler.add_job(
        run_sofipo_collector,
        CronTrigger(hour=12, minute=0, timezone="America/Mexico_City"),
        id="sofipo_collector",
        name="Recopilación diaria de SOFIPOs",
        replace_existing=True,
    )

    # Tipo de cambio: 10:05 AM México (misma fuente que CETES, job separado
    # para que una falla aquí no bloquee la recopilación de CETES)
    scheduler.add_job(
        run_tipo_cambio_collector,
        CronTrigger(hour=10, minute=5, timezone="America/Mexico_City"),
        id="tipo_cambio_collector",
        name="Recopilación diaria de tipo de cambio",
        replace_existing=True,
    )

    # Inflación (UDI/INPC): 10:10 AM México
    scheduler.add_job(
        run_inflacion_collector,
        CronTrigger(hour=10, minute=10, timezone="America/Mexico_City"),
        id="inflacion_collector",
        name="Recopilación diaria de inflación",
        replace_existing=True,
    )

    scheduler.start()
    logger.info("Scheduler iniciado con 5 jobs programados")

    # Log próximas ejecuciones
    for job in scheduler.get_jobs():
        next_run = job.next_run_time
        logger.info(f"  - {job.name}: próxima ejecución {next_run}")


def shutdown_scheduler():
    """Detiene el scheduler."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler detenido")
