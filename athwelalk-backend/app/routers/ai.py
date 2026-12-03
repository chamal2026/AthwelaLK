"""PLANNED: the AI assistant (Ollama + Llama 3.2). Every route answers 501 until Chamal's part is connected."""
from fastapi import APIRouter

from app.core.errors import not_implemented
from app.schemas.common import NOT_IMPLEMENTED
from app.schemas.planned import ChatRequest, IdentifyServiceRequest

router = APIRouter(prefix="/ai", tags=["AI assistant (planned)"], responses=NOT_IMPLEMENTED)


@router.post("/identify-service")
def identify_service(body: IdentifyServiceRequest):
    raise not_implemented("Matching a request to a service")


@router.post("/chat")
def chat(body: ChatRequest):
    raise not_implemented("The AI chat")
