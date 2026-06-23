from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field

# --- Measurements ---
class MeasurementBase(BaseModel):
    # Physical
    temperature: Optional[float] = Field(None, description="Water temperature in °C")
    turbidity: Optional[float] = Field(None, description="Turbidity in NTU")
    conductivity: Optional[float] = Field(None, description="Electrical conductivity in µS/cm")
    tds: Optional[float] = Field(None, description="Total Dissolved Solids in mg/L")
    color: Optional[str] = Field(None, description="Qualitative color description")
    odor: Optional[str] = Field(None, description="Qualitative odor description")

    # Chemical
    ph: Optional[float] = Field(None, description="Acidity scale (0.0 to 14.0)")
    dissolved_oxygen: Optional[float] = Field(None, description="Dissolved Oxygen in mg/L")
    bod: Optional[float] = Field(None, description="Biochemical Oxygen Demand in mg/L")
    cod: Optional[float] = Field(None, description="Chemical Oxygen Demand in mg/L")
    nitrate: Optional[float] = Field(None, description="Nitrate level in mg/L")
    phosphate: Optional[float] = Field(None, description="Phosphate level in mg/L")
    chloride: Optional[float] = Field(None, description="Chloride level in mg/L")
    hardness: Optional[float] = Field(None, description="Total Hardness in mg/L as CaCO3")
    alkalinity: Optional[float] = Field(None, description="Total Alkalinity in mg/L as CaCO3")

    # Microbiological
    total_coliforms: Optional[float] = Field(None, description="Total Coliforms in CFU/100mL or MPN/100mL")
    fecal_coliforms: Optional[float] = Field(None, description="Fecal Coliforms in CFU/100mL")
    e_coli: Optional[float] = Field(None, description="E. coli in CFU/100mL")
    total_plate_count: Optional[float] = Field(None, description="Total Plate Count in CFU/mL")

class MeasurementCreate(MeasurementBase):
    pass

class MeasurementResponse(MeasurementBase):
    id: int
    sample_id: int
    recorded_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class MeasurementIngestResponse(BaseModel):
    status: str
    validation_warnings: List[str]
    measurements: MeasurementResponse


# --- Reports ---
class ReportResponse(BaseModel):
    id: int
    sample_id: int
    wqi_score: float
    wqi_classification: str
    diagnostic_summary: str
    recommendations: str
    full_report_markdown: str
    generated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Water Samples ---
class WaterSampleBase(BaseModel):
    collection_date: datetime
    location: str = Field(..., min_length=1, max_length=255)
    source_type: str = Field(..., min_length=1, max_length=100)
    notes: Optional[str] = None

class WaterSampleCreate(WaterSampleBase):
    pass

class WaterSampleResponse(WaterSampleBase):
    id: int
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class WaterSampleDetailResponse(WaterSampleResponse):
    measurements: Optional[MeasurementResponse] = None
    report: Optional[ReportResponse] = None

    model_config = ConfigDict(from_attributes=True)
