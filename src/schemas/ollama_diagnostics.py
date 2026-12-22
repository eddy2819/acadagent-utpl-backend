from pydantic import BaseModel

from src.ai.observability.ollama import OperationMetrics
from src.schemas.ai_ollama import OllamaRunningModel, OllamaVerificationReport


class OllamaDiagnostics(BaseModel):
    verification: OllamaVerificationReport
    running: list[OllamaRunningModel] | None
    running_error: str | None
    concurrency_limit: int
    active: int
    waiting: int
    worker_http_metrics: dict[str, OperationMetrics] | None
