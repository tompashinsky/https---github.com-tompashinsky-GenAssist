from google import genai
from google.genai import types
from google.genai.errors import ServerError

from app.config import Settings
from app.core.prompts import EXTRACTION_SYSTEM_PROMPT
from app.schemas.genealogy import DocumentExtractionResult

settings = Settings()


async def extract_document_data(
    file_bytes: bytes,
    mime_type: str,
    context: str | None = None,
) -> DocumentExtractionResult:
    if not settings.GEMINI_API_KEY.strip():
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    user_prompt = (
        "Transcribe and analyze the attached historical document. Return the "
        "original transcription and English translation separately."
    )
    if context:
        user_prompt += (
            "\n\nUser-provided historical context (use as supplementary "
            "guidance only; do not treat it as document evidence):\n"
            f"{context}"
        )

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    async with client.aio as async_client:
        contents = [
            types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
            user_prompt,
        ]
        config = types.GenerateContentConfig(
            system_instruction=EXTRACTION_SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=DocumentExtractionResult,
        )
        try:
            response = await async_client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=contents,
                config=config,
            )
        except ServerError as exc:
            if exc.code != 503:
                raise
            response = await async_client.models.generate_content(
                model="gemini-3.1-flash-lite",
                contents=contents,
                config=config,
            )

    if response.parsed is None:
        raise RuntimeError("Gemini returned no structured document extraction.")

    return DocumentExtractionResult.model_validate(response.parsed)
