from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app import models, schemas
from backend.app.services.wqi_calculator import calculate_wqi
from backend.app.agents import run_collection_agent, run_analysis_agent, run_report_agent

router = APIRouter(prefix="/api/v1")

# --- Water Samples CRUD ---

@router.post("/samples", response_model=schemas.WaterSampleResponse, status_code=status.HTTP_201_CREATED)
def create_sample(sample_in: schemas.WaterSampleCreate, db: Session = Depends(get_db)):
    db_sample = models.WaterSample(
        collection_date=sample_in.collection_date,
        location=sample_in.location,
        source_type=sample_in.source_type,
        notes=sample_in.notes,
        status="Registered"
    )
    db.add(db_sample)
    db.commit()
    db.refresh(db_sample)
    return db_sample

@router.get("/samples", response_model=List[schemas.WaterSampleResponse])
def list_samples(location: Optional[str] = None, status: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(models.WaterSample)
    if location:
        query = query.filter(models.WaterSample.location.ilike(f"%{location}%"))
    if status:
        query = query.filter(models.WaterSample.status == status)
    return query.order_by(models.WaterSample.id.desc()).all()

@router.get("/samples/{id}", response_model=schemas.WaterSampleDetailResponse)
def get_sample(id: int, db: Session = Depends(get_db)):
    db_sample = db.query(models.WaterSample).filter(models.WaterSample.id == id).first()
    if not db_sample:
        raise HTTPException(status_code=404, detail="Water sample not found.")
    return db_sample

# --- Ingestion of Laboratory Measurements ---

@router.post("/samples/{id}/measurements", response_model=schemas.MeasurementIngestResponse)
def create_measurements(id: int, measurements_in: schemas.MeasurementCreate, db: Session = Depends(get_db)):
    # 1. Fetch parent sample
    db_sample = db.query(models.WaterSample).filter(models.WaterSample.id == id).first()
    if not db_sample:
        raise HTTPException(status_code=404, detail="Water sample not found.")

    # 2. Run Data Collection Agent validation
    meas_dict = measurements_in.model_dump()
    is_valid, errors, warnings = run_collection_agent(meas_dict)

    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": "Data validation failed.", "errors": errors}
        )

    # 3. Save measurements to DB (check if already exists to overwrite or create new)
    db_meas = db.query(models.Measurement).filter(models.Measurement.sample_id == id).first()
    if db_meas:
        # Update existing
        for key, value in meas_dict.items():
            setattr(db_meas, key, value)
    else:
        # Create new
        db_meas = models.Measurement(sample_id=id, **meas_dict)
        db.add(db_meas)

    # Update sample status
    db_sample.status = "Measured"
    db.commit()
    db.refresh(db_meas)
    db.refresh(db_sample)

    return {
        "status": "success",
        "validation_warnings": warnings,
        "measurements": db_meas
    }

# --- Diagnostics & Reports Orchestration ---

@router.post("/analysis/{sample_id}", response_model=schemas.ReportResponse)
def analyze_sample(sample_id: int, db: Session = Depends(get_db)):
    # 1. Fetch sample and measurements
    db_sample = db.query(models.WaterSample).filter(models.WaterSample.id == sample_id).first()
    if not db_sample:
        raise HTTPException(status_code=404, detail="Water sample not found.")

    db_meas = db.query(models.Measurement).filter(models.Measurement.sample_id == sample_id).first()
    if not db_meas:
        raise HTTPException(status_code=400, detail="Water sample measurements must be uploaded first.")

    # 2. Calculate dynamic WQI score
    meas_dict = {c.name: getattr(db_meas, c.name) for c in db_meas.__table__.columns if c.name not in ["id", "sample_id", "recorded_at"]}
    wqi_score, wqi_class = calculate_wqi(meas_dict)

    # 3. Run Analysis Agent
    analysis_res = run_analysis_agent(meas_dict, wqi_score, wqi_class, db_sample.source_type)

    # 4. Run Report Agent to compile Markdown
    sample_meta = {
        "id": db_sample.id,
        "collection_date": db_sample.collection_date,
        "location": db_sample.location,
        "source_type": db_sample.source_type,
        "status": "Analyzed",
        "notes": db_sample.notes
    }
    full_markdown = run_report_agent(sample_meta, meas_dict, analysis_res)

    # 5. Save report to DB (overwrite if already exists)
    db_report = db.query(models.Report).filter(models.Report.sample_id == sample_id).first()
    if db_report:
        db_report.wqi_score = wqi_score
        db_report.wqi_classification = wqi_class
        db_report.diagnostic_summary = analysis_res["diagnostic_summary"]
        db_report.recommendations = analysis_res["recommendations"]
        db_report.full_report_markdown = full_markdown
    else:
        db_report = models.Report(
            sample_id=sample_id,
            wqi_score=wqi_score,
            wqi_classification=wqi_class,
            diagnostic_summary=analysis_res["diagnostic_summary"],
            recommendations=analysis_res["recommendations"],
            full_report_markdown=full_markdown
        )
        db.add(db_report)

    # Update sample status
    db_sample.status = "Analyzed"
    db.commit()
    db.refresh(db_report)
    db.refresh(db_sample)

    return db_report

@router.get("/reports/{sample_id}", response_model=schemas.ReportResponse)
def get_report(sample_id: int, db: Session = Depends(get_db)):
    db_report = db.query(models.Report).filter(models.Report.sample_id == sample_id).first()
    if not db_report:
        raise HTTPException(status_code=404, detail="Analysis report not found for this water sample.")
    return db_report
