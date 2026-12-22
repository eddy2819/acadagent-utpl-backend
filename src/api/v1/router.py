from fastapi import APIRouter

from src.api.v1.auth.routes import routerAuth
from src.api.v1.health import router as health_router
from src.api.v1.routers.academic_context import (
    router as academic_context_router,
)
from src.api.v1.routers.ai import router as ai_router
from src.api.v1.routers.case_files import (
    routerCaseFiles,
)
from src.api.v1.routers.curricula import (
    router as curricula_router,
)
from src.api.v1.routers.curriculum_verification import (
    router as curriculum_verification_router,
)
from src.api.v1.routers.document_imports import (
    router as document_imports_router,
)
from src.api.v1.routers.documents import (
    routerDocuments,
)
from src.api.v1.routers.study_plans import (
    routerStudyPlans,
)
from src.api.v1.routers.submissions import (
    router as submissions_router,
)
from src.api.v1.routers.tic import (
    router as tic_router,
)
from src.api.v1.routers.syllabi import (
    router as syllabi_router,
)
from src.api.v1.routers.syllabus_workflow import (
    router as syllabus_workflow_router,
)

router = APIRouter()


router.include_router(health_router)
router.include_router(routerAuth)
router.include_router(ai_router)

router.include_router(academic_context_router)
router.include_router(syllabus_workflow_router)
router.include_router(syllabi_router)
router.include_router(routerStudyPlans)
router.include_router(curricula_router)
router.include_router(curriculum_verification_router)

router.include_router(routerCaseFiles)
router.include_router(routerDocuments)
router.include_router(document_imports_router)
router.include_router(submissions_router)

router.include_router(tic_router)
