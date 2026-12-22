"""Offline document pipeline tests with a real native PDF and simulated generation."""

import asyncio
import json
from decimal import Decimal
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from test_docling import sample_pdf

from src.ai.exceptions import AIConfigurationError, OllamaContextError
from src.ai.prompts.documents.catalog import DOCUMENT_TEMPLATES
from src.ai.providers.ollama.request_adapter import OllamaRequestAdapter
from src.api.dependencies import get_current_user
from src.config import get_settings
from src.core.exceptions import DocumentAccessError
from src.enums import AIAllowedField, AIExecutionMode, AINode, AIProvider
from src.main import app
from src.schemas.ai_prompt import AIResolvedTemplate
from src.schemas.syllabus_extraction import PageFragment
from src.services.ai.output_validation_service import AIOutputValidationService
from src.services.ai.template_service import AITemplateService, validate_payload_schema
from src.services.documents.academic_extraction import (
    AcademicExtractionService,
    DocumentJob,
)
from src.services.documents.fragments import normalize_page, split_page
from src.services.documents.syllabus_extraction import InvalidEvidence, verified_facts

SOURCE = AIAllowedField.SOURCE_SYLLABUS
NODE = AINode.EXTRACT_SYLLABUS


def fact(field, value, quote=None, page=1):
    return dict(field=field, value=value, quote=quote or value, page=page)


def template(node=NODE):
    spec = DOCUMENT_TEMPLATES[node]
    draft = spec.draft("a" * 40)
    content, digest = AITemplateService(MagicMock()).read_content(spec.path)
    return AIResolvedTemplate(
        id=uuid4(),
        code=draft.code,
        version=1,
        sha256=digest,
        content=content,
        git_commit=draft.git_commit,
        input_schema=draft.input_schema,
        output_schema=draft.output_schema,
    )


def service():
    return AcademicExtractionService(
        sessions=MagicMock(), generation=AsyncMock(), settings=get_settings()
    )


def job():
    return DocumentJob(execution_id=uuid4(), version_id=uuid4(), user_id=uuid4())


def test_page_budget_preserves_text():
    text = normalize_page('  Teori\u0301a\t "SQL"   🧩\r\n' * 120)
    assert text.startswith('Teoría "SQL"')
    chunks = list(split_page(5, text, SOURCE, 230))
    assert len(chunks) > 1
    end = 0
    for part in chunks:
        assert part.start <= end
        assert text.startswith(part.data.text, part.start)
        payload = {SOURCE.value: part.data.model_dump()}
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        assert len(encoded.encode()) <= 230
        end = part.start + len(part.data.text)
    assert end == len(text)
    with pytest.raises(OllamaContextError):
        list(split_page(1, text, SOURCE, 20))


@pytest.mark.parametrize("node", list(DOCUMENT_TEMPLATES))
def test_versioned_templates(node):
    t = template(node)
    for field in DOCUMENT_TEMPLATES[node].fields:
        payload = {field.value: {"page": 1, "text": "Texto"}}
        messages = AITemplateService.build_messages(t, payload)
        assert json.loads(messages[1]["content"]) == payload
        assert len(messages[1]["content"].encode()) < OllamaRequestAdapter(
            get_settings()
        ).input_budget(t.content, 4096)
    validate_payload_schema(t.output_schema, {"facts": [fact("course_name", "SQL")]})
    with pytest.raises(AIConfigurationError):
        validate_payload_schema(t.input_schema, {"other": {}})


def test_catalog_requires_admin(monkeypatch):
    path = "/api/v1/ai/document-templates?git_commit=" + "a" * 40
    actor = SimpleNamespace(is_active=True, roles=[SimpleNamespace(code="student")])
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: actor)
    with TestClient(app) as client:
        assert client.get(path).status_code == 403
        actor.roles[0].code = "system_admin"
        result = client.get(path)
        assert result.status_code == 200
        assert {t["code"] for t in result.json()} == {
            s.code for s in DOCUMENT_TEMPLATES.values()
        }


@pytest.mark.parametrize(
    "item",
    [
        fact("course_name", "SQL", page=2),
        fact("course_name", "Inventado"),
        fact("course_name", "Otro", "SQL"),
        fact("credits", "2", "Créditos: 12"),
        fact("credits", "12", "Horas: 12"),
        fact("credits", "12", "Créditos: -12"),
        fact("valid_from", "2026-02-30"),
    ],
)
def test_invalid_evidence(item):
    page = PageFragment(
        page=1, text="SQL Créditos: 12 Créditos: -12 2026-02-30 Horas: 12"
    )
    with pytest.raises(InvalidEvidence):
        verified_facts(page, {"facts": [item]})


def test_failed_citation_rejected_before_success():
    prepared = SimpleNamespace(
        resolved=SimpleNamespace(node=NODE, template=template()),
        request=SimpleNamespace(
            provider=AIProvider.OLLAMA,
            model="qwen3:4b",
            input_text=json.dumps({"source_syllabus": {"page": 1, "text": "SQL"}}),
            output_schema=template().output_schema,
        ),
    )
    response = SimpleNamespace(
        provider=AIProvider.OLLAMA,
        model="qwen3:4b",
        status="succeeded",
        content={"facts": [fact("course_name", "Otra materia")]},
    )
    with pytest.raises(InvalidEvidence):
        AIOutputValidationService().validate(prepared=prepared, response=response)


def test_unlinked_document_denied():
    svc = service()
    svc._sessions.return_value.__enter__.return_value.scalar.return_value = None
    with pytest.raises(DocumentAccessError):
        svc._read(job())
    svc._generation.generate.assert_not_called()


def prepare_service(pdf, facts):
    svc = service()
    svc._read = Mock(return_value=(sha256(pdf).hexdigest(), pdf))
    svc._resolve = Mock(
        return_value=SimpleNamespace(template=template(), output_token_limit=4096)
    )
    svc._start = Mock(side_effect=lambda *_: uuid4())
    svc._finish = Mock()
    svc._generation.generate.side_effect = lambda command: SimpleNamespace(
        model_call_id=uuid4(), response=SimpleNamespace(content={"facts": facts})
    )
    return svc


def test_real_docling_with_blank_page():
    pdf = sample_pdf()
    svc = prepare_service(pdf, [fact("course_name", "Propuesta TIC UTPL")])
    result = asyncio.run(svc.extract_syllabus(job()))
    assert result.page_count == 2 and result.pages_without_text == (2,)
    assert result.course_name == "Propuesta TIC UTPL" and result.requires_human_review
    assert result.evidence[0].model_call_id == result.model_call_ids[0]
    assert result.evidence[0].start == 0
    assert "missing_minimum_contents" in result.review_reasons
    svc._generation.generate.assert_awaited_once()
    assert svc._finish.call_args.args[1] == "succeeded"


def test_conflicts_and_hours():
    facts = [
        fact("course_name", "SQL"),
        fact("course_name", "Java"),
        fact("credits", "3,5", "Créditos: 3,5"),
        fact("practical", "20", "Prácticas: 20"),
        fact("total_hours", "10", "Total horas: 10"),
        fact("minimum_contents", "SQL"),
        fact("minimum_contents", "SQL"),
        fact("valid_from", "2026-01-01"),
        fact("valid_until", "2025-01-01"),
    ]
    svc = prepare_service(b"pdf", facts)
    pages = [SimpleNamespace(number=1, text="\n".join(f["quote"] for f in facts))]
    with patch(
        "src.services.documents.academic_extraction.extract_pdf",
        return_value=("v1", pages),
    ):
        result = asyncio.run(svc.extract_syllabus(job()))
    assert result.course_name is None
    assert result.minimum_contents == ("SQL",)
    assert result.credits == Decimal("3.5")
    assert result.valid_from is result.valid_until is None
    assert {
        "conflicting_course_name",
        "invalid_validity_period",
        "inconsistent_hours",
    } <= set(result.review_reasons)


def test_failure_closes_step():
    svc = prepare_service(b"pdf", [fact("course_name", "Falso")])
    with patch(
        "src.services.documents.academic_extraction.extract_pdf",
        return_value=("v1", [SimpleNamespace(number=1, text="SQL")]),
    ):
        with pytest.raises(InvalidEvidence):
            asyncio.run(svc.extract_syllabus(job()))
    assert svc._finish.call_args.args[1:] == ("failed", "invalid_document_evidence")


def test_profile_verification():
    svc = service()
    resolved = SimpleNamespace(
        template=template(),
        configuration=SimpleNamespace(
            provider=AIProvider.OLLAMA, mode=AIExecutionMode.LOCAL
        ),
    )
    with patch(
        "src.services.documents.academic_extraction.AIConfigurationResolver.resolve_execution",
        return_value=resolved,
    ):
        assert svc._resolve(job(), NODE, SOURCE) == resolved
        resolved.template = template(AINode.EXTRACT_DOCUMENT)
        with pytest.raises(AIConfigurationError):
            svc._resolve(job(), NODE, SOURCE)
