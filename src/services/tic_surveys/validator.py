from src.enums import SurveyQuestionType
from src.schemas.tic_survey_version import (
    SurveyDefinition,
    SurveyQuestion,
)


def validate_question_value(
    question: SurveyQuestion,
    value: object,
    catalogs: dict[str, set[str]],
) -> None:
    """Valida una respuesta contra la definición publicada."""

    if question.type == SurveyQuestionType.BOOLEAN:
        if type(value) is not bool:
            raise ValueError(f"La pregunta {question.code} requiere un valor booleano.")

        return

    if question.type == SurveyQuestionType.INTEGER:
        if type(value) is not int:
            raise ValueError(f"La pregunta {question.code} requiere un número entero.")

        return

    if question.type in {
        SurveyQuestionType.TEXT,
        SurveyQuestionType.LONG_TEXT,
    }:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"La pregunta {question.code} requiere un texto válido.")

        return

    if question.catalog is not None:
        if question.catalog not in catalogs:
            raise ValueError(f"El catálogo {question.catalog} no está disponible.")

        allowed_values = catalogs[question.catalog]

    else:
        allowed_values = {option.code for option in question.options}

    if question.type == SurveyQuestionType.SINGLE_SELECT:
        if not isinstance(value, str) or value not in allowed_values:
            raise ValueError(f"Opción inválida para {question.code}.")

        return

    if question.type == SurveyQuestionType.MULTI_SELECT:
        if not isinstance(value, list) or not value:
            raise ValueError(
                f"La pregunta {question.code} requiere una lista de opciones."
            )

        if not all(isinstance(item, str) and item in allowed_values for item in value):
            raise ValueError(f"Existen opciones inválidas para {question.code}.")

        if len(value) != len(set(value)):
            raise ValueError(f"Existen opciones duplicadas para {question.code}.")

        return

    raise ValueError(f"Tipo de pregunta no soportado en {question.code}.")


def validate_survey_answers(
    definition: SurveyDefinition,
    answers: dict[str, object],
    *,
    catalogs: dict[str, set[str]] | None = None,
    submitting: bool = False,
) -> None:
    """Valida respuestas parciales o una presentación completa."""

    catalogs = catalogs or {}

    questions = [
        question for section in definition.sections for question in section.questions
    ]

    questions.sort(key=lambda question: question.order)

    allowed_codes = {question.code for question in questions}

    if set(answers) - allowed_codes:
        raise ValueError("Existen respuestas para preguntas desconocidas.")

    visible_codes: set[str] = set()

    for question in questions:
        value = answers.get(question.code)

        if question.visible_if is not None:
            condition = question.visible_if

            parent_value = answers.get(condition.field)

            visible = (
                condition.field in visible_codes
                and type(parent_value) is type(condition.equals)
                and parent_value == condition.equals
            )

            if not visible:
                if value is not None:
                    raise ValueError(
                        f"La pregunta {question.code} no se encuentra habilitada."
                    )

                continue

        visible_codes.add(question.code)

        if value is None:
            if submitting and question.required:
                raise ValueError(f"La pregunta {question.code} es obligatoria.")

            continue

        validate_question_value(
            question=question,
            value=value,
            catalogs=catalogs,
        )
