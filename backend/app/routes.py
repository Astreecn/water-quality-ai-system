from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app import models, schemas
from backend.app.services.wqi_calculator import calculate_wqi
from backend.app.services.pdf_generator import generate_pdf_report
from backend.app.agents import run_collection_agent, generate_gemini_report

router = APIRouter(prefix="/api/v1")

# --- Laboratory Profile CRUD ---

@router.get("/laboratory-profile", response_model=schemas.LaboratoryProfileResponse)
def get_laboratory_profile(db: Session = Depends(get_db)):
    profile = db.query(models.LaboratoryProfile).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Laboratory profile not configured.")
    return profile

@router.put("/laboratory-profile", response_model=schemas.LaboratoryProfileResponse)
def update_laboratory_profile(profile_in: schemas.LaboratoryProfileCreate, db: Session = Depends(get_db)):
    profile = db.query(models.LaboratoryProfile).first()
    if not profile:
        profile = models.LaboratoryProfile(**profile_in.model_dump())
        db.add(profile)
    else:
        for k, v in profile_in.model_dump().items():
            setattr(profile, k, v)
    db.commit()
    db.refresh(profile)
    return profile


# --- Standards Lookup ---

@router.get("/standards", response_model=List[schemas.WaterQualityStandardResponse])
def get_standards(sample_type: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(models.WaterQualityStandard)
    if sample_type:
        query = query.filter(models.WaterQualityStandard.sample_type == sample_type)
    return query.all()


# --- Water Samples CRUD ---

@router.post("/samples", response_model=schemas.SampleResponse, status_code=status.HTTP_201_CREATED)
def create_sample(sample_in: schemas.SampleCreate, db: Session = Depends(get_db)):
    # Handle backward-compatibility fields (location -> source_location, source_type -> sample_type)
    loc = sample_in.source_location or sample_in.location
    if not loc:
        raise HTTPException(status_code=400, detail="source_location (or location) is required.")

    stype = sample_in.sample_type or sample_in.source_type or "Drinking Water"
    # Normalize legacy types
    if stype == "Tap":
        stype = "Drinking Water"
    elif stype == "Well":
        stype = "Groundwater"
    elif stype == "Wastewater":
        stype = "Waste Water"
    elif stype in ["River", "Lake"]:
        stype = "Surface Water"

    sname = sample_in.sample_name
    if not sname:
        sname = f"{stype} Sample ({loc})"

    notes_field = sample_in.field_observation or sample_in.notes or "No visible contamination"
    col_by = sample_in.collected_by or sample_in.collector_name or "Unknown Collector"
    rec_by = sample_in.received_by or "Lab Receiver"

    db_sample = models.Sample(
        sample_name=sname,
        sample_type=stype,
        source_location=loc,
        collection_date=sample_in.collection_date,
        registration_date=datetime.utcnow(),
        collected_by=col_by,
        received_by=rec_by,
        field_observation=notes_field,
        status="Registered"
    )
    db.add(db_sample)
    db.commit()
    db.refresh(db_sample)
    return db_sample

@router.get("/samples", response_model=List[schemas.SampleResponse])
def list_samples(
    search: Optional[str] = None,
    type: Optional[str] = None,
    status: Optional[str] = None,
    sort_by: str = "registration_date",
    sort_order: str = "desc",
    page: int = 1,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    # Left join with reports to get the latest WQI and Risk Level
    # We subquery to get the latest report per sample
    from sqlalchemy import func
    latest_report_sub = db.query(
        models.AIReport.sample_id,
        func.max(models.AIReport.generated_date).label("latest_date")
    ).group_by(models.AIReport.sample_id).subquery()

    query = db.query(
        models.Sample.id,
        models.Sample.sample_name,
        models.Sample.sample_type,
        models.Sample.source_location,
        models.Sample.collection_date,
        models.Sample.registration_date,
        models.Sample.collected_by,
        models.Sample.received_by,
        models.Sample.field_observation,
        models.Sample.status,
        models.AIReport.wqi.label("wqi"),
        models.AIReport.risk_level.label("risk_level")
    ).outerjoin(
        latest_report_sub,
        models.Sample.id == latest_report_sub.c.sample_id
    ).outerjoin(
        models.AIReport,
        (models.AIReport.sample_id == latest_report_sub.c.sample_id) &
        (models.AIReport.generated_date == latest_report_sub.c.latest_date)
    )

    # Filtering
    if search:
        query = query.filter(
            (models.Sample.sample_name.ilike(f"%{search}%")) |
            (models.Sample.source_location.ilike(f"%{search}%")) |
            (models.Sample.collected_by.ilike(f"%{search}%")) |
            (models.Sample.received_by.ilike(f"%{search}%"))
        )
    if type:
        query = query.filter(models.Sample.sample_type == type)
    if status:
        query = query.filter(models.Sample.status == status)

    # Sorting
    direction = text(sort_order)
    if sort_by == "sample_name":
        order_col = models.Sample.sample_name
    elif sort_by == "wqi":
        order_col = models.AIReport.wqi
    else:
        order_col = models.Sample.registration_date

    if sort_order == "desc":
        query = query.order_by(order_col.desc())
    else:
        query = query.order_by(order_col.asc())

    # Pagination
    offset = (page - 1) * limit
    samples_list = query.offset(offset).limit(limit).all()

    # Convert rows to dict for pydantic
    results = []
    for r in samples_list:
        results.append(schemas.SampleResponse(
            id=r.id,
            sample_name=r.sample_name,
            sample_type=r.sample_type,
            source_location=r.source_location,
            collection_date=r.collection_date,
            registration_date=r.registration_date,
            collected_by=r.collected_by,
            received_by=r.received_by,
            field_observation=r.field_observation,
            status=r.status,
            wqi=r.wqi,
            risk_level=r.risk_level
        ))
    return results

@router.get("/samples/{id}", response_model=schemas.SampleDetailResponse)
def get_sample(id: int, db: Session = Depends(get_db)):
    db_sample = db.query(models.Sample).filter(models.Sample.id == id).first()
    if not db_sample:
        raise HTTPException(status_code=404, detail="Water sample not found.")
    
    # Left join or fetch latest WQI / Risk Level
    latest_report = db.query(models.AIReport).filter(models.AIReport.sample_id == id).order_by(models.AIReport.generated_date.desc()).first()
    wqi_val = latest_report.wqi if latest_report else None
    risk_val = latest_report.risk_level if latest_report else None

    # Construct the parameters and reports relationships manually to ensure correct response schemas
    return schemas.SampleDetailResponse(
        id=db_sample.id,
        sample_name=db_sample.sample_name,
        sample_type=db_sample.sample_type,
        source_location=db_sample.source_location,
        collection_date=db_sample.collection_date,
        registration_date=db_sample.registration_date,
        collected_by=db_sample.collected_by,
        received_by=db_sample.received_by,
        field_observation=db_sample.field_observation,
        status=db_sample.status,
        wqi=wqi_val,
        risk_level=risk_val,
        parameters=[schemas.ParameterResponse.model_validate(p) for p in db_sample.parameters],
        reports=[schemas.AIReportResponse.model_validate(r) for r in db_sample.reports]
    )

@router.put("/samples/{id}", response_model=schemas.SampleResponse)
def update_sample(id: int, sample_in: schemas.SampleCreate, db: Session = Depends(get_db)):
    db_sample = db.query(models.Sample).filter(models.Sample.id == id).first()
    if not db_sample:
        raise HTTPException(status_code=404, detail="Water sample not found.")

    loc = sample_in.source_location or sample_in.location or db_sample.source_location
    stype = sample_in.sample_type or sample_in.source_type or db_sample.sample_type
    
    db_sample.sample_name = sample_in.sample_name or f"{stype} Sample ({loc})"
    db_sample.sample_type = stype
    db_sample.source_location = loc
    db_sample.collection_date = sample_in.collection_date
    db_sample.collected_by = sample_in.collected_by or sample_in.collector_name or db_sample.collected_by
    db_sample.received_by = sample_in.received_by or db_sample.received_by
    db_sample.field_observation = sample_in.field_observation or sample_in.notes or db_sample.field_observation

    db.commit()
    db.refresh(db_sample)
    
    # Load WQI
    latest_report = db.query(models.AIReport).filter(models.AIReport.sample_id == id).order_by(models.AIReport.generated_date.desc()).first()
    wqi_val = latest_report.wqi if latest_report else None
    risk_val = latest_report.risk_level if latest_report else None

    return schemas.SampleResponse(
        id=db_sample.id,
        sample_name=db_sample.sample_name,
        sample_type=db_sample.sample_type,
        source_location=db_sample.source_location,
        collection_date=db_sample.collection_date,
        registration_date=db_sample.registration_date,
        collected_by=db_sample.collected_by,
        received_by=db_sample.received_by,
        field_observation=db_sample.field_observation,
        status=db_sample.status,
        wqi=wqi_val,
        risk_level=risk_val
    )

@router.delete("/samples/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sample(id: int, db: Session = Depends(get_db)):
    db_sample = db.query(models.Sample).filter(models.Sample.id == id).first()
    if not db_sample:
        raise HTTPException(status_code=404, detail="Water sample not found.")
    db.delete(db_sample)
    db.commit()
    return None


# --- Ingestion of Laboratory Measurements ---

@router.post("/samples/{id}/measurements", response_model=schemas.MeasurementIngestResponse)
def create_measurements(id: int, measurements_in: Dict[str, Any], db: Session = Depends(get_db)):
    # 1. Fetch parent sample
    db_sample = db.query(models.Sample).filter(models.Sample.id == id).first()
    if not db_sample:
        raise HTTPException(status_code=404, detail="Water sample not found.")

    # 2. Fetch standards for validation
    standards_rows = db.query(models.WaterQualityStandard).filter(models.WaterQualityStandard.sample_type == db_sample.sample_type).all()
    standards_list = [
        {
            "parameter_name": std.parameter_name,
            "parameter_label": std.parameter_label,
            "parameter_category": std.parameter_category,
            "min_value": std.min_value,
            "max_value": std.max_value,
            "unit": std.unit,
            "standard_source": std.standard_source
        }
        for std in standards_rows
    ]

    # 3. Clean measurements dictionary: keep only entries with non-null values
    clean_meas = {k: v for k, v in measurements_in.items() if v is not None and v != ""}

    # 4. Run collection validation
    is_valid, errors, warnings = run_collection_agent(clean_meas, standards_list)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": "Data validation failed.", "errors": errors}
        )

    # 5. Clear old parameters and save new parameters
    db.query(models.Parameter).filter(models.Parameter.sample_id == id).delete()
    
    std_map = {std.parameter_name: std for std in standards_rows}
    
    for key, value in clean_meas.items():
        std = std_map.get(key)
        unit = std.unit if std else ""
        db_param = models.Parameter(
            sample_id=id,
            parameter_name=key,
            parameter_value=str(value),
            parameter_unit=unit,
            entered_date=datetime.utcnow()
        )
        db.add(db_param)

    # Update sample status
    db_sample.status = "Measured"
    db.commit()
    db.refresh(db_sample)

    # Format measurements for test compatibility (convert values to floats where numeric)
    meas_response = {}
    for key, value in clean_meas.items():
        try:
            meas_response[key] = float(value)
        except ValueError:
            meas_response[key] = value

    return {
        "status": "success",
        "validation_warnings": warnings,
        "measurements": meas_response
    }


# --- Diagnostics & Reports Orchestration ---

@router.post("/analysis/{sample_id}", response_model=schemas.AIReportResponse)
def analyze_sample(sample_id: int, db: Session = Depends(get_db)):
    # 1. Fetch sample and measurements
    db_sample = db.query(models.Sample).filter(models.Sample.id == sample_id).first()
    if not db_sample:
        raise HTTPException(status_code=404, detail="Water sample not found.")

    if not db_sample.parameters:
        raise HTTPException(status_code=400, detail="Water sample measurements must be uploaded first.")

    # Convert parameter list to dict
    meas_dict = {}
    for p in db_sample.parameters:
        try:
            meas_dict[p.parameter_name] = float(p.parameter_value)
        except ValueError:
            meas_dict[p.parameter_name] = p.parameter_value

    # 2. Calculate dynamic WQI score
    wqi_score, wqi_class = calculate_wqi(meas_dict, db_sample.sample_type, db)

    # 3. Retrieve dynamic standards for this sample type
    standards_rows = db.query(models.WaterQualityStandard).filter(models.WaterQualityStandard.sample_type == db_sample.sample_type).all()
    standards_list = [
        {
            "parameter_name": std.parameter_name,
            "parameter_label": std.parameter_label,
            "parameter_category": std.parameter_category,
            "min_value": std.min_value,
            "max_value": std.max_value,
            "unit": std.unit,
            "standard_source": std.standard_source
        }
        for std in standards_rows
    ]

    # 4. Retrieve Laboratory Profile
    lab_profile = db.query(models.LaboratoryProfile).first()
    if not lab_profile:
        # Default fallback profiles
        lab_profile = models.LaboratoryProfile(
            laboratory_name="Astrext National Environmental Testing Laboratories",
            laboratory_logo="",
            laboratory_address="404 Science & Research Boulevard, Sector 7, Tech City",
            laboratory_email="accreditations@astrext-labs.org",
            laboratory_phone="+1 (555) 420-9900",
            accreditation_number="ISO/IEC 17025 ACCREDITED - NO. ACCR-2026-8899"
        )
    lab_profile_dict = {
        "laboratory_name": lab_profile.laboratory_name,
        "laboratory_address": lab_profile.laboratory_address,
        "laboratory_email": lab_profile.laboratory_email,
        "laboratory_phone": lab_profile.laboratory_phone,
        "accreditation_number": lab_profile.accreditation_number
    }

    sample_meta = {
        "id": db_sample.id,
        "sample_name": db_sample.sample_name,
        "sample_type": db_sample.sample_type,
        "source_location": db_sample.source_location,
        "collection_date": db_sample.collection_date.strftime("%Y-%m-%d %H:%M:%S"),
        "collected_by": db_sample.collected_by,
        "received_by": db_sample.received_by,
        "field_observation": db_sample.field_observation
    }

    # 5. Generate AI Report via Gemini
    ai_report_data = generate_gemini_report(
        sample_meta,
        meas_dict,
        wqi_score,
        wqi_class,
        standards_list,
        lab_profile_dict
    )

    # 6. Save report in DB (Always add as a new record to keep history!)
    db_report = models.AIReport(
        sample_id=sample_id,
        report_text=ai_report_data["report_text"],
        wqi=ai_report_data["wqi"],
        risk_level=ai_report_data["risk_level"],
        recommendations=ai_report_data["recommendations"],
        compliance_status=ai_report_data["compliance_status"],
        ai_model_used=ai_report_data["ai_model_used"],
        generated_date=datetime.utcnow()
    )
    db.add(db_report)

    # Update sample status
    db_sample.status = "Analyzed"
    db.commit()
    db.refresh(db_report)
    db.refresh(db_sample)

    return db_report

@router.get("/reports/{sample_id}", response_model=schemas.AIReportResponse)
def get_report(sample_id: int, db: Session = Depends(get_db)):
    # Returns the latest report generated
    db_report = db.query(models.AIReport).filter(models.AIReport.sample_id == sample_id).order_by(models.AIReport.generated_date.desc()).first()
    if not db_report:
        raise HTTPException(status_code=404, detail="Analysis report not found for this water sample.")
    return db_report

@router.get("/reports/{sample_id}/pdf")
def get_pdf_report(sample_id: int, db: Session = Depends(get_db)):
    db_sample = db.query(models.Sample).filter(models.Sample.id == sample_id).first()
    if not db_sample:
        raise HTTPException(status_code=404, detail="Water sample not found.")
        
    db_report = db.query(models.AIReport).filter(models.AIReport.sample_id == sample_id).order_by(models.AIReport.generated_date.desc()).first()
    if not db_report:
        raise HTTPException(status_code=404, detail="AI report not generated yet for this sample.")
        
    db_profile = db.query(models.LaboratoryProfile).first()
    if not db_profile:
        raise HTTPException(status_code=404, detail="Laboratory Profile details are not configured.")
        
    standards = db.query(models.WaterQualityStandard).filter(models.WaterQualityStandard.sample_type == db_sample.sample_type).all()
    
    pdf_buffer = generate_pdf_report(db_sample, db_report, db_profile, standards)
    
    # Return as StreamingResponse
    headers = {
        'Content-Disposition': f'attachment; filename="Water_Quality_Report_{sample_id}.pdf"'
    }
    return StreamingResponse(pdf_buffer, media_type="application/pdf", headers=headers)


# --- Dashboard API ---

@router.get("/dashboard/stats", response_model=schemas.DashboardStatsResponse)
def get_dashboard_stats(db: Session = Depends(get_db)):
    # Count totals
    total_samples = db.query(models.Sample).count()
    drinking_water = db.query(models.Sample).filter(models.Sample.sample_type == "Drinking Water").count()
    surface_water = db.query(models.Sample).filter(models.Sample.sample_type == "Surface Water").count()
    waste_water = db.query(models.Sample).filter(models.Sample.sample_type == "Waste Water").count()
    industrial_effluent = db.query(models.Sample).filter(models.Sample.sample_type == "Industrial Effluent").count()
    irrigation_water = db.query(models.Sample).filter(models.Sample.sample_type == "Irrigation Water").count()
    groundwater = db.query(models.Sample).filter(models.Sample.sample_type == "Groundwater").count()
    
    pending_analysis = db.query(models.Sample).filter(models.Sample.status != "Analyzed").count()
    completed_analysis = db.query(models.Sample).filter(models.Sample.status == "Analyzed").count()

    # Samples by type distribution
    samples_by_type = [
        schemas.TypeDistribution(type="Drinking Water", count=drinking_water),
        schemas.TypeDistribution(type="Surface Water", count=surface_water),
        schemas.TypeDistribution(type="Waste Water", count=waste_water),
        schemas.TypeDistribution(type="Industrial Effluent", count=industrial_effluent),
        schemas.TypeDistribution(type="Irrigation Water", count=irrigation_water),
        schemas.TypeDistribution(type="Groundwater", count=groundwater),
    ]

    # Monthly trends (Group by month of registration date)
    # Using SQLite strftime function
    monthly_rows = db.execute(text(
        "SELECT strftime('%Y-%m', registration_date) as month, COUNT(id) as count "
        "FROM samples "
        "GROUP BY month "
        "ORDER BY month ASC "
        "LIMIT 12"
    )).all()
    monthly_trends = [schemas.MonthlyTrend(month=row.month, count=row.count) for row in monthly_rows]
    if not monthly_trends:
        current_month = datetime.utcnow().strftime("%Y-%m")
        monthly_trends = [schemas.MonthlyTrend(month=current_month, count=0)]

    # WQI trends (Latest 10 analyzed samples)
    # We query the latest report for each sample
    wqi_rows = db.execute(text(
        "SELECT s.id as sample_id, s.sample_name as sample_name, r.wqi as wqi, s.registration_date as date "
        "FROM samples s "
        "JOIN ai_reports r ON s.id = r.sample_id "
        "WHERE r.id = (SELECT id FROM ai_reports WHERE sample_id = s.id ORDER BY generated_date DESC LIMIT 1) "
        "ORDER BY s.registration_date DESC "
        "LIMIT 10"
    )).all()
    wqi_trends = [
        schemas.WqiTrendItem(
            sample_id=row.sample_id,
            sample_name=row.sample_name,
            wqi=row.wqi or 50.0,
            date=row.date
        )
        for row in wqi_rows
    ]

    # Failed Parameter Trends
    # We evaluate all parameter records dynamically against standards and count exceedances
    exceedance_counts = {}
    
    all_params = db.query(models.Parameter).all()
    # Pre-cache standards
    all_standards = db.query(models.WaterQualityStandard).all()
    standards_by_type = {}
    for std in all_standards:
        if std.sample_type not in standards_by_type:
            standards_by_type[std.sample_type] = {}
        standards_by_type[std.sample_type][std.parameter_name] = std

    for p in all_params:
        # Load parent sample type
        parent = db.query(models.Sample).filter(models.Sample.id == p.sample_id).first()
        if not parent:
            continue
            
        std_dict = standards_by_type.get(parent.sample_type, {})
        std = std_dict.get(p.parameter_name)
        if not std:
            continue
            
        try:
            val_float = float(p.parameter_value)
            is_exceeded = False
            if std.min_value is not None and val_float < std.min_value:
                is_exceeded = True
            if std.max_value is not None and val_float > std.max_value:
                is_exceeded = True
                
            if is_exceeded:
                p_label = std.parameter_label or p.parameter_name
                exceedance_counts[p_label] = exceedance_counts.get(p_label, 0) + 1
        except ValueError:
            # String comparison
            if str(p.parameter_value).lower() not in ["clear", "odorless", "none", "n/a", "no"]:
                p_label = std.parameter_label or p.parameter_name
                exceedance_counts[p_label] = exceedance_counts.get(p_label, 0) + 1

    failed_parameter_trends = [
        schemas.FailedParameterItem(parameter=k, count=v)
        for k, v in sorted(exceedance_counts.items(), key=lambda x: x[1], reverse=True)
    ][:10]

    # Compliance Status Distribution
    compliance_rows = db.execute(text(
        "SELECT r.compliance_status as status, COUNT(r.id) as count "
        "FROM ai_reports r "
        "WHERE r.id = (SELECT id FROM ai_reports WHERE sample_id = r.sample_id ORDER BY generated_date DESC LIMIT 1) "
        "GROUP BY status"
    )).all()
    
    compliance_distribution = [
        schemas.ComplianceDistributionItem(status=row.status or "Unknown", count=row.count)
        for row in compliance_rows
    ]
    if not compliance_distribution:
        compliance_distribution = [schemas.ComplianceDistributionItem(status="Compliant", count=0)]

    # Recent activity (Latest 5 registered samples)
    recent_rows = db.query(models.Sample).order_by(models.Sample.registration_date.desc()).limit(5).all()
    recent_activity = [
        schemas.RecentActivityItem(
            id=r.id,
            sample_name=r.sample_name,
            sample_type=r.sample_type,
            status=r.status,
            date=r.registration_date
        )
        for r in recent_rows
    ]

    return schemas.DashboardStatsResponse(
        total_samples=total_samples,
        drinking_water=drinking_water,
        surface_water=surface_water,
        waste_water=waste_water,
        industrial_effluent=industrial_effluent,
        irrigation_water=irrigation_water,
        groundwater=groundwater,
        pending_analysis=pending_analysis,
        completed_analysis=completed_analysis,
        samples_by_type=samples_by_type,
        monthly_trends=monthly_trends,
        wqi_trends=wqi_trends,
        failed_parameter_trends=failed_parameter_trends,
        compliance_distribution=compliance_distribution,
        recent_activity=recent_activity
    )
