import asyncio
import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
from google.genai import types
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core import agent
from app.api import chat as chat_api
from app.api import search as search_api
from app.core.search_service import (
    find_potential_matches,
    search_documents_semantic,
    search_people_sql,
)
from app import main
from app.db.database import Base
from app.db.database import get_db
from app.db.models import Document, Person, Relationship


def _session_with_documents():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine)
    first_document = Document(
        filename="birth-1890.pdf",
        detected_language="Polish",
        document_type="Birth Record",
        document_date="1890",
        location_original="Łódź",
        location_normalized="Lodz",
        full_transcription_original="Jan Kowalski, syn Piotra",
        full_translation_english="Jan Kowalski, son of Piotr",
        overall_confidence=0.9,
        embedding_json=json.dumps([1.0, 0.0]),
        people=[
            Person(
                full_name_original="Jan Kowalski",
                full_name_normalized="Jan Kowalski",
                birth_year_estimated=1890,
                residence_normalized="Lodz",
                confidence_score=0.9,
                relationships=[
                    Relationship(
                        related_person_name="Piotr Kowalski",
                        relationship_type="father",
                    )
                ],
            )
        ],
    )
    second_document = Document(
        filename="marriage-1912.pdf",
        detected_language="Russian",
        document_type="Marriage Record",
        document_date="1912",
        location_original="Лодзь",
        location_normalized="Lodz",
        full_transcription_original="Ян Ковальский",
        full_translation_english="Jan Kowalsky",
        overall_confidence=0.8,
        embedding_json=json.dumps([0.8, 0.2]),
        people=[
            Person(
                full_name_original="Ян Ковальский",
                full_name_normalized="Jan Kowalsky",
                birth_year_estimated=1893,
                residence_original="Лодзь",
                residence_normalized="Lodz",
                confidence_score=0.8,
                relationships=[
                    Relationship(
                        related_person_name="Piotr Kowalski",
                        relationship_type="father",
                    )
                ],
            )
        ],
    )
    db.add_all([first_document, second_document])
    db.commit()
    return engine, db


def test_search_services_filter_rank_and_find_cross_document_matches():
    engine, db = _session_with_documents()
    try:
        people = search_people_sql(db, name="JAN", location="lodz")
        assert len(people) == 2
        assert people[0]["relationships"][0]["relationship_type"] == "father"
        assert people[0]["document"]["filename"] == "birth-1890.pdf"

        documents = search_documents_semantic(db, [1.0, 0.0], top_k=1)
        assert len(documents) == 1
        assert documents[0]["filename"] == "birth-1890.pdf"
        assert documents[0]["similarity_score"] == 1.0
        assert "son of Piotr" in documents[0]["translation_excerpt"]

        matches = find_potential_matches(db, "Jan Kowalski")
        assert len(matches) == 1
        assert matches[0]["person"]["document"]["filename"] == "marriage-1912.pdf"
        assert "estimated birth years within 5 years" in matches[0]["match_reasons"]
        assert "overlapping family relationships" in matches[0]["match_reasons"]
    finally:
        db.close()
        engine.dispose()


def test_potential_matches_include_family_or_location_evidence():
    engine, db = _session_with_documents()
    db.add(
        Document(
            filename="census-1891.pdf",
            detected_language="Polish",
            document_type="Census",
            full_transcription_original="Maria Kowalska",
            full_translation_english="Maria Kowalska",
            overall_confidence=0.8,
            people=[
                Person(
                    full_name_original="Maria Kowalska",
                    full_name_normalized="Maria Kowalska",
                    birth_year_estimated=1891,
                    residence_normalized="Lodz",
                    confidence_score=0.8,
                    relationships=[
                        Relationship(
                            related_person_name="Piotr Kowalski",
                            relationship_type="father",
                        )
                    ],
                )
            ],
        )
    )
    db.commit()
    try:
        matches = find_potential_matches(db, "Jan Kowalski")
        maria_match = next(
            match
            for match in matches
            if match["person"]["full_name_normalized"] == "Maria Kowalska"
        )
        assert "overlapping family relationships" in maria_match["match_reasons"]
        assert "overlapping residence" in maria_match["match_reasons"]
    finally:
        db.close()
        engine.dispose()


def test_research_agent_executes_database_tool_and_returns_cited_sources(monkeypatch):
    engine, db = _session_with_documents()
    tool_call_response = types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part(
                            function_call=types.FunctionCall(
                                name="tool_search_people",
                                args={"name": "Jan Kowalski"},
                            )
                        )
                    ],
                )
            )
        ]
    )
    final_response = types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part(
                            text=(
                                "The record names Jan Kowalski as a child "
                                "[Document ID: 1, birth-1890.pdf]."
                            )
                        )
                    ],
                )
            )
        ]
    )

    class FakeAsyncClient:
        def __init__(self):
            self.models = SimpleNamespace(
                generate_content=AsyncMockResponses(
                    [tool_call_response, final_response]
                )
            )

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

    fake_client = FakeAsyncClient()
    monkeypatch.setattr(
        agent.genai,
        "Client",
        lambda api_key: SimpleNamespace(aio=fake_client),
    )
    try:
        result = asyncio.run(agent.run_research_agent(db, "Who is Jan Kowalski?"))
        assert "Document ID: 1" in result["answer"]
        assert result["sources_used"] == [
            {"document_id": 1, "filename": "birth-1890.pdf"}
        ]
        assert fake_client.models.generate_content.call_count == 2
        config = fake_client.models.generate_content.call_args.kwargs["config"]
        assert config.automatic_function_calling.disable is True
        declarations = config.tools[0].function_declarations
        assert {declaration.name for declaration in declarations} == {
            "tool_search_people",
            "tool_semantic_search",
            "tool_find_record_matches",
        }
    finally:
        db.close()
        engine.dispose()


def test_search_and_chat_routes_return_results(monkeypatch):
    engine, db = _session_with_documents()

    def override_get_db():
        session = Session(engine)
        try:
            yield session
        finally:
            session.close()

    async def fixed_embedding(text):
        return [1.0, 0.0]

    async def fixed_answer(session, user_query):
        return {
            "answer": "Found a record [Document ID: 1, birth-1890.pdf].",
            "sources_used": [
                {"document_id": 1, "filename": "birth-1890.pdf"}
            ],
        }

    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(search_api, "generate_embedding", fixed_embedding)
    monkeypatch.setattr(chat_api, "run_research_agent", fixed_answer)
    main.app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(main.app) as client:
            response = client.get(
                "/api/search",
                params={"q": "birth record", "name": "Jan", "location": "Lodz"},
            )
            assert response.status_code == 200
            assert len(response.json()["people"]) == 2
            assert response.json()["documents"][0]["filename"] == "birth-1890.pdf"

            chat_response = client.post(
                "/api/chat",
                json={"message": "Who is Jan Kowalski?"},
            )
            assert chat_response.status_code == 200
            assert chat_response.json()["sources_used"][0]["document_id"] == 1
    finally:
        main.app.dependency_overrides.pop(get_db, None)
        db.close()
        engine.dispose()


class AsyncMockResponses:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.call_count = 0
        self.call_args = None

    async def __call__(self, **kwargs):
        self.call_count += 1
        self.call_args = SimpleNamespace(kwargs=kwargs)
        return next(self.responses)
