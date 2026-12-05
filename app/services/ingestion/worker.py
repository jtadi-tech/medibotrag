"""Background ingestion worker (PostgreSQL queue, in-process)."""

from __future__ import annotations

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

from app.core import config
from app.core.config import Settings
from app.db.session import get_session_factory
from app.services.ingestion.jobs import claim_next_job, recover_stale_jobs
from app.services.ingestion.processor import process_ingestion_job

logger = logging.getLogger(__name__)


class IngestionWorker:
    def __init__(self, app_settings: Settings | None = None) -> None:
        self._settings = app_settings or config.settings
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ingestion")

    async def start(self) -> None:
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop(), name="ingestion-worker")
        logger.info("Ingestion worker started")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            await self._task
        self._executor.shutdown(wait=True, cancel_futures=False)
        logger.info("Ingestion worker stopped")

    async def _run_loop(self) -> None:
        await asyncio.to_thread(self._recover_once)
        while not self._stop_event.is_set():
            await asyncio.to_thread(self._process_once)
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self._settings.ingestion_poll_interval_seconds,
                )
            except TimeoutError:
                continue

    def _recover_once(self) -> None:
        session = get_session_factory()()
        try:
            count = recover_stale_jobs(session, app_settings=self._settings)
            if count:
                logger.info("Recovered %s stale ingestion job(s)", count)
        finally:
            session.close()

    def _process_once(self) -> None:
        session = get_session_factory()()
        try:
            job = claim_next_job(session)
        finally:
            session.close()
        if job is None:
            return
        future = self._executor.submit(process_ingestion_job, job.id)
        future.result()