from fastapi import APIRouter

from app.api.v1.routes.chat import router as chat_router
from app.api.v1.routes.courses import router as courses_router
from app.api.v1.routes.uploads import router as uploads_router

router = APIRouter()
router.include_router(courses_router)
router.include_router(uploads_router)
router.include_router(chat_router)
