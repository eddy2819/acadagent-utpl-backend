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


class SubmissionStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    REQUIRES_CORRECTION = "requires_correction"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class CaseFileStatus(str, Enum):
    RECEIVED = "received"
    PENDING_INFORMATION = "pending_information"
    IN_ANALYSIS = "in_analysis"
    IN_REVIEW = "in_review"
    RESOLVED = "resolved"
    COMMUNICATED = "communicated"


class TicCallStatus(str, Enum):
    DRAFT = "draft"
    OPEN = "open"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class TicProfileStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    SUPERSEDED = "superseded"


class ProfileDomainUsage(str, Enum):
    PREVIOUS_EXPERIENCE = "previous_experience"
    PROPOSAL_INTEREST = "proposal_interest"


class CourseDomainSource(str, Enum):
    MANUAL = "manual"
    INSTITUTIONAL = "institutional"
    AUTOMATIC = "automatic"


class SurveyQuestionType(str, Enum):
    TEXT = "text"
    LONG_TEXT = "long_text"
    BOOLEAN = "boolean"
    INTEGER = "integer"
    SINGLE_SELECT = "single_select"
    MULTI_SELECT = "multi_select"
