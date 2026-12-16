from datetime import date

import pytest
from pydantic import ValidationError

from src.schemas.academic_domain import AcademicDomainCreate
from src.schemas.academic_period import AcademicPeriodCreate
from src.schemas.tic_academic_profile import AcademicAnswersV1
from src.schemas.tic_restricted_answer import (
    TicRestrictedAnswerCreate,
)
from src.schemas.tic_survey_version import (
    SurveyDefinition,
    SurveyQuestion,
    SurveySection,
)
from src.services.tic_surveys.validator import (
    validate_survey_answers,
)


def build_question(
    code: str,
    order: int,
    **kwargs,
) -> SurveyQuestion:
    return SurveyQuestion(
        code=code,
        label=f"Pregunta {code}",
        order=order,
        type=kwargs.pop("type", "boolean"),
        **kwargs,
    )


def build_section(
    code: str,
    order: int,
    questions: list[SurveyQuestion],
) -> SurveySection:
    return SurveySection(
        code=code,
        title=f"Sección {code}",
        order=order,
        questions=questions,
    )


def build_survey() -> SurveyDefinition:
    return SurveyDefinition(
        sections=[
            build_section(
                "experience",
                1,
                [
                    build_question(
                        "has_project_experience",
                        1,
                        required=True,
                    ),
                    build_question(
                        "experience_domains",
                        2,
                        type="multi_select",
                        required=True,
                        catalog="academic_domains",
                        visible_if={
                            "field": "has_project_experience",
                            "equals": True,
                        },
                    ),
                    build_question(
                        "programming_languages",
                        3,
                        type="multi_select",
                        options=[
                            {
                                "code": "python",
                                "label": "Python",
                            },
                            {
                                "code": "java",
                                "label": "Java",
                            },
                        ],
                    ),
                ],
            )
        ]
    )


def test_catalog_code_normalization():
    domain = AcademicDomainCreate(
        code=" data_science ",
        name="Ciencia de los datos",
    )

    assert domain.code == "DATA_SCIENCE"


def test_invalid_catalog_code():
    with pytest.raises(ValidationError):
        AcademicDomainCreate(
            code="Data Science@",
            name="Ciencia de los datos",
        )


def test_invalid_academic_period_dates():
    with pytest.raises(ValidationError):
        AcademicPeriodCreate(
            code="AA2026",
            name="Periodo de prueba",
            start_date=date(2026, 8, 1),
            end_date=date(2026, 4, 1),
        )


def test_duplicate_section_order():
    with pytest.raises(ValidationError):
        SurveyDefinition(
            sections=[
                build_section(
                    "section_a",
                    1,
                    [build_question("question_a", 1)],
                ),
                build_section(
                    "section_b",
                    1,
                    [build_question("question_b", 2)],
                ),
            ]
        )


def test_duplicate_question_order():
    with pytest.raises(ValidationError):
        build_section(
            "section_a",
            1,
            [
                build_question("question_a", 1),
                build_question("question_b", 1),
            ],
        )


def test_duplicate_global_question_order():
    with pytest.raises(ValidationError):
        SurveyDefinition(
            sections=[
                build_section(
                    "section_a",
                    1,
                    [build_question("question_a", 1)],
                ),
                build_section(
                    "section_b",
                    2,
                    [build_question("question_b", 1)],
                ),
            ]
        )


def test_duplicate_question_code():
    with pytest.raises(ValidationError):
        SurveyDefinition(
            sections=[
                build_section(
                    "section_a",
                    1,
                    [
                        build_question("question_a", 1),
                        build_question("question_a", 2),
                    ],
                )
            ]
        )


def test_invalid_boolean_condition():
    with pytest.raises(ValidationError):
        SurveyDefinition(
            sections=[
                build_section(
                    "section_a",
                    1,
                    [
                        build_question("question_a", 1),
                        build_question(
                            "question_b",
                            2,
                            visible_if={
                                "field": "question_a",
                                "equals": "yes",
                            },
                        ),
                    ],
                )
            ]
        )


def test_condition_unknown_question():
    with pytest.raises(ValidationError):
        SurveyDefinition(
            sections=[
                build_section(
                    "section_a",
                    1,
                    [
                        build_question(
                            "question_a",
                            1,
                            visible_if={
                                "field": "unknown",
                                "equals": True,
                            },
                        )
                    ],
                )
            ]
        )


def test_condition_unknown_option():
    with pytest.raises(ValidationError):
        SurveyDefinition(
            sections=[
                build_section(
                    "section_a",
                    1,
                    [
                        build_question(
                            "question_a",
                            1,
                            type="single_select",
                            options=[
                                {
                                    "code": "yes",
                                    "label": "Sí",
                                }
                            ],
                        ),
                        build_question(
                            "question_b",
                            2,
                            visible_if={
                                "field": "question_a",
                                "equals": "unknown",
                            },
                        ),
                    ],
                )
            ]
        )


def test_valid_conditional_survey():
    survey = build_survey()

    assert len(survey.sections) == 1
    assert len(survey.sections[0].questions) == 3


def test_empty_draft_storage():
    answers = AcademicAnswersV1()

    assert answers.to_storage() == {}


def test_false_answer_is_preserved():
    answers = AcademicAnswersV1(problem_solving=False)

    assert answers.to_storage() == {"problem_solving": False}


def test_duplicate_programming_languages():
    with pytest.raises(ValidationError):
        AcademicAnswersV1(
            programming_languages=[
                "python",
                "python",
            ]
        )


def test_empty_programming_languages():
    with pytest.raises(ValidationError):
        AcademicAnswersV1(programming_languages=[])


def test_preliminary_idea_too_long():
    with pytest.raises(ValidationError):
        AcademicAnswersV1(preliminary_idea="a" * 3001)


def test_restricted_comment_too_long():
    with pytest.raises(ValidationError):
        TicRestrictedAnswerCreate(additional_comments="a" * 2001)


def test_restricted_field_in_academic_answers():
    with pytest.raises(ValidationError):
        AcademicAnswersV1.model_validate({"gender": "male"})


def test_invalid_programming_language():
    survey = build_survey()

    with pytest.raises(ValueError):
        validate_survey_answers(
            definition=survey,
            answers={"programming_languages": ["INVALID_TEST_OPTION"]},
        )


def test_empty_draft_allowed():
    validate_survey_answers(
        definition=build_survey(),
        answers={},
        submitting=False,
    )


def test_empty_submission_rejected():
    with pytest.raises(ValueError):
        validate_survey_answers(
            definition=build_survey(),
            answers={},
            submitting=True,
        )


def test_missing_conditional_answer():
    with pytest.raises(ValueError):
        validate_survey_answers(
            definition=build_survey(),
            answers={
                "has_project_experience": True,
            },
            submitting=True,
        )


def test_hidden_question_answer_rejected():
    with pytest.raises(ValueError):
        validate_survey_answers(
            definition=build_survey(),
            answers={
                "has_project_experience": False,
                "experience_domains": ["DATA_SCIENCE"],
            },
            catalogs={"academic_domains": {"DATA_SCIENCE"}},
            submitting=True,
        )


def test_valid_survey_submission():
    validate_survey_answers(
        definition=build_survey(),
        answers={
            "has_project_experience": True,
            "experience_domains": ["DATA_SCIENCE"],
            "programming_languages": [
                "python",
                "java",
            ],
        },
        catalogs={
            "academic_domains": {
                "DATA_SCIENCE",
                "INTELLIGENT_SYSTEMS",
            }
        },
        submitting=True,
    )
