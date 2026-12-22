"""Document templates registered through the existing administrative workflow."""

from dataclasses import dataclass

from src.enums import AIAllowedField, AINode
from src.schemas.ai_prompt import AITemplateCreate
from src.schemas.syllabus_extraction import FragmentOutput, PageFragment


@dataclass(frozen=True, slots=True)
class DocumentTemplate:
    code: str
    path: str
    fields: tuple[AIAllowedField, ...]

    def input_schema(self) -> dict:
        return {
            "type": "object",
            "minProperties": 1,
            "maxProperties": 1,
            "properties": {
                key.value: PageFragment.model_json_schema() for key in self.fields
            },
            "additionalProperties": False,
        }

    def draft(self, git_commit: str) -> AITemplateCreate:
        return AITemplateCreate(
            code=self.code,
            git_path=self.path,
            git_commit=git_commit,
            input_schema=self.input_schema(),
            output_schema=FragmentOutput.model_json_schema(),
        )


DOCUMENT_TEMPLATES = {
    AINode.EXTRACT_DOCUMENT: DocumentTemplate(
        "EXTRACT_DOCUMENT_V1",
        "src/ai/prompts/documents/extract_document_v1.md",
        (AIAllowedField.ACADEMIC_EVIDENCE,),
    ),
    AINode.EXTRACT_SYLLABUS: DocumentTemplate(
        "EXTRACT_SYLLABUS_V1",
        "src/ai/prompts/documents/extract_syllabus_v1.md",
        (AIAllowedField.SOURCE_SYLLABUS, AIAllowedField.TARGET_SYLLABUS),
    ),
}
