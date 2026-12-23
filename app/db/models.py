from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship as orm_relationship

from app.db.database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    uploaded_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    detected_language = Column(String, nullable=False)
    document_type = Column(String, nullable=False)
    document_date = Column(String, nullable=True)
    location_original = Column(String, nullable=True)
    location_normalized = Column(String, nullable=True)
    full_transcription_original = Column(Text, nullable=False)
    full_translation_english = Column(Text, nullable=False)
    overall_confidence = Column(Float, nullable=False)
    archivist_notes = Column(Text, nullable=True)
    embedding_json = Column(Text, nullable=True)

    people = orm_relationship(
        "Person",
        back_populates="document",
        cascade="all, delete-orphan",
    )


class Person(Base):
    __tablename__ = "people"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    full_name_original = Column(String, nullable=False)
    full_name_normalized = Column(String, nullable=False, index=True)
    role_in_document = Column(String, nullable=True)
    birth_year_estimated = Column(Integer, nullable=True)
    age_in_document = Column(String, nullable=True)
    occupation_original = Column(String, nullable=True)
    occupation_english = Column(String, nullable=True)
    residence_original = Column(String, nullable=True)
    residence_normalized = Column(String, nullable=True)
    confidence_score = Column(Float, nullable=False)
    notes = Column(Text, nullable=True)

    document = orm_relationship("Document", back_populates="people")
    relationships = orm_relationship(
        "Relationship",
        back_populates="person",
        cascade="all, delete-orphan",
    )


class Relationship(Base):
    __tablename__ = "relationships"

    id = Column(Integer, primary_key=True, index=True)
    person_id = Column(Integer, ForeignKey("people.id"), nullable=False)
    related_person_name = Column(String, nullable=False)
    relationship_type = Column(String, nullable=False)

    person = orm_relationship("Person", back_populates="relationships")
