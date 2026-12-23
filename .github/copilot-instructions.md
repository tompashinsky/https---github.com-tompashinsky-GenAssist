# Project Instructions

## Project architecture

- Use Python 3.11 or newer, FastAPI for the HTTP API, and Pydantic v2 for request and response schemas and settings.
- Use PostgreSQL as the primary database, with `pgvector` for vector search. Use SQLAlchemy for database access.
- Use the official Google GenAI SDK (`google-genai`): `gemini-3.5-flash-lite` for multimodal extraction and agent tasks, with `gemini-3.1-flash-lite` as a fallback for temporary 503 errors, and `gemini-embedding-001` for vector embeddings.
- Keep API routes in `app/api`, shared configuration and services in `app/core`, database code in `app/db`, and validation/data-transfer schemas in `app/schemas`. The FastAPI application entry point is `app/main.py`; tests belong in `tests`. Keep frontend code in `frontend`.
- Keep route handlers thin: put domain logic in services, validate external and model-generated data with Pydantic, and isolate database and GenAI access behind focused modules.
- Read credentials and environment-specific configuration from settings; never hard-code secrets.

## Historical and genealogical data rules

- Support handwritten historical documents in Polish and Russian, including pre-1918 Russian orthography.
- Preserve the original source text alongside any normalized English transliteration or translation. Never replace or discard the source text.
- Include a `confidence_score` for each extracted field, and retain provenance linking extracted information to its source document and text where practical.
- Mark illegible text as `[UNCLEAR]`. Do not guess, silently modernize, or present uncertain readings as facts.
- Preserve distinctions in names, dates, places, and historical spellings; document any normalization separately from the original reading.
