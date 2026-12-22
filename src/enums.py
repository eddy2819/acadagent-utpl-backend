from enum import Enum, StrEnum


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
    DRAFT = "draft"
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


class AcademicRecordStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    GRADUATED = "graduated"
    WITHDRAWN = "withdrawn"
    TRANSFERRED = "transferred"


class AcademicDataSource(StrEnum):
    STUDENT = "student"
    DOCUMENT = "document"
    ADMINISTRATOR = "administrator"
    INSTITUTIONAL_API = "institutional_api"


class AcademicVerificationStatus(StrEnum):
    PENDING = "pending"
    DECLARED = "declared"
    VERIFIED = "verified"
    REJECTED = "rejected"


class PlanIdentificationMethod(StrEnum):
    MANUAL = "manual"
    ADMISSION_PERIOD = "admission_period"
    COURSE_MATCHING = "course_matching"
    DOCUMENT_EXTRACTION = "document_extraction"
    INSTITUTIONAL_SYNC = "institutional_sync"


class DocumentImportStatus(StrEnum):
    CREATED = "created"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    READY_FOR_REVIEW = "ready_for_review"
    CONFIRMED = "confirmed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class ImportDocumentRole(StrEnum):
    PROPOSAL = "proposal"
    ACADEMIC_EVIDENCE = "academic_evidence"
    ANNEX = "annex"
    REFERENCE = "reference"


class ProposalDocumentRole(StrEnum):
    MAIN = "main"
    ANNEX = "annex"
    EVIDENCE = "evidence"
    REFERENCE = "reference"


class CurriculumReviewStatus(StrEnum):
    REFERENCE = "reference"
    VERIFIED = "verified"
    REJECTED = "rejected"


class CurriculumVerificationState(StrEnum):
    UNVERIFIED = "unverified"
    REFERENCE = "reference"
    VERIFIED = "verified"
    REJECTED = "rejected"
    OUTDATED = "outdated"
    SOURCE_EXPIRED = "source_expired"


class CurriculumUsage(StrEnum):
    PRIMARY = "primary"
    REFERENCE = "reference"



# ==========================================================
# Artificial intelligence providers
# ==========================================================


class AIProvider(StrEnum):
    GOOGLE = "google"
    OLLAMA = "ollama"


class AIExecutionMode(StrEnum):
    LOCAL = "local"
    CLOUD = "cloud"


class AIModelType(StrEnum):
    GENERATIVE = "generative"
    EMBEDDING = "embedding"


# ==========================================================
# Configuration roles
# ==========================================================


class AIConfigurationCode(StrEnum):
    ORCHESTRATOR = "ORCHESTRATOR"
    ORCHESTRATOR_REVIEW = "ORCHESTRATOR_REVIEW"
    ORCHESTRATOR_FINAL_REVIEW = "ORCHESTRATOR_FINAL_REVIEW"

    HOMOLOGATION = "HOMOLOGATION"

    TIC_VALIDATION = "TIC_VALIDATION"

    DOCUMENT_EXTRACTION = "DOCUMENT_EXTRACTION"

    EMBEDDINGS = "EMBEDDINGS"


# ==========================================================
# Agents
# ==========================================================


class AIAgent(StrEnum):
    ORCHESTRATOR = "orchestrator"

    COURSE_EQUIVALENCY = "course_equivalency"

    TIC_VALIDATION = "proposal_validation"


# ==========================================================
# Model capabilities
# ==========================================================


class AICapability(StrEnum):
    TEXT_GENERATION = "text_generation"

    STRUCTURED_OUTPUT = "structured_output"

    TOOL_CALLING = "tool_calling"

    DOCUMENT_EXTRACTION = "document_extraction"

    EMBEDDINGS = "embeddings"


# ==========================================================
# Provider configuration status
# ==========================================================


class AIProviderStatus(StrEnum):
    DISABLED = "disabled"

    CONFIGURED = "configured"

    MISSING_CREDENTIALS = "missing_credentials"

    INVALID_CONFIGURATION = "invalid_configuration"


# ==========================================================
# Workflow nodes
# ==========================================================


class AINode(StrEnum):
    # Orchestration

    CLASSIFY_REQUEST = "classify_request"

    SELECT_TOOLS = "select_tools"

    VALIDATE_INPUTS = "validate_inputs"
    PLAN_EXECUTION = "plan_execution"
    SUPERVISE_EXECUTION = "supervise_execution"

    # Academic supervision
    REVIEW_AGENT_OUTPUT = "review_agent_output"
    VERIFY_EVIDENCE = "verify_evidence"
    CHECK_CONSISTENCY = "check_consistency"
    CHECK_COMPLETENESS = "check_completeness"
    DETECT_UNSUPPORTED_CLAIMS = "detect_unsupported_claims"
    REQUEST_CORRECTION = "request_correction"
    REVIEW_CORRECTION = "review_correction"
    REVIEW_FINAL_REPORT = "review_final_report"
    ESCALATE_TO_HUMAN = "escalate_to_human"

    # Academic context

    LOAD_CURRICULUM = "load_curriculum"

    LOAD_PROFILE = "load_profile"

    LOAD_RUBRIC = "load_rubric"

    LOAD_RULES = "load_rules"

    # Document processing

    EXTRACT_DOCUMENT = "extract_document"

    EXTRACT_SYLLABUS = "extract_syllabus"

    GENERATE_EMBEDDINGS = "generate_embeddings"

    RETRIEVE_EVIDENCE = "retrieve_evidence"

    # Course equivalency

    COMPARE_SYLLABI = "compare_syllabi"

    COMPARE_COMPETENCIES = "compare_competencies"

    ANALYZE_ACADEMIC_GAPS = "analyze_academic_gaps"

    # TIC validation

    PRELIMINARY_ANALYSIS = "preliminary_analysis"

    INDIVIDUAL_EVALUATION = "individual_evaluation"

    PROPOSAL_COMPARISON = "proposal_comparison"

    PROFILE_ANALYSIS = "profile_analysis"

    CRITERIA_VALIDATION = "criteria_validation"

    # Shared nodes

    CONSOLIDATE_RESULTS = "consolidate_results"

    VALIDATE_OUTPUT = "validate_output"

    VERIFY_CITATIONS = "verify_citations"

    GENERATE_REPORT = "generate_report"

    HUMAN_REVIEW = "human_review"


# ==========================================================
# AI governance
# ==========================================================


class AIReviewStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    UNDER_REVIEW = "under_review"
    CORRECTION_REQUIRED = "correction_required"
    VALIDATED = "validated"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    HUMAN_REVIEW_REQUIRED = "human_review_required"
    FAILED = "failed"
    COMPLETED = "completed"


class AIReviewDecision(StrEnum):
    VALIDATE = "validate"
    REQUEST_CORRECTION = "request_correction"
    REQUEST_EVIDENCE = "request_evidence"
    ESCALATE_TO_HUMAN = "escalate_to_human"


class AIReviewSeverity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AIProcessType(StrEnum):
    COURSE_EQUIVALENCY = "course_equivalency"

    PROPOSAL_VALIDATION = "proposal_validation"


class AIPolicyCode(StrEnum):
    COURSE_EQUIVALENCY = "POLICY_HOMOLOGATION"

    PROPOSAL_VALIDATION = "POLICY_TIC_VALIDATION"


class AIRoutingDecision(StrEnum):
    ALLOW = "allow"
    BLOCK = "block"


class AIPrivacyReason(StrEnum):
    AUTHORIZED = "authorized"

    POLICY_NOT_FOUND = "policy_not_found"

    POLICY_EXPIRED = "policy_expired"

    CLOUD_DISABLED = "cloud_disabled"

    CLOUD_NOT_AUTHORIZED = "cloud_not_authorized"

    FIELD_NOT_AUTHORIZED = "field_not_authorized"

    ANONYMIZATION_REQUIRED = "anonymization_required"

    FILTER_VERSION_MISMATCH = "filter_version_mismatch"

    PROVIDER_DISABLED = "provider_disabled"


class AIAllowedField(StrEnum):
    PROPOSAL = "proposal"

    PROPOSALS = "proposals"

    ACADEMIC_PROFILE = "academic_profile"

    PRIMARY_CURRICULUM = "primary_curriculum"

    REFERENCE_CURRICULA = "reference_curricula"

    SOURCE_SYLLABUS = "source_syllabus"

    TARGET_SYLLABUS = "target_syllabus"

    LEARNING_OUTCOMES = "learning_outcomes"

    COMPETENCIES = "competencies"

    ACADEMIC_EVIDENCE = "academic_evidence"

    RUBRIC = "rubric"

    INSTITUTIONAL_RULES = "institutional_rules"

    PRELIMINARY_ANALYSIS = "preliminary_analysis"

    LIMITATIONS = "limitations"

    EVALUATION_RESULTS = "evaluation_results"
