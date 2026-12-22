"""Operational Gemini validation for AcadAgent UTPL."""

import argparse
import asyncio
import json
import sys

from sqlalchemy.orm import Session, sessionmaker

from src.ai.configuration.gemini_validation import (
    VALIDATION_CASES,
)
from src.ai.exceptions import AIError
from src.ai.execution.concurrency import (
    AIConcurrencyController,
)
from src.ai.providers.gemini.provider import GeminiProvider
from src.config import get_settings
from src.db.session import get_engine
from src.integrations.gemini_client import GeminiClient
from src.integrations.ollama_client import OllamaClient
from src.services.ai.gemini_publication import (
    GeminiPublicationService,
)
from src.services.ai.gemini_validation_service import (
    GeminiValidationService,
)
from src.services.ai.institutional_diagnostics import (
    check_providers,
    inspect_catalog,
)
from src.services.ai.ollama_service import OllamaService


def print_json(data: dict) -> None:
    print(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=("Validación operativa de Gemini con datos académicos sintéticos.")
    )

    parser.add_argument(
        "--publish",
        action="store_true",
        help=(
            "Publicar las configuraciones si todas las validaciones son satisfactorias."
        ),
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=5,
        help="Segundos entre solicitudes.",
    )

    parser.add_argument(
        "--diagnostics-only",
        action="store_true",
        help="Consultar únicamente el diagnóstico institucional.",
    )

    return parser


def read_snapshot(
    sessions: sessionmaker[Session],
):
    with sessions() as db:
        return inspect_catalog(db)


async def run_diagnostics(
    *,
    sessions: sessionmaker[Session],
    gemini: GeminiClient,
):
    settings = get_settings()

    snapshot = await asyncio.to_thread(
        read_snapshot,
        sessions,
    )

    async with OllamaClient(settings) as local_client:
        ollama = OllamaService(
            client=local_client,
            settings=settings,
        )

        return await check_providers(
            snapshot,
            ollama,
            gemini,
        )


async def main() -> int:
    parser = build_parser()

    args = parser.parse_args()

    if args.publish and args.diagnostics_only:
        parser.error("--publish y --diagnostics-only son opciones incompatibles.")

    settings = get_settings()

    sessions = sessionmaker(
        bind=get_engine(),
        class_=Session,
        expire_on_commit=False,
        autoflush=False,
    )

    client = GeminiClient(settings=settings)

    concurrency = AIConcurrencyController(
        max_concurrent_requests=1,
        queue_timeout_ms=settings.ai_queue_timeout_ms,
    )

    provider = GeminiProvider(
        client=client,
        settings=settings,
        concurrency=concurrency,
    )

    try:
        if args.diagnostics_only:
            diagnostic = await run_diagnostics(
                sessions=sessions,
                gemini=client,
            )

            print_json(diagnostic.model_dump(mode="json"))

            return 0

        validation_service = GeminiValidationService(
            sessions=sessions,
            provider=provider,
            settings=settings,
        )

        print_json(
            {
                "event": "gemini_validation_started",
                "total_cases": len(VALIDATION_CASES),
                "publish_requested": args.publish,
            }
        )

        report = await validation_service.run(delay_seconds=args.delay)

        print_json(report.model_dump(mode="json"))

        if (
            not report.successful
            or not report.usage_complete
            or report.total_cases != len(VALIDATION_CASES)
        ):
            print_json(
                {
                    "event": "gemini_validation_failed",
                    "publication": "blocked",
                }
            )

            return 1

        if args.publish:
            publication_service = GeminiPublicationService(
                sessions=sessions,
                client=client,
            )

            publications = await publication_service.publish(report)

            print_json(
                {
                    "event": "gemini_publication_completed",
                    "configurations": [
                        item.model_dump(mode="json") for item in publications
                    ],
                }
            )

        diagnostic = await run_diagnostics(
            sessions=sessions,
            gemini=client,
        )

        print_json(
            {
                "event": "institutional_diagnostics",
                "catalog_consistent": (diagnostic.catalog_consistent),
                "ready_for_execution": (diagnostic.ready_for_execution),
                "versions_checked": (diagnostic.versions_checked),
                "history_issues": (diagnostic.history_issues),
                "roles": {
                    code.value: {
                        "model": role.model,
                        "published": role.published,
                        "live": role.live,
                        "issues": role.issues,
                    }
                    for code, role in diagnostic.roles.items()
                },
                "process_blockers": (diagnostic.process_blockers),
            }
        )

        if not diagnostic.catalog_consistent:
            return 1

        if args.publish and any(
            not role.published or role.live != "verified"
            for role in diagnostic.roles.values()
        ):
            return 1

        return 0

    except AIError as error:
        print_json(
            {
                "event": "gemini_operation_failed",
                "error_code": error.code,
            }
        )

        return 1

    except Exception as error:
        print_json(
            {
                "event": "unexpected_validation_error",
                "error_type": type(error).__name__,
            }
        )

        return 1

    finally:
        await provider.aclose()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
