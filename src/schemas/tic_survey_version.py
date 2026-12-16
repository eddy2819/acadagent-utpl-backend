from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    model_validator,
)

from src.enums import SurveyQuestionType
from src.schemas.common import (
    CatalogCode,
    CommentText,
    LongText,
    PositiveInteger,
    QuestionText,
    ShortText,
)


class SurveyOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ShortText
    label: LongText


class SurveyCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: ShortText
    equals: StrictStr | StrictBool | StrictInt


class SurveyQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ShortText
    label: QuestionText
    order: PositiveInteger
    type: SurveyQuestionType

    required: StrictBool = False
    restricted: StrictBool = False

    options: list[SurveyOption] = Field(default_factory=list)

    catalog: Literal["academic_domains"] | None = None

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
            raise ValueError("Este tipo de pregunta no admite opciones ni catálogos.")

        option_codes = [option.code for option in self.options]

        if len(option_codes) != len(set(option_codes)):
            raise ValueError("Existen códigos de opciones duplicados.")

        return self


class SurveySection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ShortText
    title: LongText
    order: PositiveInteger

    questions: list[SurveyQuestion] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_question_order(self):
        orders = [question.order for question in self.questions]

        if len(orders) != len(set(orders)):
            raise ValueError(
                "Existen preguntas con orden duplicado dentro de la sección."
            )

        return self


class SurveyDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sections: list[SurveySection] = Field(min_length=1)

    @staticmethod
    def validate_condition(
        question: SurveyQuestion,
        parent: SurveyQuestion,
    ) -> None:
        condition = question.visible_if

        if condition is None:
            return

        value = condition.equals

        if parent.type == SurveyQuestionType.BOOLEAN:
            if type(value) is not bool:
                raise ValueError("La condición requiere un valor booleano.")

        elif parent.type == SurveyQuestionType.INTEGER:
            if type(value) is not int:
                raise ValueError("La condición requiere un número entero.")

        elif parent.type == SurveyQuestionType.SINGLE_SELECT:
            if not isinstance(value, str):
                raise ValueError("La condición requiere un código de opción.")

            if parent.catalog is not None:
                raise ValueError(
                    "Las condiciones sobre catálogos requieren validación específica."
                )

            allowed_options = {option.code for option in parent.options}

            if value not in allowed_options:
                raise ValueError("La condición utiliza una opción inexistente.")

        else:
            raise ValueError("Este tipo de pregunta no admite condiciones de igualdad.")

    @model_validator(mode="after")
    def validate_questions(self):
        section_codes: set[str] = set()
        section_orders: set[int] = set()

        question_orders: set[int] = set()

        previous_questions: dict[str, SurveyQuestion] = {}

        ordered_sections = sorted(
            self.sections,
            key=lambda section: section.order,
        )

        last_question_order = 0

        for section in ordered_sections:
            if section.code in section_codes:
                raise ValueError("Existen códigos de secciones duplicados.")

            if section.order in section_orders:
                raise ValueError("Existen secciones con orden duplicado.")

            section_codes.add(section.code)
            section_orders.add(section.order)

            ordered_questions = sorted(
                section.questions,
                key=lambda question: question.order,
            )

            for question in ordered_questions:
                if question.code in previous_questions:
                    raise ValueError("Existen códigos de preguntas duplicados.")

                if question.order in question_orders:
                    raise ValueError("Existen preguntas con orden global duplicado.")

                if question.order <= last_question_order:
                    raise ValueError(
                        "El orden de las preguntas es "
                        "incompatible con el orden de secciones."
                    )

                if question.visible_if is not None:
                    parent_code = question.visible_if.field

                    parent = previous_questions.get(parent_code)

                    if parent is None:
                        raise ValueError(
                            "La condición debe referenciar "
                            "una pregunta anterior existente."
                        )

                    self.validate_condition(
                        question,
                        parent,
                    )

                previous_questions[question.code] = question

                question_orders.add(question.order)
                last_question_order = question.order

        return self


class TicSurveyVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: CatalogCode
    version: PositiveInteger
    title: LongText
    description: CommentText | None = None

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
