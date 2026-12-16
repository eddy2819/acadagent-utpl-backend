"""Errores de aplicación con mensajes públicos independientes de los datos internos."""


class AppError(Exception):
    status_code = 500
    code = "internal_error"
    detail = "Ocurrió un error interno."


class AuthenticationRequiredError(AppError):
    status_code = 401
    code = "authentication_required"
    detail = "Credenciales ausentes o inválidas."


class RoleAssignmentForbiddenError(AppError):
    status_code = 403
    code = "role_assignment_forbidden"
    detail = "Solo un administrador puede asignar ese rol."


class ApplicantRoleRequiredError(AppError):
    status_code = 403
    code = "applicant_role_required"
    detail = "Necesitas el rol de estudiante para crear un expediente."


class CatalogPermissionError(AppError):
    status_code = 403
    code = "catalog_permission_denied"
    detail = "No tienes permisos para modificar el catálogo académico."


class StudyPlanNotFoundError(AppError):
    status_code = 404
    code = "study_plan_not_found"
    detail = "La malla académica no existe."


class CaseFileNotFoundError(AppError):
    status_code = 404
    code = "case_file_not_found"
    detail = "Expediente no encontrado."


class DocumentAccessError(AppError):
    status_code = 404
    code = "document_not_found"
    detail = "Recurso no encontrado."


class EmailAlreadyRegisteredError(AppError):
    status_code = 409
    code = "email_already_registered"
    detail = "Ya existe una cuenta con ese correo."


class DuplicateStudyPlanError(AppError):
    status_code = 409
    code = "duplicate_study_plan"
    detail = "Ya existe una malla con esa carrera, modalidad y versión."


class DuplicateCourseError(AppError):
    status_code = 409
    code = "duplicate_course"
    detail = "Ya existe una asignatura con ese código en la malla."


class PdfTooLargeError(AppError):
    status_code = 413
    code = "pdf_too_large"
    detail = "El archivo supera el tamaño máximo permitido."


class InvalidPdfError(AppError):
    status_code = 422
    code = "invalid_pdf"
    detail = "El archivo PDF no es válido."

    def __init__(self, public_reason: str | None = None) -> None:
        if public_reason:
            self.detail = public_reason
        super().__init__(self.detail)


class InvalidDocumentTitleError(AppError):
    status_code = 422
    code = "invalid_document_title"
    detail = "El título no puede estar vacío."


class InvalidCourseCycleError(AppError):
    status_code = 422
    code = "invalid_course_cycle"
    detail = "El ciclo supera el número de ciclos de la malla."


class RoleNotConfiguredError(AppError):
    status_code = 503
    code = "role_not_configured"
    detail = "El catálogo de roles no está configurado."


class StorageUnavailableError(AppError):
    status_code = 503
    code = "storage_unavailable"
    detail = "No se pudo completar la operación de almacenamiento."


class StoredObjectNotFoundError(StorageUnavailableError):
    code = "stored_object_missing"
    detail = "El archivo registrado no está disponible."


class SubmissionNotFoundError(AppError):
    status_code = 404
    code = "submission_not_found"
    detail = "Entrega no encontrada."


class DraftExistsError(AppError):
    status_code = 409
    code = "submission_draft_exists"
    detail = "El expediente ya tiene un borrador activo."


class SubmissionLockedError(AppError):
    status_code = 409
    code = "submission_locked"
    detail = "Solo se pueden modificar los adjuntos de un borrador."


class DocumentAlreadyAttachedError(AppError):
    status_code = 409
    code = "document_already_attached"
    detail = "El borrador ya incluye una versión de ese documento."


class AttachmentReferencedError(AppError):
    status_code = 409
    code = "attachment_referenced"
    detail = "El adjunto tiene incidencias registradas y debe conservarse."


class DocumentIntegrityError(StorageUnavailableError):
    code = "document_integrity_failed"
    detail = "El contenido almacenado no coincide con la versión registrada."
