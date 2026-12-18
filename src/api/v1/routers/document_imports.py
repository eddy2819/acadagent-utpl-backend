from uuid import UUID

from fastapi import APIRouter, Response, UploadFile

from src.api.dependencies import DatabaseSession
from src.api.v1.routers.tic import Student
from src.schemas.document_import import DocumentImportCreate, DocumentImportRead
from src.schemas.document_import_item import DocumentImportItemRead
from src.schemas.intake import Confirmation, Draft
from src.services.documents import imports as service
from src.services.proposal_validation.common import transaction

router = APIRouter(prefix="/document-imports", tags=["Importación TIC"])


@router.post("", status_code=201, response_model=DocumentImportRead)
def create(data: DocumentImportCreate, db: DatabaseSession, user: Student):
    with transaction(db):
        return service.create(db, user.id, data)


@router.post("/{uid}/files", status_code=201, response_model=DocumentImportItemRead)
def upload(uid: UUID, file: UploadFile, db: DatabaseSession, user: Student):
    return service.upload(db, user.id, uid, file.file)


@router.get("/{uid}/status")
def status(uid: UUID, db: DatabaseSession, user: Student, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return service.detail(db, user.id, uid)


@router.post("/{uid}/process")
def process(uid: UUID, db: DatabaseSession, user: Student, response: Response):
    """Genera sugerencias locales para revisión. No almacena una segunda copia del texto."""
    response.headers["Cache-Control"] = "no-store"
    return service.process(db, user.id, uid, user.email)


@router.post("/{uid}/confirm", response_model=Draft)
def confirm(uid: UUID, data: Confirmation, db: DatabaseSession, user: Student):
    with transaction(db):
        return service.confirm(db, user.id, uid, data)


@router.delete("/{uid}", status_code=204)
def cancel(uid: UUID, db: DatabaseSession, user: Student):
    """Cancela el trámite. La depuración física depende de la política de conservación."""
    with transaction(db):
        service.cancel(db, user.id, uid)
