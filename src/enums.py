from enum import Enum


class UserRole(str, Enum):
    SYSTEM_ADMIN = "system_admin"
    STUDENT = "student"
    SECRETARY = "secretary"
    EVALUATOR = "evaluator"
    PROGRAM_DIRECTOR = "program_director"
    QUALITY_TEAM = "quality_team"
    COORDINATOR = "coordinator"
    FACULTY_REVIEWER = "faculty_reviewer"


class CaseFileStatus(str, Enum):
    RECEIVED = "received"
    PENDING_INFORMATION = "pending_information"
    IN_ANALYSIS = "in_analysis"
    IN_REVIEW = "in_review"
    RESOLVED = "resolved"
    COMMUNICATED = "communicated"


class DocumentProcessingStatus(str, Enum):
    PENDING = "pending"
    OCR = "ocr"
    EXTRACTED = "extracted"
    INDEXED = "indexed"
    FAILED = "failed"


class ProcessingAttemptStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
