from datetime import UTC, datetime, timedelta
from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from scripts.reconcile_documents import reconcile
from src.api.dependencies import require_catalog_editor
from src.core.exceptions import (
    ApplicantRoleRequiredError,
    CatalogPermissionError,
    DocumentAccessError,
    StorageUnavailableError,
)
from src.schemas.common import (
    LongText,
    NonBlankText,
    PositiveInteger,
    PositiveSmallInteger,
    Sha256Hex,
)
from src.schemas.source_fragment import SourceFragmentCreateInternal
from src.services.case_files.service import create_case_file
from src.services.documents import service as documents


@pytest.mark.parametrize(
    ("annotation", "invalid"),
    [
        (LongText, "x" * 201),
        (NonBlankText, "  "),
        (PositiveInteger, True),
        (PositiveSmallInteger, 32768),
        (Sha256Hex, "a" * 63),
        (Sha256Hex, "G" * 64),
    ],
)
def test_common_contracts(annotation, invalid):
    with pytest.raises(ValidationError):
        TypeAdapter(annotation).validate_python(invalid)


def test_preserve_original_fragment():
    text = "  Contenido del sílabo  "
    fragment = SourceFragmentCreateInternal(
        document_version_id=uuid4(),
        text=text,
        sequence_number=1,
        page_start=1,
        extractor_version=" v1 ",
        text_sha256=sha256(text.encode()).hexdigest(),
    )
    assert fragment.text == text
    assert fragment.extractor_version == "v1"


def test_permission_from_loaded_roles():
    user = SimpleNamespace(is_active=True, roles=[SimpleNamespace(code="secretary")])
    assert require_catalog_editor(user) is user
    session = Mock(spec=Session)
    with pytest.raises(ApplicantRoleRequiredError):
        create_case_file(session, user, None)
    session.scalar.assert_not_called()
    session.rollback.assert_called_once()
    user.is_active = False
    with pytest.raises(CatalogPermissionError):
        require_catalog_editor(user)


@pytest.fixture
def upload(monkeypatch):
    session = Mock(spec=Session)
    user, case = uuid4(), uuid4()
    session.scalar.return_value = SimpleNamespace(id=case)
    put = Mock()
    read = Mock(return_value=b"pdf")
    monkeypatch.setattr(documents, "put_pdf", put)
    monkeypatch.setattr(documents, "get_pdf", read)
    monkeypatch.setattr(documents, "read_and_validate_pdf", lambda **kw: b"pdf")

    def run():
        return documents.upload_new_document(
            session, user, case, "syllabus", "Título", BytesIO()
        )

    return session, put, read, run


def test_private_case_rejected_before_upload(upload):
    session, put, read, run = upload
    session.scalar.return_value = None
    with pytest.raises(DocumentAccessError):
        run()
    put.assert_not_called()
    session.rollback.assert_called_once()
    session.commit.assert_not_called()


@pytest.mark.parametrize("failure", ["store", "corrupt", "commit"])
def test_failed_upload_rolls_back_once(upload, failure):
    session, put, read, run = upload
    if failure == "store":
        put.side_effect = StorageUnavailableError()
    if failure == "corrupt":
        read.return_value = b"bad"
    if failure == "commit":
        session.commit.side_effect = RuntimeError("commit")
    with pytest.raises(
        RuntimeError if failure == "commit" else StorageUnavailableError
    ):
        run()
    session.rollback.assert_called_once()
    assert session.commit.call_count == int(failure == "commit")
    session.refresh.assert_not_called()


def test_upload_verifies_copy(upload):
    session, put, read, run = upload
    version = run()
    session.commit.assert_called_once()
    session.rollback.assert_not_called()
    assert version.version_number == 1
    assert read.call_args.kwargs["object_key"] == put.call_args.kwargs["object_key"]
    assert version.sha256 == sha256(b"pdf").hexdigest()


def test_reconciliation_only_reports_old_unreferenced_objects():
    now = datetime.now(UTC)

    def key(v):
        return f"case-files/{case}/documents/{doc}/versions/{v}.pdf"

    case, doc, missing, broken, orphan, recent, ok = [uuid4() for _ in range(7)]
    session = Mock(spec=Session)
    session.execute.return_value = [(key(v), v, 3) for v in (missing, broken, ok)]
    storage = Mock()
    storage.list_objects.return_value = [
        SimpleNamespace(
            object_name=key(v), last_modified=now - timedelta(hours=hours), size=size
        )
        for v, hours, size in [
            (broken, 4, 1),
            (ok, 3, 3),
            (orphan, 5, 3),
            (recent, 0, 3),
        ]
    ]
    assert set(reconcile(session, storage, "test")) == {
        ("missing_object", missing),
        ("size_mismatch", broken),
        ("orphan_candidate", orphan),
    }
    storage.remove_object.assert_not_called()
    session.commit.assert_not_called()
