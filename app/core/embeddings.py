from google import genai

from app.config import Settings

settings = Settings()


async def generate_embedding(text: str) -> list[float]:
    if not settings.GEMINI_API_KEY.strip():
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    async with client.aio as async_client:
        response = await async_client.models.embed_content(
            model="gemini-embedding-001",
            contents=text,
        )

    if not response.embeddings or response.embeddings[0].values is None:
        raise RuntimeError("Gemini returned no embedding for the document.")

    return response.embeddings[0].values
