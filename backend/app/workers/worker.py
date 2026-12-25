import logging
import time
from concurrent.futures import ThreadPoolExecutor

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.document import DocumentVersion, ProcessingStatus
from app.services.document_processor import process_document_version

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=get_settings().WORKER_CONCURRENCY)
QUEUE_KEY = "auditflow:extraction_queue"
PROCESSING_KEY = "auditflow:extraction_processing"
DEAD_LETTER_KEY = "auditflow:extraction_dlq"
MAX_RETRIES = 3


def _run_job_sync(version_id: str) -> None:
    db = SessionLocal()
    try:
        ver = db.get(DocumentVersion, version_id)
        if ver and ver.extraction_status in {
            ProcessingStatus.COMPLETED.value,
            ProcessingStatus.NEEDS_REVIEW.value,
        }:
            return
        process_document_version(db, version_id)
    finally:
        db.close()


def enqueue_extraction_job(version_id: str, synchronous: bool = False) -> None:
    """Enqueue document extraction via Redis if configured, else in-process worker."""
    if synchronous:
        _run_job_sync(version_id)
        return

    settings = get_settings()
    if settings.REDIS_URL:
        try:
            import redis

            client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=1)
            client.lpush(QUEUE_KEY, version_id)
            return
        except Exception as exc:
            logger.warning("Redis unavailable (%s), running in local threadpool.", exc)

    _executor.submit(_run_job_sync, version_id)


def _requeue_inflight_jobs(client) -> None:
    """Recover jobs left in PROCESSING_KEY if a previous worker crashed."""
    while True:
        raw = client.rpoplpush(PROCESSING_KEY, QUEUE_KEY)
        if not raw:
            break
        logger.warning("Recovered interrupted job %s back to main queue.", raw)


def run_worker_loop() -> None:
    """Reliable standalone worker using BRPOPLPUSH + ack + dead-letter queue."""
    settings = get_settings()
    if not settings.REDIS_URL:
        logger.error("REDIS_URL is not set; standalone worker requires Redis.")
        return

    import redis

    client = redis.from_url(settings.REDIS_URL)
    logger.info("AuditFlow AI reliable worker started, listening on %s", QUEUE_KEY)
    _requeue_inflight_jobs(client)

    while True:
        raw_item = None
        try:
            raw_item = client.brpoplpush(QUEUE_KEY, PROCESSING_KEY, timeout=5)
            if not raw_item:
                continue
            version_id = (
                raw_item.decode("utf-8") if isinstance(raw_item, bytes) else str(raw_item)
            )
            logger.info("Processing DocumentVersion %s", version_id)
            _run_job_sync(version_id)
            client.lrem(PROCESSING_KEY, 1, raw_item)
        except Exception as exc:
            logger.exception("Worker loop error: %s", exc)
            if raw_item is not None:
                version_id = (
                    raw_item.decode("utf-8") if isinstance(raw_item, bytes) else str(raw_item)
                )
                retry_key = f"auditflow:job_retries:{version_id}"
                attempts = client.incr(retry_key)
                client.expire(retry_key, 3600)
                client.lrem(PROCESSING_KEY, 1, raw_item)
                if attempts <= MAX_RETRIES:
                    client.lpush(QUEUE_KEY, raw_item)
                else:
                    client.lpush(DEAD_LETTER_KEY, raw_item)
                    logger.error(
                        "Moved DocumentVersion %s to DLQ after %s attempts.", version_id, attempts
                    )
            time.sleep(2)


def get_worker_queue_stats(client=None) -> dict:
    """Inspect Redis queue, inflight processing, and dead-letter depths safely."""
    settings = get_settings()
    if client is None and not settings.REDIS_URL:
        return {
            "redis_connected": False,
            "mode": "in_process_threadpool",
            "queued": 0,
            "processing": 0,
            "dead_letter": 0,
        }
    try:
        if client is None:
            import redis

            client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=1)
        client.ping()
        return {
            "redis_connected": True,
            "mode": "redis_reliable_worker",
            "queued": int(client.llen(QUEUE_KEY)),
            "processing": int(client.llen(PROCESSING_KEY)),
            "dead_letter": int(client.llen(DEAD_LETTER_KEY)),
        }
    except Exception as exc:
        return {
            "redis_connected": False,
            "mode": "redis_unreachable_fallback",
            "error": str(exc)[:200],
            "queued": 0,
            "processing": 0,
            "dead_letter": 0,
        }


def requeue_dead_letter_jobs(client=None, max_items: int = 50) -> int:
    """Requeue jobs from DEAD_LETTER_KEY back to QUEUE_KEY and reset retry counters."""
    settings = get_settings()
    if client is None:
        if not settings.REDIS_URL:
            return 0
        import redis

        client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=1)
    moved = 0
    for _ in range(max_items):
        raw = client.rpoplpush(DEAD_LETTER_KEY, QUEUE_KEY)
        if not raw:
            break
        vid = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        client.delete(f"auditflow:job_retries:{vid}")
        moved += 1
    return moved


if __name__ == "__main__":
    run_worker_loop()
