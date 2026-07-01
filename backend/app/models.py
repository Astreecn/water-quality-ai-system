from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.app.database import Base

class Sample(Base):
    __tablename__ = "samples"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sample_name = Column(String(255), nullable=False)
    sample_type = Column(String(100), nullable=False) # e.g. Drinking Water, Groundwater, etc.
    source_location = Column(String(255), nullable=False, index=True)
    collection_date = Column(DateTime, nullable=False)
    registration_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    collected_by = Column(String(100), nullable=True)
    received_by = Column(String(100), nullable=True)
    field_observation = Column(Text, nullable=True) # Textual observations: e.g. "Slight turbidity observed"
    status = Column(String(50), default="Registered", nullable=False) # Registered, Measured, Analyzed

    # Relationships
    parameters = relationship("Parameter", back_populates="sample", cascade="all, delete-orphan")
    reports = relationship("AIReport", back_populates="sample", cascade="all, delete-orphan")

class Parameter(Base):
    __tablename__ = "parameters"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sample_id = Column(Integer, ForeignKey("samples.id", ondelete="CASCADE"), index=True, nullable=False)
    parameter_name = Column(String(100), nullable=False) # e.g. ph, tds, lead, color
    parameter_value = Column(String(255), nullable=False) # Stored as String to support text values like "Clear", "Odorless"
    parameter_unit = Column(String(50), nullable=True)
    entered_date = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    sample = relationship("Sample", back_populates="parameters")

class AIReport(Base):
    __tablename__ = "ai_reports"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sample_id = Column(Integer, ForeignKey("samples.id", ondelete="CASCADE"), index=True, nullable=False)
    report_text = Column(Text, nullable=False) # The full report (markdown format)
    wqi = Column(Float, nullable=True) # Computed WQI score
    risk_level = Column(String(50), nullable=True) # e.g. Low, Medium, High, Critical
    recommendations = Column(Text, nullable=True) # Actionable recommendations
    compliance_status = Column(String(100), nullable=True) # e.g. Compliant, Non-Compliant
    ai_model_used = Column(String(50), default="gemini-2.5-flash", nullable=False)
    generated_date = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    sample = relationship("Sample", back_populates="reports")

class WaterQualityStandard(Base):
    __tablename__ = "water_quality_standards"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sample_type = Column(String(100), nullable=False, index=True) # e.g. Drinking Water
    parameter_name = Column(String(100), nullable=False) # e.g. ph, tds
    parameter_category = Column(String(50), nullable=False) # Physical, Chemical, Microbiological, Heavy Metals
    parameter_label = Column(String(100), nullable=False) # e.g. pH Value, TDS
    min_value = Column(Float, nullable=True) # min allowed limit (e.g. 6.5 for pH)
    max_value = Column(Float, nullable=True) # max allowed limit (e.g. 8.5 for pH, 500 for TDS)
    unit = Column(String(50), nullable=True) # e.g. mg/L
    standard_source = Column(String(100), nullable=True) # e.g. WHO Guidelines

class LaboratoryProfile(Base):
    __tablename__ = "laboratory_profiles"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    laboratory_name = Column(String(255), nullable=False)
    laboratory_logo = Column(Text, nullable=True) # Base64 encoded logo string or file path
    laboratory_address = Column(String(255), nullable=False)
    laboratory_email = Column(String(100), nullable=False)
    laboratory_phone = Column(String(50), nullable=False)
    accreditation_number = Column(String(100), nullable=False)
