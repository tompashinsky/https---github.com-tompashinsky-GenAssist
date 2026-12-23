import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import main
from app.api import documents as documents_api
from app.db.database import Base, get_db
from app.db.models import Document
from app.schemas.genealogy import (
    DocumentExtractionResult,
    ExtractedPerson,
    RelationshipItem,
)


def test_analyze_persists_document_people_and_relationships(monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    extraction = DocumentExtractionResult(
        detected_language="Polish",
        document_type="Birth Record",
        document_date="1890",
        location_original="Łódź",
        location_normalized="Lodz",
        full_transcription_original="Jan Kowalski, syn Piotra",
        full_translation_english="Jan Kowalski, son of Piotr",
        people=[
            ExtractedPerson(
                full_name_original="Jan Kowalski",
                full_name_normalized="Jan Kowalski",
                role_in_document="child",
                confidence_score=0.9,
                relationships=[
                    RelationshipItem(
                        related_person_name="Piotr Kowalski",
                        relationship_type="father",
                    )
                ],
            )
        ],
        overall_confidence=0.9,
    )
    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setattr(
        documents_api,
        "extract_document_data",
        _async_return(extraction),
    )
    monkeypatch.setattr(
        documents_api,
        "generate_embedding",
        _async_return([0.1, 0.2, 0.3]),
    )
    main.app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(main.app) as client:
            response = client.post(
                "/api/documents/analyze",
                files={"file": ("birth.pdf", b"pdf bytes", "application/pdf")},
            )
            assert response.status_code == 200
            body = response.json()
            document_id = body["document_id"]
            assert body["extraction"]["people"][0]["relationships"][0][
                "relationship_type"
            ] == "father"

            listing = client.get("/api/documents")
            assert listing.status_code == 200
            assert listing.json() == [
                {
                    "id": document_id,
                    "filename": "birth.pdf",
                    "document_type": "Birth Record",
                    "document_date": "1890",
                    "location_normalized": "Lodz",
                    "people_count": 1,
                }
            ]

            detail = client.get(f"/api/documents/{document_id}")
            assert detail.status_code == 200
            assert detail.json()["people"][0]["relationships"][0][
                "related_person_name"
            ] == "Piotr Kowalski"
            assert client.get("/api/documents/9999").status_code == 404

        with TestSession() as db:
            saved_document = db.scalar(
                select(Document).where(Document.id == document_id)
            )
            assert saved_document is not None
            assert json.loads(saved_document.embedding_json) == [0.1, 0.2, 0.3]
            assert (
                saved_document.full_transcription_original
                == extraction.full_transcription_original
            )
    finally:
        main.app.dependency_overrides.pop(get_db, None)
        test_engine.dispose()


def _async_return(value):
    async def return_value(*args, **kwargs):
        return value

    return return_value
