"""Ingestion service errors."""


class IngestionServiceError(ValueError):
    """Base ingestion error with a safe user-facing message."""


class ActiveIngestionJobError(IngestionServiceError):
    """Document already has a queued or processing job."""


class DocumentNotIngestibleError(IngestionServiceError):
    """Document cannot be ingested in its current state."""