"""Inspect persisted AI configuration without contacting a provider."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.ai.configuration.agent_mapping import (
    AGENT_NODES,
    expected_configuration_code,
    review_node_enabled,
)
from src.ai.configuration.privacy import PRIVACY_FILTER_VERSION, PROCESS_FIELDS
from src.ai.exceptions import AIError, AIPolicyViolationError
from src.config import get_settings
from src.enums import AIAllowedField, AIConfigurationCode, AIProcessType
from src.models.agent_profile import AgentProfile
from src.models.ai_configuration import AIConfiguration
from src.models.ai_template import AITemplate
from src.schemas.ai_admin import AIStatus
from src.services.ai.common import utc_now
from src.services.ai.configuration_service import AIConfigurationService
from src.services.ai.policy_service import AIPolicyService
from src.services.ai.template_service import AITemplateService, validate_json_schema


def _latest(db, model, keys, condition):
    ranked = (
        select(
            model.id,
            func.row_number()
            .over(
                partition_by=keys,
                order_by=model.version.desc(),
            )
            .label("position"),
        )
        .where(condition)
        .subquery()
    )
    return db.scalars(
        select(model)
        .join(ranked, model.id == ranked.c.id)
        .where(ranked.c.position == 1)
    )


def _current(db, model):
    rows = _latest(db, model, [model.code], model.published_at <= utc_now())
    return {row.code: row for row in rows}


def inspect_configuration(db: Session) -> AIStatus:
    settings = get_settings()
    configs = AIConfigurationService(db)
    templates = AITemplateService(db)
    policies = AIPolicyService(db)
    report = AIStatus(
        enabled=settings.ai_enabled,
        cloud_enabled=settings.ai_cloud_enabled,
        local_enabled=settings.ai_local_enabled,
        rag_enabled=settings.rag_enabled,
        workflow_version=settings.ai_workflow_version,
        configurations={},
        policies={},
        profiles={},
        templates={},
        issues=[],
    )

    published = _current(db, AIConfiguration)
    registered = set(db.scalars(select(AIConfiguration.code).distinct()))
    for code in AIConfigurationCode:
        row = published.get(code.value)
        if row is None:
            state = "draft" if code.value in registered else "missing"
        else:
            try:
                config = configs.to_runtime(row)
                state = configs.registry.get_status(config.provider).value
            except (AIError, ValueError, TypeError):
                state = "invalid"
        report.configurations[code.value] = state
        if state != "configured":
            report.issues.append(f"configuration:{code.value}:{state}")

    for process in AIProcessType:
        try:
            policy = policies.current(process)
            fields = {AIAllowedField(field) for field in policy.allowed_fields}
            if not fields or not fields.issubset(PROCESS_FIELDS[process]):
                raise ValueError
            if policy.filter_version != PRIVACY_FILTER_VERSION:
                state = "filter_mismatch"
            elif policy.allow_cloud and AIAllowedField.EVALUATION_RESULTS not in fields:
                state = "review_input_not_allowed"
            else:
                state = "cloud_allowed" if policy.allow_cloud else "local_only"
        except AIPolicyViolationError:
            state = "missing_or_expired"
        except (TypeError, ValueError):
            state = "invalid"
        report.policies[process.value] = state
        if state not in {"cloud_allowed", "local_only"}:
            report.issues.append(f"policy:{process.value}:{state}")

    for code, template in _current(db, AITemplate).items():
        try:
            templates.verify_integrity(template)
            validate_json_schema(template.input_schema)
            validate_json_schema(template.output_schema)
            report.templates[code] = "valid"
        except (OSError, AIError, ValueError):
            report.templates[code] = "invalid"
            report.issues.append(f"template:{code}:invalid")

    rows = _latest(
        db,
        AgentProfile,
        [AgentProfile.agent, AgentProfile.node],
        AgentProfile.workflow_version == report.workflow_version,
    )
    profiles = {(row.agent, row.node): row for row in rows}
    supervision = settings.supervision()
    for agent, nodes in AGENT_NODES.items():
        for node in sorted(nodes):
            key = f"{agent.value}/{node.value}"
            if not review_node_enabled(node, supervision):
                report.profiles[key] = "disabled"
                continue
            profile = profiles.get((agent.value, node.value))
            state = "missing"
            if profile is not None:
                try:
                    runtime = configs.resolve_published(
                        profile.configuration_id, require_enabled=False
                    )
                    template = templates.resolve(profile.template_id)
                    validate_json_schema(template.input_schema)
                    validate_json_schema(template.output_schema)
                    if (
                        runtime.code != expected_configuration_code(agent, node)
                        or not runtime.generation
                        or profile.token_limit > runtime.generation.max_output_tokens
                    ):
                        raise ValueError
                    current = published.get(runtime.code.value)
                    state = (
                        "valid"
                        if current is not None
                        and current.id == profile.configuration_id
                        else "older_configuration"
                    )
                except (AIError, ValueError, OSError, TypeError):
                    state = "invalid"
            report.profiles[key] = state
            if state != "valid":
                report.issues.append(f"profile:{key}:{state}")
    return report
