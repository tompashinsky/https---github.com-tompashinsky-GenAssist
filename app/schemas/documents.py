from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.genealogy import DocumentExtractionResult


class DocumentAnalysisResponse(BaseModel):
    document_id: int
    extraction: DocumentExtractionResult


class DocumentListItem(BaseModel):
    id: int
    filename: str
    document_type: str
    document_date: str | None
    location_normalized: str | None
    people_count: int


class SavedDocument(DocumentExtractionResult):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    uploaded_at: datetime
