import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from google.genai.errors import ServerError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.embeddings import generate_embedding
from app.core.extractor import extract_document_data
from app.db.database import get_db
from app.db.models import Document, Person, Relationship
from app.schemas.documents import (
    DocumentAnalysisResponse,
    DocumentListItem,
    SavedDocument,
)

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("/analyze", response_model=DocumentAnalysisResponse)
async def analyze_document(
    file: UploadFile = File(...),
    context: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> DocumentAnalysisResponse:
    mime_type = file.content_type or ""
    if mime_type != "application/pdf" and not mime_type.startswith("image/"):
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Upload an image or PDF.",
        )

    file_bytes = await file.read()
    try:
        extraction = await extract_document_data(file_bytes, mime_type, context)
        embedding_text = (
            f"{extraction.full_translation_english}\n\n"
            f"{extraction.full_transcription_original}"
        )
        embedding = await generate_embedding(embedding_text)
    except ServerError as exc:
        raise HTTPException(
            status_code=503,
            detail="Document analysis is temporarily unavailable. Please retry shortly.",
            headers={"Retry-After": "30"},
        ) from exc

    document = Document(
        filename=file.filename or "uploaded-document",
        detected_language=extraction.detected_language,
        document_type=extraction.document_type,
        document_date=extraction.document_date,
        location_original=extraction.location_original,
        location_normalized=extraction.location_normalized,
        full_transcription_original=extraction.full_transcription_original,
        full_translation_english=extraction.full_translation_english,
        overall_confidence=extraction.overall_confidence,
        archivist_notes=extraction.archivist_notes,
        embedding_json=json.dumps(embedding),
        people=[
            Person(
                full_name_original=person.full_name_original,
                full_name_normalized=person.full_name_normalized,
                role_in_document=person.role_in_document,
                birth_year_estimated=person.birth_year_estimated,
                age_in_document=person.age_in_document,
                occupation_original=person.occupation_original,
                occupation_english=person.occupation_english,
                residence_original=person.residence_original,
                residence_normalized=person.residence_normalized,
                confidence_score=person.confidence_score,
                notes=person.notes,
                relationships=[
                    Relationship(
                        related_person_name=relationship.related_person_name,
                        relationship_type=relationship.relationship_type,
                    )
                    for relationship in person.relationships
                ],
            )
            for person in extraction.people
        ],
    )
    with db.begin():
        db.add(document)
        db.flush()
    db.refresh(document)

    return DocumentAnalysisResponse(
        document_id=document.id,
        extraction=extraction,
    )


@router.get("", response_model=list[DocumentListItem])
def list_documents(db: Session = Depends(get_db)) -> list[DocumentListItem]:
    people_count = (
        select(func.count(Person.id))
        .where(Person.document_id == Document.id)
        .scalar_subquery()
    )
    rows = db.execute(
        select(Document, people_count.label("people_count")).order_by(
            Document.uploaded_at.desc()
        )
    )
    return [
        DocumentListItem(
            id=document.id,
            filename=document.filename,
            document_type=document.document_type,
            document_date=document.document_date,
            location_normalized=document.location_normalized,
            people_count=count,
        )
        for document, count in rows
    ]


@router.get("/{document_id}", response_model=SavedDocument)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
) -> SavedDocument:
    statement = (
        select(Document)
        .options(
            selectinload(Document.people).selectinload(Person.relationships)
        )
        .where(Document.id == document_id)
    )
    document = db.execute(statement).scalar_one_or_none()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return SavedDocument.model_validate(document)
