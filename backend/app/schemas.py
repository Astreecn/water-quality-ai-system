from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict, Field, computed_field

# --- Laboratory Profile ---
class LaboratoryProfileBase(BaseModel):
    laboratory_name: str = Field(..., min_length=1, max_length=255)
    laboratory_logo: Optional[str] = None
    laboratory_address: str = Field(..., min_length=1, max_length=255)
    laboratory_email: str = Field(..., min_length=1, max_length=100)
    laboratory_phone: str = Field(..., min_length=1, max_length=50)
    accreditation_number: str = Field(..., min_length=1, max_length=100)

class LaboratoryProfileCreate(LaboratoryProfileBase):
    pass

class LaboratoryProfileResponse(LaboratoryProfileBase):
    id: int
    
    model_config = ConfigDict(from_attributes=True)

# --- Water Quality Standard ---
class WaterQualityStandardBase(BaseModel):
    sample_type: str
    parameter_name: str
    parameter_category: str
    parameter_label: str
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    unit: Optional[str] = None
    standard_source: Optional[str] = None

class WaterQualityStandardResponse(WaterQualityStandardBase):
    id: int

    model_config = ConfigDict(from_attributes=True)

# --- Parameter ---
class ParameterBase(BaseModel):
    parameter_name: str
    parameter_value: str
    parameter_unit: Optional[str] = None

class ParameterCreate(ParameterBase):
    pass

class ParameterResponse(ParameterBase):
    id: int
    sample_id: int
    entered_date: datetime

    model_config = ConfigDict(from_attributes=True)

# --- AI Report ---
class AIReportResponse(BaseModel):
    id: int
    sample_id: int
    report_text: str
    wqi: Optional[float] = None
    risk_level: Optional[str] = None
    recommendations: Optional[str] = None
    compliance_status: Optional[str] = None
    ai_model_used: str
    generated_date: datetime

    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def wqi_score(self) -> Optional[float]:
        return self.wqi

    @computed_field
    @property
    def wqi_classification(self) -> Optional[str]:
        if self.wqi is None:
            return "Poor"
        if self.wqi <= 25.0:
            return "Excellent"
        elif self.wqi <= 50.0:
            return "Good"
        elif self.wqi <= 75.0:
            return "Poor"
        elif self.wqi <= 100.0:
            return "Very Poor"
        else:
            return "Unsuitable"

    @computed_field
    @property
    def full_report_markdown(self) -> str:
        return self.report_text

# --- Sample ---
class SampleBase(BaseModel):
    sample_name: Optional[str] = None
    sample_type: Optional[str] = None
    source_location: Optional[str] = None
    collection_date: datetime
    collected_by: Optional[str] = None
    received_by: Optional[str] = None
    field_observation: Optional[str] = None
    
    # Backwards compatibility fields
    location: Optional[str] = None
    source_type: Optional[str] = None
    collector_name: Optional[str] = None
    notes: Optional[str] = None

class SampleCreate(SampleBase):
    pass

class SampleResponse(BaseModel):
    id: int
    sample_name: str
    sample_type: str
    source_location: str
    collection_date: datetime
    registration_date: datetime
    collected_by: Optional[str] = None
    received_by: Optional[str] = None
    field_observation: Optional[str] = None
    status: str
    wqi: Optional[float] = None
    risk_level: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class SampleDetailResponse(SampleResponse):
    parameters: List[ParameterResponse] = []
    reports: List[AIReportResponse] = []

    model_config = ConfigDict(from_attributes=True)

# --- Ingestion ---
class MeasurementIngestResponse(BaseModel):
    status: str
    validation_warnings: List[str]
    measurements: Dict[str, Any]

# --- Dashboard Stats ---
class MonthlyTrend(BaseModel):
    month: str
    count: int

class TypeDistribution(BaseModel):
    type: str
    count: int

class WqiTrendItem(BaseModel):
    sample_id: int
    sample_name: str
    wqi: float
    date: str

class FailedParameterItem(BaseModel):
    parameter: str
    count: int

class ComplianceDistributionItem(BaseModel):
    status: str
    count: int

class RecentActivityItem(BaseModel):
    id: int
    sample_name: str
    sample_type: str
    status: str
    date: datetime

class DashboardStatsResponse(BaseModel):
    total_samples: int
    drinking_water: int
    surface_water: int
    waste_water: int
    industrial_effluent: int
    irrigation_water: int
    groundwater: int
    pending_analysis: int
    completed_analysis: int
    
    samples_by_type: List[TypeDistribution]
    monthly_trends: List[MonthlyTrend]
    wqi_trends: List[WqiTrendItem]
    failed_parameter_trends: List[FailedParameterItem]
    compliance_distribution: List[ComplianceDistributionItem]
    recent_activity: List[RecentActivityItem]
