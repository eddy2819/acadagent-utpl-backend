"""Operational Gemini validation for AcadAgent UTPL."""

import argparse
import asyncio
import json
import sys

from sqlalchemy.orm import Session, sessionmaker

from src.ai.configuration.gemini_validation import (
    GEMINI_ROLES,
    VALIDATION_CASES,
    VALIDATION_CASE_CODES,
)

from src.enums import AIConfigurationCode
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
        description=(
            "Validación operativa e institucional de Gemini."
        )
    )

    parser.add_argument(
        "--publish",
        action="store_true",
        help=(
            "Publicar exclusivamente después de una "
            "validación completa y satisfactoria."
        ),
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=None,
        help="Segundos de espera entre casos.",
    )

    parser.add_argument(
        "--diagnostics-only",
        action="store_true",
        help="Consultar el diagnóstico institucional.",
    )

    parser.add_argument(
        "--list-cases",
        action="store_true",
        help="Listar los casos disponibles sin invocar Gemini.",
    )

    filters = parser.add_mutually_exclusive_group()

    filters.add_argument(
        "--model",
        type=str,
        default=None,
        help="Validar exclusivamente un modelo.",
    )

    filters.add_argument(
        "--role",
        type=str,
        choices=sorted(
            role.value
            for role in GEMINI_ROLES
        ),
        default=None,
        help="Validar exclusivamente un rol institucional.",
    )

    filters.add_argument(
        "--case",
        dest="case_code",
        type=str,
        choices=sorted(VALIDATION_CASE_CODES),
        default=None,
        help="Validar exclusivamente un caso.",
    )

    behaviour = parser.add_mutually_exclusive_group()

    behaviour.add_argument(
        "--continue-on-error",
        dest="continue_on_error",
        action="store_true",
        help="Continuar después de errores recuperables.",
    )

    behaviour.add_argument(
        "--fail-fast",
        dest="continue_on_error",
        action="store_false",
        help="Detenerse después del primer caso fallido.",
    )

    parser.set_defaults(
        continue_on_error=None,
    )

    return parser

def list_validation_cases() -> None:
    print_json(
        {
            "event": "gemini_validation_cases",
            "total_cases": len(VALIDATION_CASES),
            "items": [
                {
                    "case_code": case.code,
                    "role": case.role.value,
                }
                for case in VALIDATION_CASES
            ],
        }
    )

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

    filtered = any(
        value is not None
        for value in (
            args.model,
            args.role,
            args.case_code,
        )
    )

    if args.publish and filtered:
        parser.error(
            "--publish requiere una validación sin filtros."
        )

    if args.publish and args.diagnostics_only:
        parser.error(
            "--publish y --diagnostics-only son incompatibles."
        )

    if args.diagnostics_only and filtered:
        parser.error(
            "--diagnostics-only no admite filtros de generación."
        )

    if args.list_cases:
        if (
            args.publish
            or args.diagnostics_only
            or filtered
        ):
            parser.error(
                "--list-cases debe utilizarse individualmente."
            )

        list_validation_cases()

        return 0

    if args.delay is not None and not 0 <= args.delay <= 300:
        parser.error(
            "--delay debe encontrarse entre 0 y 300."
        )

    settings = get_settings()

    sessions = sessionmaker(
        bind=get_engine(),
        class_=Session,
        expire_on_commit=False,
        autoflush=False,
    )

    client = GeminiClient(
        settings=settings,
    )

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

            print_json(
                diagnostic.model_dump(
                    mode="json",
                )
            )

            return 0

        service = GeminiValidationService(
            sessions=sessions,
            provider=provider,
            settings=settings,
        )

        role = (
            AIConfigurationCode(args.role)
            if args.role
            else None
        )

        print_json(
            {
                "event": "gemini_validation_started",
                "available_cases": len(VALIDATION_CASES),
                "publish_requested": args.publish,
                "filters": {
                    "model": args.model,
                    "role": args.role,
                    "case": args.case_code,
                },
                "delay_seconds": (
                    args.delay
                    if args.delay is not None
                    else settings.ai_validation_delay_seconds
                ),
                "max_validation_retries": (
                    settings.ai_validation_max_retries
                ),
            }
        )

        report = await service.run(
            delay_seconds=args.delay,
            model=args.model,
            role=role,
            case_code=args.case_code,
            continue_on_recoverable_error=(
                args.continue_on_error
            ),
        )

        print_json(
            report.model_dump(
                mode="json",
            )
        )

        if (
            not report.successful
            or not report.usage_complete
        ):
            print_json(
                {
                    "event": "gemini_validation_failed",
                    "publication": "blocked",
                    "passed": report.passed,
                    "failed": report.failed,
                    "pending": report.pending,
                    "failed_cases": report.failed_cases,
                    "pending_cases": report.pending_cases,
                    "stop_reason": report.stop_reason,
                }
            )

            return 1

        if report.scope != "full":
            print_json(
                {
                    "event": "gemini_partial_validation_completed",
                    "scope": report.scope,
                    "successful": True,
                    "publication": "not_eligible",
                    "passed": report.passed,
                    "recovered_cases": report.recovered_cases,
                    "reported_tokens": report.reported_tokens,
                }
            )

            return 0

        GeminiPublicationService.validate_report(
            report,
        )

        print_json(
            {
                "event": "gemini_validation_completed",
                "successful": True,
                "passed": report.passed,
                "failed": report.failed,
                "pending": report.pending,
                "total_attempts": report.total_attempts,
                "total_retries": report.total_retries,
                "recovered_cases": report.recovered_cases,
                "reported_tokens": report.reported_tokens,
                "unreported_attempts": (
                    report.unreported_attempts
                ),
                "publication": (
                    "requested"
                    if args.publish
                    else "not_requested"
                ),
            }
        )

        if args.publish:
            publication_service = GeminiPublicationService(
                sessions=sessions,
                client=client,
            )

            publications = await publication_service.publish(
                report,
            )

            print_json(
                {
                    "event": "gemini_publication_completed",
                    "configurations": [
                        item.model_dump(
                            mode="json",
                        )
                        for item in publications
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
                "catalog_consistent": (
                    diagnostic.catalog_consistent
                ),
                "ready_for_execution": (
                    diagnostic.ready_for_execution
                ),
                "versions_checked": (
                    diagnostic.versions_checked
                ),
                "history_issues": (
                    diagnostic.history_issues
                ),
                "roles": {
                    code.value: {
                        "model": item.model,
                        "published": item.published,
                        "live": item.live,
                        "issues": item.issues,
                    }
                    for code, item in diagnostic.roles.items()
                },
                "process_blockers": (
                    diagnostic.process_blockers
                ),
            }
        )

        if not diagnostic.catalog_consistent:
            return 1

        if args.publish and any(
            not item.published
            or item.live != "verified"
            for item in diagnostic.roles.values()
        ):
            return 1

        return 0

    except AIError as error:
        print_json(
            {
                "event": "gemini_operation_failed",
                "error_code": error.code,
                "http_status": getattr(
                    error,
                    "status_code",
                    None,
                ),
                "retry_after_seconds": getattr(
                    error,
                    "retry_after_seconds",
                    None,
                ),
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
    sys.exit(
        asyncio.run(main())
    )
