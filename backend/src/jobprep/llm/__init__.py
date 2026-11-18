"""LLM provider layer. App code imports from here, never from a vendor SDK."""

from jobprep.llm.base import (
    AuthError,
    InsufficientCreditError,
    LLMError,
    LLMProvider,
    NotConfiguredError,
    ProviderUnavailableError,
    RateLimitError,
    RefusalError,
    TruncatedError,
)
from jobprep.llm.routing import DEFAULT_TASK_MODELS, ProviderFactory, TaskModel
from jobprep.llm.types import (
    Capabilities,
    ChatEvent,
    ChatMessage,
    ChatRequest,
    Done,
    JsonResult,
    Sentence,
    SystemPart,
    TextDelta,
    Usage,
)

__all__ = [
    "DEFAULT_TASK_MODELS",
    "AuthError",
    "Capabilities",
    "ChatEvent",
    "ChatMessage",
    "ChatRequest",
    "Done",
    "InsufficientCreditError",
    "JsonResult",
    "LLMError",
    "LLMProvider",
    "NotConfiguredError",
    "ProviderFactory",
    "ProviderUnavailableError",
    "RateLimitError",
    "RefusalError",
    "Sentence",
    "SystemPart",
    "TaskModel",
    "TextDelta",
    "TruncatedError",
    "Usage",
]
