"""
Smoke tests para el wiring del scheduler.

Estos tests existen específicamente porque app/scheduler.py alguna vez
importó una clase que no existía (`CetesCollector` en vez de
`BanxicoCollector`), y el `except Exception` de cada runner lo tragó en
silencio: el job de CETES nunca corrió y nadie se enteró. Verifican que
cada runner efectivamente invoca el `collect()` de su collector real, no
solo que "no truena".
"""

from unittest.mock import MagicMock, patch

from app import scheduler


class TestSchedulerWiring:
    """Verifica que cada runner del scheduler importa y llama al collector correcto."""

    def test_run_cetes_collector_calls_banxico_collector(self):
        with patch("app.collectors.banxico_collector.BanxicoCollector") as mock_cls:
            mock_cls.return_value.collect.return_value = 4
            scheduler.run_cetes_collector()

        mock_cls.return_value.collect.assert_called_once()

    def test_run_sofipo_collector_calls_sofipo_scraper(self):
        with patch("app.collectors.sofipo_scraper.SofipoScraper") as mock_cls:
            mock_cls.return_value.collect.return_value = 10
            scheduler.run_sofipo_collector()

        mock_cls.return_value.collect.assert_called_once()

    def test_run_etf_collector_calls_etf_collector(self):
        with patch("app.collectors.etf_collector.ETFCollector") as mock_cls:
            mock_cls.return_value.collect.return_value = 25
            scheduler.run_etf_collector()

        mock_cls.return_value.collect.assert_called_once()

    def test_run_tipo_cambio_collector_calls_banxico_collector(self):
        with patch("app.collectors.banxico_collector.BanxicoCollector") as mock_cls:
            mock_cls.return_value.collect_tipo_cambio.return_value = 1
            scheduler.run_tipo_cambio_collector()

        mock_cls.return_value.collect_tipo_cambio.assert_called_once()

    def test_run_inflacion_collector_calls_banxico_collector(self):
        with patch("app.collectors.banxico_collector.BanxicoCollector") as mock_cls:
            mock_cls.return_value.collect_inflacion.return_value = 1
            scheduler.run_inflacion_collector()

        mock_cls.return_value.collect_inflacion.assert_called_once()

    def test_init_scheduler_registers_five_jobs(self):
        with patch.object(scheduler.settings, "ENABLE_SCHEDULER", True):
            scheduler.scheduler = MagicMock()
            scheduler.init_scheduler()

            assert scheduler.scheduler.add_job.call_count == 5
            job_ids = {call.kwargs["id"] for call in scheduler.scheduler.add_job.call_args_list}
            assert job_ids == {
                "etf_collector",
                "cetes_collector",
                "sofipo_collector",
                "tipo_cambio_collector",
                "inflacion_collector",
            }

    def test_init_scheduler_disabled_registers_nothing(self):
        with patch.object(scheduler.settings, "ENABLE_SCHEDULER", False):
            scheduler.scheduler = MagicMock()
            scheduler.init_scheduler()

            scheduler.scheduler.add_job.assert_not_called()
