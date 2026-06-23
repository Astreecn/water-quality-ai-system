from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.app.database import Base

class WaterSample(Base):
    __tablename__ = "water_samples"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    collection_date = Column(DateTime, nullable=False)
    location = Column(String(255), nullable=False, index=True)
    source_type = Column(String(100), nullable=False)
    status = Column(String(50), default="Registered", nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    measurements = relationship("Measurement", back_populates="sample", uselist=False, cascade="all, delete-orphan")
    report = relationship("Report", back_populates="sample", uselist=False, cascade="all, delete-orphan")

class Measurement(Base):
    __tablename__ = "measurements"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sample_id = Column(Integer, ForeignKey("water_samples.id", ondelete="CASCADE"), unique=True, index=True, nullable=False)

    # Physical Parameters
    temperature = Column(Float, nullable=True)
    turbidity = Column(Float, nullable=True)
    conductivity = Column(Float, nullable=True)
    tds = Column(Float, nullable=True)
    color = Column(String(50), nullable=True)
    odor = Column(String(50), nullable=True)

    # Chemical Parameters
    ph = Column(Float, nullable=True)
    dissolved_oxygen = Column(Float, nullable=True)
    bod = Column(Float, nullable=True)
    cod = Column(Float, nullable=True)
    nitrate = Column(Float, nullable=True)
    phosphate = Column(Float, nullable=True)
    chloride = Column(Float, nullable=True)
    hardness = Column(Float, nullable=True)
    alkalinity = Column(Float, nullable=True)

    # Microbiological Parameters
    total_coliforms = Column(Float, nullable=True)
    fecal_coliforms = Column(Float, nullable=True)
    e_coli = Column(Float, nullable=True)
    total_plate_count = Column(Float, nullable=True)

    recorded_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    sample = relationship("WaterSample", back_populates="measurements")

class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sample_id = Column(Integer, ForeignKey("water_samples.id", ondelete="CASCADE"), unique=True, index=True, nullable=False)
    wqi_score = Column(Float, nullable=False)
    wqi_classification = Column(String(50), nullable=False)
    diagnostic_summary = Column(Text, nullable=False)
    recommendations = Column(Text, nullable=False)
    full_report_markdown = Column(Text, nullable=False)
    generated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    sample = relationship("WaterSample", back_populates="report")
