from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Protocol, TypeVar

import httpx
from pydantic import BaseModel

from drawmentor.config import get_settings

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class ModelProvider(Protocol):
    async def analyze_image(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image_url: str,
        output_schema: type[SchemaT],
    ) -> SchemaT:
        ...

    async def generate_structured_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        output_schema: type[SchemaT],
    ) -> SchemaT:
        ...


class MockModelProvider:
    is_mock = True

    async def analyze_image(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image_url: str,
        output_schema: type[SchemaT],
    ) -> SchemaT:
        return output_schema.model_validate({})

    async def generate_structured_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        output_schema: type[SchemaT],
    ) -> SchemaT:
        return output_schema.model_validate({})


class OpenAIModelProvider:
    is_mock = False

    def __init__(self, model: str | None = None) -> None:
        settings = get_settings()
        self.model = model or settings.openai_model
        self.api_key = settings.openai_api_key
        self.tls_verify: bool | str = settings.effective_tls_verify
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required when MODEL_PROVIDER=openai")

    async def analyze_image(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image_url: str,
        output_schema: type[SchemaT],
    ) -> SchemaT:
        payload = {
            "model": self.model,
            "instructions": system_prompt,
            "input": [
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": user_prompt},
                        {"type": "input_image", "image_url": _as_model_image_url(image_url)},
                    ],
                }
            ],
            "text": _response_format(output_schema),
        }
        return await self._create_response(payload, output_schema)

    async def generate_structured_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        output_schema: type[SchemaT],
    ) -> SchemaT:
        payload = {
            "model": self.model,
            "instructions": system_prompt,
            "input": user_prompt,
            "text": _response_format(output_schema),
        }
        return await self._create_response(payload, output_schema)

    async def _create_response(self, payload: dict, output_schema: type[SchemaT]) -> SchemaT:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=60, verify=self.tls_verify) as client:
            response = await client.post(
                "https://api.openai.com/v1/responses",
                headers=headers,
                json=payload,
            )
        if response.status_code >= 400:
            raise RuntimeError(f"OpenAI request failed: {response.status_code} {response.text}")
        return _parse_response_json(response.json(), output_schema)


def _response_format(output_schema: type[BaseModel]) -> dict:
    schema = output_schema.model_json_schema()
    _make_strict_json_schema(schema)
    return {
        "format": {
            "type": "json_schema",
            "name": output_schema.__name__,
            "schema": schema,
            "strict": True,
        }
    }


def _make_strict_json_schema(schema: dict) -> None:
    for key in ("default", "title", "examples"):
        schema.pop(key, None)
    if schema.get("type") == "object" or "properties" in schema:
        schema["additionalProperties"] = False
        schema["required"] = list(schema.get("properties", {}).keys())
    for key, value in schema.items():
        if key in {"properties", "$defs", "definitions"} and isinstance(value, dict):
            for child_schema in value.values():
                if isinstance(child_schema, dict):
                    _make_strict_json_schema(child_schema)
        elif isinstance(value, dict):
            _make_strict_json_schema(value)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    _make_strict_json_schema(item)


def _parse_response_json(response: dict, output_schema: type[SchemaT]) -> SchemaT:
    text = response.get("output_text", "")
    if not text:
        for item in response.get("output", []) or []:
            for content in item.get("content", []) or []:
                if content.get("type") in {"output_text", "text"} and content.get("text"):
                    text = content["text"]
                    break
            if text:
                break
    if not text:
        raise RuntimeError("OpenAI response did not include output_text")
    return output_schema.model_validate(json.loads(text))


def _as_model_image_url(image_url: str) -> str:
    if image_url.startswith(("http://", "https://", "data:")):
        return image_url
    path = Path(image_url)
    if not path.exists():
        raise FileNotFoundError(image_url)
    mime_type = _mime_type_for_path(path)
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{data}"


def _mime_type_for_path(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if suffix == ".png":
        return "image/png"
    if suffix == ".webp":
        return "image/webp"
    return "application/octet-stream"
