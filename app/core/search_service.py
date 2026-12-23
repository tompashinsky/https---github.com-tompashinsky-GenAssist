import json
import math
from difflib import SequenceMatcher
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Document, Person


def search_people_sql(
    db: Session,
    name: str | None = None,
    location: str | None = None,
    birth_year_min: int | None = None,
    birth_year_max: int | None = None,
) -> list[dict[str, Any]]:
    if (
        birth_year_min is not None
        and birth_year_max is not None
        and birth_year_min > birth_year_max
    ):
        raise ValueError("birth_year_min must be less than or equal to birth_year_max.")

    statement = select(Person).options(
        selectinload(Person.relationships),
        selectinload(Person.document),
    )
    filters = []
    if name:
        pattern = f"%{name}%"
        filters.append(
            or_(
                Person.full_name_original.ilike(pattern),
                Person.full_name_normalized.ilike(pattern),
            )
        )
    if location:
        pattern = f"%{location}%"
        filters.append(
            or_(
                Person.residence_original.ilike(pattern),
                Person.residence_normalized.ilike(pattern),
                Person.document.has(Document.location_original.ilike(pattern)),
                Person.document.has(Document.location_normalized.ilike(pattern)),
            )
        )
    if birth_year_min is not None:
        filters.append(Person.birth_year_estimated >= birth_year_min)
    if birth_year_max is not None:
        filters.append(Person.birth_year_estimated <= birth_year_max)
    if filters:
        statement = statement.where(*filters)

    statement = statement.order_by(Person.id)
    people = db.scalars(statement).all()
    return [_person_result(person) for person in people]


def search_documents_semantic(
    db: Session,
    query_embedding: list[float],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    if top_k <= 0 or not query_embedding:
        return []

    query_norm = math.sqrt(sum(value * value for value in query_embedding))
    if query_norm == 0:
        return []

    documents = db.scalars(
        select(Document)
        .where(Document.embedding_json.is_not(None))
        .order_by(Document.id)
    ).all()
    scored_documents = []
    for document in documents:
        stored_embedding = json.loads(document.embedding_json)
        if len(stored_embedding) != len(query_embedding):
            continue
        document_norm = math.sqrt(sum(value * value for value in stored_embedding))
        if document_norm == 0:
            continue
        similarity = sum(
            query_value * stored_value
            for query_value, stored_value in zip(query_embedding, stored_embedding)
        ) / (query_norm * document_norm)
        scored_documents.append(
            {
                "document_id": document.id,
                "filename": document.filename,
                "document_type": document.document_type,
                "document_date": document.document_date,
                "location_normalized": document.location_normalized,
                "similarity_score": similarity,
                "translation_excerpt": _excerpt(document.full_translation_english),
                "transcription_excerpt": _excerpt(
                    document.full_transcription_original
                ),
            }
        )

    scored_documents.sort(
        key=lambda item: (-item["similarity_score"], item["document_id"])
    )
    return scored_documents[:top_k]


def find_potential_matches(
    db: Session,
    person_name: str,
) -> list[dict[str, Any]]:
    query_name = _normalize(person_name)
    if not query_name:
        return []

    people = db.scalars(
        select(Person).options(
            selectinload(Person.relationships),
            selectinload(Person.document),
        )
    ).all()
    seed_people = [
        person
        for person in people
        if max(
            _similarity(query_name, person.full_name_normalized),
            _similarity(query_name, person.full_name_original),
        )
        >= 0.6
    ]

    matches: dict[tuple[int, int], dict[str, Any]] = {}
    for seed in seed_people:
        for candidate in people:
            if (
                candidate.id == seed.id
                or candidate.document_id == seed.document_id
            ):
                continue

            name_similarity = max(
                _similarity(seed.full_name_normalized, candidate.full_name_normalized),
                _similarity(seed.full_name_original, candidate.full_name_original),
            )
            seed_year = seed.birth_year_estimated
            candidate_year = candidate.birth_year_estimated
            year_compatible = (
                seed_year is not None
                and candidate_year is not None
                and abs(seed_year - candidate_year) <= 5
            )
            family_overlap = _relationship_names(seed) & _relationship_names(
                candidate
            )
            location_overlap = _residences(seed) & _residences(candidate)

            contextual_match = year_compatible or family_overlap or location_overlap
            if name_similarity < 0.65 and not contextual_match:
                continue

            reasons = []
            if name_similarity >= 0.65:
                reasons.append("similar normalized or original names")
            if year_compatible:
                reasons.append("estimated birth years within 5 years")
            if family_overlap:
                reasons.append("overlapping family relationships")
            if location_overlap:
                reasons.append("overlapping residence")

            pair_key = tuple(sorted((seed.id, candidate.id)))
            result = {
                "person": _person_result(candidate),
                "matched_person": _person_result(seed),
                "name_similarity": name_similarity,
                "match_reasons": reasons,
            }
            existing = matches.get(pair_key)
            if existing is None or result["name_similarity"] > existing[
                "name_similarity"
            ]:
                matches[pair_key] = result

    return sorted(
        matches.values(),
        key=lambda item: (
            -len(item["match_reasons"]),
            -item["name_similarity"],
            item["person"]["id"],
        ),
    )


def _person_result(person: Person) -> dict[str, Any]:
    document = person.document
    return {
        "id": person.id,
        "full_name_original": person.full_name_original,
        "full_name_normalized": person.full_name_normalized,
        "role_in_document": person.role_in_document,
        "birth_year_estimated": person.birth_year_estimated,
        "age_in_document": person.age_in_document,
        "occupation_original": person.occupation_original,
        "occupation_english": person.occupation_english,
        "residence_original": person.residence_original,
        "residence_normalized": person.residence_normalized,
        "confidence_score": person.confidence_score,
        "notes": person.notes,
        "relationships": [
            {
                "related_person_name": relationship.related_person_name,
                "relationship_type": relationship.relationship_type,
            }
            for relationship in person.relationships
        ],
        "document": {
            "id": document.id,
            "filename": document.filename,
            "document_date": document.document_date,
            "document_type": document.document_type,
            "location_original": document.location_original,
            "location_normalized": document.location_normalized,
            "archivist_notes": document.archivist_notes,
        },
    }


def _excerpt(text: str, max_length: int = 400) -> str:
    if len(text) <= max_length:
        return text
    return f"{text[:max_length].rstrip()}..."


def _normalize(value: str | None) -> str:
    return " ".join((value or "").casefold().split())


def _similarity(left: str | None, right: str | None) -> float:
    normalized_left = _normalize(left)
    normalized_right = _normalize(right)
    if not normalized_left or not normalized_right:
        return 0.0
    return SequenceMatcher(None, normalized_left, normalized_right).ratio()


def _relationship_names(person: Person) -> set[str]:
    return {
        _normalize(relationship.related_person_name)
        for relationship in person.relationships
        if _normalize(relationship.related_person_name)
    }


def _residences(person: Person) -> set[str]:
    document = person.document
    return {
        value
        for value in (
            _normalize(person.residence_original),
            _normalize(person.residence_normalized),
            _normalize(document.location_original),
            _normalize(document.location_normalized),
        )
        if value
    }
