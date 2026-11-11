from backend.adapters.agentcenter import AgentCenterBackend
from backend.adapters.base import ChatBackend
from backend.adapters.hermes import HermesBackend
from backend.adapters.llm import LlmBackend
from backend.adapters.mock import MockBackend
from backend.adapters.openclaw import OpenClawBackend
from backend.config import settings

_REGISTRY = {
    "mock": MockBackend,
    "llm": LlmBackend,
    "hermes": HermesBackend,
    "openclaw": OpenClawBackend,
    "agentcenter": AgentCenterBackend,
}


def resolve_backend_name() -> str:
    if settings.ai_mock_mode:
        return "mock"
    name = (settings.steward_backend or "mock").lower()
    return name if name in _REGISTRY else "mock"


def get_backend() -> ChatBackend:
    return _REGISTRY[resolve_backend_name()]()
