"""Local conversational model discovery."""

from .ollama_client import OllamaError, request

UNSUITABLE_PREFIXES = (
    "nomic-embed",
    "bge-",
    "all-minilm",
    "mxbai-embed",
    "snowflake-arctic-embed",
    "embeddinggemma",
    "functiongemma",
    "glm-ocr",
)

SUPPORTED_FAMILIES = (
    "gemma4",
    "gemma3",
    "qwen3",
    "qwen3.5",
    "qwen2.5",
    "qwen2.5-coder",
    "llama3",
    "llama3.1",
    "llama3.2",
    "mistral",
)


def eligible_model(name: str) -> bool:
    if not isinstance(name, str) or not name:
        return False

    if len(name) > 256:
        return False

    normalized = name.casefold()

    if normalized.endswith((":cloud", "-cloud")):
        return False

    if normalized.startswith(UNSUITABLE_PREFIXES):
        return False

    family = normalized.split(":", 1)[0]

    return family in SUPPORTED_FAMILIES


def installed_models() -> list[str]:
    response = request("/api/tags", timeout=5)
    models = response.get("models")

    if not isinstance(models, list):
        raise OllamaError("Invalid model listing.")

    names: set[str] = set()

    for item in models:
        if not isinstance(item, dict):
            continue

        name = item.get("name")

        if not isinstance(name, str):
            continue

        if item.get("remote_host") or item.get("remote_model"):
            continue

        if eligible_model(name):
            names.add(name)

    return sorted(names)
