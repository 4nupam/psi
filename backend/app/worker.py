"""Durable PostgreSQL-backed ingestion worker process."""

import asyncio
import logging
import signal

from app.core.config import get_settings
from app.core.db import dispose_engine, get_session_factory
from app.core.logging import configure_logging
from app.modules.ingestion.processor import DocumentIngestionProcessor
from app.modules.jobs.repository import JobRepository

logger = logging.getLogger("app.worker")


async def process_next_job(
    processor: DocumentIngestionProcessor | None = None,
) -> bool:
    """Claim and process a single queued job. Returns True if a job was processed."""
    factory = get_session_factory()
    async with factory() as session:
        job = await JobRepository(session).claim_next_queued_job()
        if job is None:
            await session.rollback()
            return False
        job_id = job.id
        org_id = job.organization_id
        doc_id = job.document_id
        await session.commit()

    proc = processor or DocumentIngestionProcessor()
    async with factory() as session:
        await proc.process_job(
            session,
            job_id=job_id,
            organization_id=org_id,
            document_id=doc_id,
        )
    return True


async def run_worker_loop() -> None:
    """Continuously poll for queued ingestion jobs until stopped."""
    settings = get_settings()
    configure_logging(settings.log_level)
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    logger.info("Ingestion worker started (poll=%.1fs)", settings.worker_poll_interval_seconds)
    processor = DocumentIngestionProcessor()

    try:
        while not stop_event.is_set():
            did_work = await process_next_job(processor)
            if not did_work:
                try:
                    await asyncio.wait_for(
                        stop_event.wait(),
                        timeout=settings.worker_poll_interval_seconds,
                    )
                except TimeoutError:
                    continue
    finally:
        await dispose_engine()
        logger.info("Ingestion worker stopped")


if __name__ == "__main__":
    asyncio.run(run_worker_loop())
