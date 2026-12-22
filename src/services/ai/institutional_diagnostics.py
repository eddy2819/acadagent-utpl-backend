"""Static catalog checks and explicit, metadata-only provider probes."""

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.configuration.academic_review import REVIEW_VERSION, required_criteria
from src.ai.configuration.agent_mapping import (
    PROFILE_ROLES,
    SUPERVISION_CONTROL_NODES,
    review_node_enabled,
)
from src.ai.configuration.runtime import get_ai_runtime
from src.ai.exceptions import AIError
from src.config import get_settings
from src.enums import AIAgent, AIProcessType, AIProvider, AIProviderStatus
from src.enums import AIConfigurationCode as Code
from src.integrations.gemini_client import GeminiClient
from src.models.ai_configuration import AIConfiguration
from src.models.audit_event import AuditEvent
from src.schemas.ai_configuration import ProviderVerification
from src.schemas.ai_institutional import CatalogDiagnostics, RoleCheck, SupervisionRead
from src.schemas.ai_runtime import AIRuntimeConfiguration
from src.services.ai.academic_review import policy_hash
from src.services.ai.common import utc_now
from src.services.ai.configuration_service import AIConfigurationService
from src.services.ai.consistency import inspect_configuration
from src.services.ai.ollama_service import OllamaService
from src.services.ai.provider_verification import runtime_fingerprint, verify_local


def supervision_summary() -> SupervisionRead:
    return SupervisionRead(
        workflow_version=get_settings().ai_workflow_version,
        review_version=REVIEW_VERSION,
        policy_hash=policy_hash(),
        governance=get_ai_runtime().governance(),
        roles=dict(PROFILE_ROLES[AIAgent.ORCHESTRATOR]),
        controls=sorted(SUPERVISION_CONTROL_NODES),
        criteria={
            process: {
                node: sorted(required_criteria(process, node))
                for node in PROFILE_ROLES[AIAgent(process.value)]
            }
            for process in AIProcessType
        },
    )


@dataclass(frozen=True)
class Snapshot:
    report: CatalogDiagnostics
    configs: dict[Code, AIRuntimeConfiguration]
    digests: dict[Code, str]


def _proof(
    row: AIConfiguration, config: AIRuntimeConfiguration
) -> ProviderVerification:
    proof = ProviderVerification.model_validate(row.verification)
    if (
        proof.fingerprint != runtime_fingerprint(config)
        or proof.provider != row.provider
        or proof.model != row.model
        or proof.checked_at > row.published_at
        or (config.provider == AIProvider.OLLAMA and not proof.model_digest)
    ):
        raise ValueError("Verificación incompatible")
    return proof


def inspect_catalog(db: Session) -> Snapshot:
    service = AIConfigurationService(db)
    status = inspect_configuration(db)
    report = CatalogDiagnostics(
        checked_at=utc_now(),
        status=status,
        roles={code: RoleCheck(code=code) for code in Code},
        process_blockers={},
        history_issues=[],
        versions_checked=0,
    )
    snapshot = Snapshot(report, {}, {})
    events = defaultdict(list)
    audit = select(AuditEvent.entity_id, AuditEvent.action, AuditEvent.details).where(
        AuditEvent.entity_type == AIConfiguration.__tablename__,
        AuditEvent.action.in_(
            ("ai.configuration.created", "ai.configuration.published")
        ),
    )
    for uid, action, details in db.execute(audit):
        events[uid].append((action, (details or {}).get("version")))
    query = select(AIConfiguration).order_by(
        AIConfiguration.code, AIConfiguration.version
    )
    for row in db.scalars(query):
        report.versions_checked += 1
        code = Code(row.code)
        role = report.roles[code]
        issues = []
        if row.version != (role.latest_version or 0) + 1:
            issues.append("version_gap")
        role.latest_version = row.version
        published = row.published_at is not None
        current = published and row.published_at <= report.checked_at
        expected = [("ai.configuration.created", row.version)]
        if published:
            expected.append(("ai.configuration.published", row.version))
        if sorted(events.pop(row.id, []), key=lambda e: e[0]) != expected:
            issues.append("audit_mismatch")
        if published and not current:
            issues.append("future_publication")
        runtime = None
        proof = None
        try:
            runtime = service.to_runtime(row)
            if published:
                proof = _proof(row, runtime)
        except (AIError, ValueError, TypeError):
            issues.append(
                "invalid_configuration" if runtime is None else "invalid_verification"
            )
        report.history_issues.extend(
            f"{code.value}:v{row.version}:{issue}" for issue in issues
        )
        if not current and role.published:
            continue
        role.published = current
        role.configuration_id = row.id
        role.version = row.version
        role.model = row.model
        role.provider = AIProvider(row.provider)
        role.provider_status = service.registry.get_status(role.provider).value
        role.verified_at = proof.checked_at if proof else None
        role.issues = issues
        if not current:
            role.issues.append("unpublished")
        if role.provider_status != AIProviderStatus.CONFIGURED:
            role.issues.append(role.provider_status)
        snapshot.configs.pop(code, None)
        snapshot.digests.pop(code, None)
        if runtime is not None:
            snapshot.configs[code] = runtime
        if proof and proof.model_digest:
            snapshot.digests[code] = proof.model_digest
    if events:
        report.history_issues.append("orphan_configuration_event")
    for role in report.roles.values():
        if role.version is None:
            role.issues.append("missing")
    report.catalog_consistent = not report.history_issues and all(
        r.version for r in report.roles.values()
    )
    _summarize(report)
    return snapshot


def _summarize(report: CatalogDiagnostics) -> None:
    settings = get_settings()
    supervision = settings.supervision()
    for process in AIProcessType:
        blockers = set()
        policy = report.status.policies[process.value]
        if policy != "cloud_allowed":
            blockers.add(f"policy:{policy}")
        if (
            not supervision.enabled
            or not supervision.final_review_enabled
            or not supervision.review_each_agent_output
        ):
            blockers.add("supervision:incomplete")
        required = set()
        for agent in (AIAgent.ORCHESTRATOR, AIAgent(process.value)):
            for node, code in PROFILE_ROLES[agent].items():
                if not review_node_enabled(node, supervision):
                    continue
                required.add(code)
                key = f"{agent.value}/{node.value}"
                state = report.status.profiles[key]
                if state != "valid":
                    blockers.add(f"profile:{key}:{state}")
        if settings.rag_enabled:
            required.add(Code.EMBEDDINGS)
        for code in required:
            role = report.roles[code]
            blockers.update(f"{code.value}:{issue}" for issue in role.issues)
            if report.live_requested and role.live != "verified":
                blockers.add(f"{code.value}:provider_{role.live}")
        report.process_blockers[process] = sorted(blockers)
    report.ready_for_execution = (
        report.live_requested
        and report.status.enabled
        and report.catalog_consistent
        and all(
            role.published and role.live == "verified" and not role.issues
            for role in report.roles.values()
        )
        and not any(report.process_blockers.values())
    )


async def check_providers(
    snapshot: Snapshot, ollama: OllamaService, gemini: GeminiClient
) -> CatalogDiagnostics:
    """Use one Ollama report and one metadata lookup per enabled Gemini model."""
    report = snapshot.report
    report.live_requested = True
    local = None
    attempted = False
    google = {}
    for code, config in snapshot.configs.items():
        role = report.roles[code]
        if role.provider_status != AIProviderStatus.CONFIGURED:
            role.live = "disabled"
            continue
        if config.provider == AIProvider.GOOGLE:
            if config.model not in google:
                try:
                    await gemini.verify_model(config.model)
                    google[config.model] = True
                except AIError:
                    google[config.model] = False
            role.live = "verified" if google[config.model] else "error"
            continue
        try:
            if not attempted:
                attempted = True
                local = await ollama.verify_models()
            if local is None:
                role.live = "error"
                continue
            actual = verify_local(config, local)
            role.live = (
                "changed"
                if code in snapshot.digests
                and snapshot.digests[code] != actual.model_digest
                else "verified"
            )
        except AIError:
            role.live = "error"
    _summarize(report)
    return report
