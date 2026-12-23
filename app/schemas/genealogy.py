from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class RelationshipItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    related_person_name: str
    relationship_type: str = Field(
        description="Relationship to the person, such as father, mother, spouse, child, sibling, or witness."
    )


class ExtractedPerson(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    full_name_original: str = Field(
        description="Name as written in the source, preserving historical spelling."
    )
    full_name_normalized: str = Field(
        description="English transliteration of the name; do not replace the original reading."
    )
    role_in_document: Optional[str] = None
    birth_year_estimated: Optional[int] = None
    age_in_document: Optional[str] = None
    occupation_original: Optional[str] = None
    occupation_english: Optional[str] = None
    residence_original: Optional[str] = None
    residence_normalized: Optional[str] = None
    relationships: list[RelationshipItem] = Field(default_factory=list)
    confidence_score: float = Field(ge=0.0, le=1.0)
    notes: Optional[str] = Field(
        default=None,
        description="Additional context; mark illegible source text as [UNCLEAR] rather than guessing.",
    )


class DocumentExtractionResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    detected_language: str
    document_type: str
    document_date: Optional[str] = None
    location_original: Optional[str] = None
    location_normalized: Optional[str] = None
    full_transcription_original: str
    full_translation_english: str
    people: list[ExtractedPerson] = Field(default_factory=list)
    overall_confidence: float = Field(ge=0.0, le=1.0)
    archivist_notes: Optional[str] = None
