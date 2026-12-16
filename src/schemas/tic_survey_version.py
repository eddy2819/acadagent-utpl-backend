from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    model_validator,
)

from src.enums import SurveyQuestionType
from src.schemas.common import (
    LongText,
    NonBlankText,
    PositiveInteger,
    ShortText,
)


class SurveyOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ShortText
    label: NonBlankText


class SurveyCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: ShortText
    equals: str | bool | int


class SurveyQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ShortText
    label: NonBlankText
    order: PositiveInteger
    type: SurveyQuestionType

    required: StrictBool = False
    restricted: StrictBool = False

    options: list[SurveyOption] = Field(default_factory=list)

    catalog: ShortText | None = None
    visible_if: SurveyCondition | None = None

    @model_validator(mode="after")
    def validate_options(self):
        selection_types = {
            SurveyQuestionType.SINGLE_SELECT,
            SurveyQuestionType.MULTI_SELECT,
        }

        if self.type in selection_types:
            if bool(self.options) == bool(self.catalog):
                raise ValueError(
                    "La pregunta debe utilizar opciones o un catálogo, exclusivamente."
                )

        elif self.options or self.catalog:
            raise ValueError("Este tipo de pregunta no admite opciones.")

        option_codes = [option.code for option in self.options]

        if len(option_codes) != len(set(option_codes)):
            raise ValueError("Existen opciones duplicadas.")

        return self


class SurveySection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ShortText
    title: LongText
    order: PositiveInteger

    questions: list[SurveyQuestion] = Field(min_length=1)


class SurveyDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sections: list[SurveySection] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_questions(self):
        section_codes = set()
        question_codes = set()

        for section in self.sections:
            if section.code in section_codes:
                raise ValueError("Existen secciones duplicadas.")

            section_codes.add(section.code)

            for question in section.questions:
                if question.code in question_codes:
                    raise ValueError("Existen preguntas duplicadas.")

                if (
                    question.visible_if is not None
                    and question.visible_if.field not in question_codes
                ):
                    raise ValueError(
                        "La condición debe referenciar una pregunta anterior."
                    )

                question_codes.add(question.code)

        return self


class TicSurveyVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ShortText
    version: PositiveInteger
    title: LongText
    description: NonBlankText | None = None
    question_definition: SurveyDefinition


class TicSurveyVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    version: int
    title: str
    description: str | None
    question_definition: SurveyDefinition
    published_at: datetime | None
    created_at: datetime
