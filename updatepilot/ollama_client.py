"""Local Ollama transport with a fixed loopback endpoint."""

import json
from http.client import HTTPConnection, HTTPException

MODEL = "gemma4:latest"
MAX_RESPONSE = 1_000_000


class OllamaError(RuntimeError):
    """Local AI service unavailable or invalid."""


def request(endpoint, payload=None, timeout=180):
    if endpoint not in {
        "/api/tags",
        "/api/version",
        "/api/chat",
    }:
        raise OllamaError("Unsupported API endpoint.")

    con = HTTPConnection(
        "127.0.0.1",
        11434,
        timeout=timeout,
    )

    try:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None

        con.request(
            "POST" if body is not None else "GET",
            endpoint,
            body=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

        response = con.getresponse()

        if response.status != 200:
            raise OllamaError(f"Ollama HTTP status: {response.status}")

        raw = response.read(MAX_RESPONSE + 1)

        if len(raw) > MAX_RESPONSE:
            raise OllamaError("Response exceeds size limit.")

        result = json.loads(raw.decode("utf-8"))

        if not isinstance(result, dict):
            raise OllamaError("Invalid response format.")

        return result

    except (OSError, ValueError, HTTPException) as error:
        raise OllamaError("Local AI request failed.") from error

    finally:
        con.close()


def health(model=MODEL):
    try:
        result = request("/api/tags", timeout=5)

        entries = result.get("models")
        if not isinstance(entries, list):
            raise OllamaError("Invalid model listing.")

        models = [
            item["name"]
            for item in entries
            if isinstance(item, dict)
            and isinstance(item.get("name"), str)
            and not item.get("remote_host")
            and not item.get("remote_model")
        ]

        return {
            "available": True,
            "model_ready": model in models,
            "model": model,
            "cloud_required": False,
        }

    except OllamaError:
        return {
            "available": False,
            "model_ready": False,
            "model": model,
            "cloud_required": False,
        }


def structured_chat(system, prompt, schema, *, model=MODEL):
    result = request(
        "/api/chat",
        {
            "model": model,
            "stream": False,
            "think": False,
            "format": schema,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "options": {
                "temperature": 0,
                "num_ctx": 4096,
                "num_predict": 1536,
            },
        },
    )

    try:
        if result.get("done") is not True:
            raise ValueError("Incomplete response.")

        if result.get("done_reason") == "length":
            raise ValueError("Truncated response.")

        if not isinstance(result.get("message"), dict):
            raise TypeError("Invalid message structure.")

        if result["message"].get("tool_calls"):
            raise ValueError("Unexpected tool call.")

        content = result["message"]["content"]

        if not isinstance(content, str) or len(content) > 16000:
            raise ValueError("Invalid content.")

        data = json.loads(content)

        if not isinstance(data, dict):
            raise TypeError("Expected object.")

        return data

    except (KeyError, TypeError, ValueError) as error:
        raise OllamaError("Invalid structured AI response.") from error
