import logging
from datetime import datetime
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from backend.app.config import settings

logger = logging.getLogger("water-quality-db")

# For SQLite, check_same_thread needs to be False
connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL, connect_args=connect_args
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_param_unit_fallback(param_name: str) -> str:
    units = {
        "temperature": "°C",
        "turbidity": "NTU",
        "conductivity": "µS/cm",
        "electrical_conductivity": "µS/cm",
        "tds": "mg/L",
        "tss": "mg/L",
        "ph": "pH Units",
        "dissolved_oxygen": "mg/L",
        "bod": "mg/L",
        "cod": "mg/L",
        "nitrate": "mg/L",
        "nitrite": "mg/L",
        "phosphate": "mg/L",
        "chloride": "mg/L",
        "sulphate": "mg/L",
        "fluoride": "mg/L",
        "ammonia": "mg/L",
        "oil_and_grease": "mg/L",
        "lead": "mg/L",
        "cadmium": "mg/L",
        "chromium": "mg/L",
        "mercury": "mg/L",
        "sodium": "mg/L",
        "calcium": "mg/L",
        "magnesium": "mg/L",
        "sodium_adsorption_ratio_sar": "ratio",
        "hardness": "mg/L",
        "iron": "mg/L",
        "total_coliforms": "MPN/100mL",
        "fecal_coliforms": "CFU/100mL",
        "e_coli": "MPN/100mL",
        "total_plate_count": "CFU/mL"
    }
    return units.get(param_name.lower(), "mg/L")

def run_migrations(db: Session):
    """
    Programmatic schema migration.
    Ports data from the old flat schema (water_samples, measurements, reports)
    to the new dynamic relational schema (samples, parameters, ai_reports).
    """
    try:
        inspector = inspect(engine)
        existing_tables = inspector.get_table_names()
        
        # Check if old water_samples table exists but samples was just created
        if "water_samples" in existing_tables and "samples" in existing_tables:
            logger.info("Migrating legacy database schema...")
            
            # 1. Fetch legacy samples
            old_samples = db.execute(text(
                "SELECT id, collection_date, location, source_type, collector_name, status, notes, created_at "
                "FROM water_samples"
            )).all()
            
            for s in old_samples:
                # Map old source type to new sample type option
                stype = s.source_type
                if stype == "Tap":
                    stype = "Drinking Water"
                elif stype == "Well":
                    stype = "Groundwater"
                elif stype == "Wastewater":
                    stype = "Waste Water"
                elif stype in ["River", "Lake"]:
                    stype = "Surface Water"
                else:
                    stype = "Drinking Water"
                
                # Check for existing sample in new table to prevent conflict
                exists = db.execute(text("SELECT 1 FROM samples WHERE id = :id"), {"id": s.id}).scalar()
                if exists:
                    continue

                db.execute(text("""
                    INSERT INTO samples (id, sample_name, sample_type, source_location, collection_date, registration_date, collected_by, received_by, field_observation, status)
                    VALUES (:id, :name, :type, :loc, :col_date, :reg_date, :col_by, :rec_by, :field_obs, :status)
                """), {
                    "id": s.id,
                    "name": f"{stype} Sample ({s.location})",
                    "type": stype,
                    "loc": s.location,
                    "col_date": s.collection_date,
                    "reg_date": s.created_at,
                    "col_by": s.collector_name,
                    "rec_by": "Lab Receiver",
                    "field_obs": s.notes or "No visible contamination",
                    "status": s.status
                })
            
            # 2. Fetch and migrate legacy measurements
            if "measurements" in existing_tables:
                columns = [col["name"] for col in inspector.get_columns("measurements")]
                old_measurements = db.execute(text("SELECT * FROM measurements")).all()
                for m in old_measurements:
                    m_dict = dict(zip(columns, m))
                    sample_id = m_dict.get("sample_id")
                    recorded_at = m_dict.get("recorded_at") or datetime.utcnow()
                    
                    if not sample_id:
                        continue
                        
                    for param_name, param_val in m_dict.items():
                        if param_name in ["id", "sample_id", "recorded_at"] or param_val is None:
                            continue
                        
                        # Check duplicate
                        exists = db.execute(text(
                            "SELECT 1 FROM parameters WHERE sample_id = :sid AND parameter_name = :name"
                        ), {"sid": sample_id, "name": param_name}).scalar()
                        if exists:
                            continue
                            
                        unit = get_param_unit_fallback(param_name)
                        db.execute(text("""
                            INSERT INTO parameters (sample_id, parameter_name, parameter_value, parameter_unit, entered_date)
                            VALUES (:sample_id, :name, :val, :unit, :entered_date)
                        """), {
                            "sample_id": sample_id,
                            "name": param_name,
                            "val": str(param_val),
                            "unit": unit,
                            "entered_date": recorded_at
                        })
            
            # 3. Fetch and migrate legacy reports
            if "reports" in existing_tables:
                old_reports = db.execute(text(
                    "SELECT id, sample_id, wqi_score, wqi_classification, diagnostic_summary, recommendations, full_report_markdown, generated_at "
                    "FROM reports"
                )).all()
                for r in old_reports:
                    # Check duplicate
                    exists = db.execute(text("SELECT 1 FROM ai_reports WHERE id = :id"), {"id": r.id}).scalar()
                    if exists:
                        continue
                        
                    r_level = "Low"
                    if r.wqi_classification in ["Poor", "Very Poor"]:
                        r_level = "Medium"
                    elif r.wqi_classification == "Unsuitable":
                        r_level = "High"
                        
                    db.execute(text("""
                        INSERT INTO ai_reports (id, sample_id, report_text, wqi, risk_level, recommendations, compliance_status, ai_model_used, generated_date)
                        VALUES (:id, :sample_id, :report_text, :wqi, :risk_level, :recs, :comp, :model, :gen_date)
                    """), {
                        "id": r.id,
                        "sample_id": r.sample_id,
                        "report_text": r.full_report_markdown,
                        "wqi": r.wqi_score,
                        "risk_level": r_level,
                        "recs": r.recommendations,
                        "comp": r.wqi_classification,
                        "model": "gemini-2.5-flash",
                        "gen_date": r.generated_at
                    })
            
            db.commit()
            
            # Clean up old legacy tables
            logger.info("Dropping legacy tables...")
            db.execute(text("DROP TABLE IF EXISTS reports"))
            db.execute(text("DROP TABLE IF EXISTS measurements"))
            db.execute(text("DROP TABLE IF EXISTS water_samples"))
            db.commit()
            logger.info("Legacy schema migration completed successfully.")
    except Exception as e:
        logger.error(f"Migration error: {e}")
        db.rollback()

def seed_database_records(db: Session):
    """
    Seeds WaterQualityStandard definitions and LaboratoryProfile if they are empty.
    """
    try:
        # 1. Check standards
        standards_count = db.execute(text("SELECT COUNT(*) FROM water_quality_standards")).scalar()
        if standards_count == 0:
            logger.info("Seeding Water Quality Standards table...")
            
            # Standards definition array
            # (sample_type, parameter_name, parameter_category, parameter_label, min_value, max_value, unit, standard_source)
            standards = [
                # --- Drinking Water ---
                ("Drinking Water", "temperature", "Physical", "Temperature", None, 25.0, "°C", "WHO Guidelines"),
                ("Drinking Water", "color", "Physical", "Color", None, 15.0, "Pt-Co", "WHO Guidelines"),
                ("Drinking Water", "odor", "Physical", "Odor", None, 3.0, "TON", "WHO Guidelines"),
                ("Drinking Water", "turbidity", "Physical", "Turbidity", None, 5.0, "NTU", "WHO Guidelines"),
                ("Drinking Water", "ph", "Chemical", "pH Value", 6.5, 8.5, "pH Units", "WHO Guidelines"),
                ("Drinking Water", "electrical_conductivity", "Chemical", "Electrical Conductivity", None, 1000.0, "µS/cm", "WHO Guidelines"),
                ("Drinking Water", "tds", "Chemical", "Total Dissolved Solids (TDS)", None, 500.0, "mg/L", "WHO Guidelines"),
                ("Drinking Water", "dissolved_oxygen", "Chemical", "Dissolved Oxygen", 5.0, None, "mg/L", "US EPA Guidelines"),
                ("Drinking Water", "nitrate", "Chemical", "Nitrate", None, 50.0, "mg/L", "WHO Guidelines"),
                ("Drinking Water", "nitrite", "Chemical", "Nitrite", None, 3.0, "mg/L", "WHO Guidelines"),
                ("Drinking Water", "chloride", "Chemical", "Chloride", None, 250.0, "mg/L", "WHO Guidelines"),
                ("Drinking Water", "sulphate", "Chemical", "Sulphate", None, 250.0, "mg/L", "WHO Guidelines"),
                ("Drinking Water", "fluoride", "Chemical", "Fluoride", None, 1.5, "mg/L", "WHO Guidelines"),
                ("Drinking Water", "total_coliforms", "Microbiological", "Total Coliforms", None, 0.0, "MPN/100mL", "WHO Guidelines"),
                ("Drinking Water", "e_coli", "Microbiological", "E. coli", None, 0.0, "MPN/100mL", "WHO Guidelines"),
                
                # --- Surface Water ---
                ("Surface Water", "temperature", "Physical", "Temperature", None, 30.0, "°C", "EPA Standards"),
                ("Surface Water", "color", "Physical", "Color", None, 75.0, "Pt-Co", "EPA Standards"),
                ("Surface Water", "odor", "Physical", "Odor", None, 5.0, "TON", "EPA Standards"),
                ("Surface Water", "turbidity", "Physical", "Turbidity", None, 50.0, "NTU", "EPA Standards"),
                ("Surface Water", "ph", "Chemical", "pH Value", 6.0, 9.0, "pH Units", "EPA Standards"),
                ("Surface Water", "conductivity", "Chemical", "Conductivity", None, 1500.0, "µS/cm", "EPA Standards"),
                ("Surface Water", "tds", "Chemical", "Total Dissolved Solids (TDS)", None, 1000.0, "mg/L", "EPA Standards"),
                ("Surface Water", "dissolved_oxygen", "Chemical", "Dissolved Oxygen", 4.0, None, "mg/L", "EPA Standards"),
                ("Surface Water", "bod", "Chemical", "Biological Oxygen Demand (BOD)", None, 5.0, "mg/L", "EPA Standards"),
                ("Surface Water", "cod", "Chemical", "Chemical Oxygen Demand (COD)", None, 20.0, "mg/L", "EPA Standards"),
                ("Surface Water", "nitrate", "Chemical", "Nitrate", None, 10.0, "mg/L", "EPA Standards"),
                ("Surface Water", "phosphate", "Chemical", "Phosphate", None, 0.5, "mg/L", "EPA Standards"),
                ("Surface Water", "total_coliforms", "Microbiological", "Total Coliforms", None, 1000.0, "MPN/100mL", "EPA Standards"),
                ("Surface Water", "e_coli", "Microbiological", "E. coli", None, 100.0, "MPN/100mL", "EPA Standards"),
                
                # --- Waste Water ---
                ("Waste Water", "temperature", "Physical", "Temperature", None, 35.0, "°C", "Effluent Discharge Regs"),
                ("Waste Water", "color", "Physical", "Color", None, 150.0, "Pt-Co", "Effluent Discharge Regs"),
                ("Waste Water", "odor", "Physical", "Odor", None, 10.0, "TON", "Effluent Discharge Regs"),
                ("Waste Water", "ph", "Chemical", "pH Value", 5.5, 9.0, "pH Units", "Effluent Discharge Regs"),
                ("Waste Water", "tss", "Chemical", "Total Suspended Solids (TSS)", None, 100.0, "mg/L", "Effluent Discharge Regs"),
                ("Waste Water", "tds", "Chemical", "Total Dissolved Solids (TDS)", None, 2000.0, "mg/L", "Effluent Discharge Regs"),
                ("Waste Water", "bod", "Chemical", "Biological Oxygen Demand (BOD)", None, 30.0, "mg/L", "Effluent Discharge Regs"),
                ("Waste Water", "cod", "Chemical", "Chemical Oxygen Demand (COD)", None, 250.0, "mg/L", "Effluent Discharge Regs"),
                ("Waste Water", "ammonia", "Chemical", "Ammonia", None, 50.0, "mg/L", "Effluent Discharge Regs"),
                ("Waste Water", "nitrate", "Chemical", "Nitrate", None, 50.0, "mg/L", "Effluent Discharge Regs"),
                ("Waste Water", "phosphate", "Chemical", "Phosphate", None, 5.0, "mg/L", "Effluent Discharge Regs"),
                ("Waste Water", "oil_and_grease", "Chemical", "Oil and Grease", None, 10.0, "mg/L", "Effluent Discharge Regs"),
                ("Waste Water", "total_coliforms", "Microbiological", "Total Coliforms", None, 10000.0, "MPN/100mL", "Effluent Discharge Regs"),
                
                # --- Industrial Effluent ---
                ("Industrial Effluent", "temperature", "Physical", "Temperature", None, 40.0, "°C", "Industrial Discharge Limits"),
                ("Industrial Effluent", "color", "Physical", "Color", None, 250.0, "Pt-Co", "Industrial Discharge Limits"),
                ("Industrial Effluent", "odor", "Physical", "Odor", None, 15.0, "TON", "Industrial Discharge Limits"),
                ("Industrial Effluent", "ph", "Chemical", "pH Value", 5.5, 9.0, "pH Units", "Industrial Discharge Limits"),
                ("Industrial Effluent", "conductivity", "Chemical", "Conductivity", None, 2000.0, "µS/cm", "Industrial Discharge Limits"),
                ("Industrial Effluent", "tds", "Chemical", "Total Dissolved Solids (TDS)", None, 2100.0, "mg/L", "Industrial Discharge Limits"),
                ("Industrial Effluent", "tss", "Chemical", "Total Suspended Solids (TSS)", None, 100.0, "mg/L", "Industrial Discharge Limits"),
                ("Industrial Effluent", "bod", "Chemical", "Biological Oxygen Demand (BOD)", None, 30.0, "mg/L", "Industrial Discharge Limits"),
                ("Industrial Effluent", "cod", "Chemical", "Chemical Oxygen Demand (COD)", None, 250.0, "mg/L", "Industrial Discharge Limits"),
                ("Industrial Effluent", "oil_and_grease", "Chemical", "Oil and Grease", None, 10.0, "mg/L", "Industrial Discharge Limits"),
                ("Industrial Effluent", "sulphate", "Chemical", "Sulphate", None, 1000.0, "mg/L", "Industrial Discharge Limits"),
                ("Industrial Effluent", "chloride", "Chemical", "Chloride", None, 1000.0, "mg/L", "Industrial Discharge Limits"),
                ("Industrial Effluent", "lead", "Heavy Metals", "Lead", None, 0.1, "mg/L", "Industrial Discharge Limits"),
                ("Industrial Effluent", "cadmium", "Heavy Metals", "Cadmium", None, 0.05, "mg/L", "Industrial Discharge Limits"),
                ("Industrial Effluent", "chromium", "Heavy Metals", "Chromium", None, 1.0, "mg/L", "Industrial Discharge Limits"),
                ("Industrial Effluent", "mercury", "Heavy Metals", "Mercury", None, 0.01, "mg/L", "Industrial Discharge Limits"),
                
                # --- Irrigation Water ---
                ("Irrigation Water", "color", "Physical", "Color", None, 50.0, "Pt-Co", "FAO Agricultural Quality Guidelines"),
                ("Irrigation Water", "odor", "Physical", "Odor", None, 5.0, "TON", "FAO Agricultural Quality Guidelines"),
                ("Irrigation Water", "ph", "Chemical", "pH Value", 6.5, 8.5, "pH Units", "FAO Agricultural Quality Guidelines"),
                ("Irrigation Water", "electrical_conductivity", "Chemical", "Electrical Conductivity", None, 2000.0, "µS/cm", "FAO Agricultural Quality Guidelines"),
                ("Irrigation Water", "tds", "Chemical", "Total Dissolved Solids (TDS)", None, 2000.0, "mg/L", "FAO Agricultural Quality Guidelines"),
                ("Irrigation Water", "sodium", "Chemical", "Sodium", None, 200.0, "mg/L", "FAO Agricultural Quality Guidelines"),
                ("Irrigation Water", "calcium", "Chemical", "Calcium", None, 200.0, "mg/L", "FAO Agricultural Quality Guidelines"),
                ("Irrigation Water", "magnesium", "Chemical", "Magnesium", None, 150.0, "mg/L", "FAO Agricultural Quality Guidelines"),
                ("Irrigation Water", "chloride", "Chemical", "Chloride", None, 350.0, "mg/L", "FAO Agricultural Quality Guidelines"),
                ("Irrigation Water", "sulphate", "Chemical", "Sulphate", None, 500.0, "mg/L", "FAO Agricultural Quality Guidelines"),
                ("Irrigation Water", "sodium_adsorption_ratio_sar", "Chemical", "Sodium Adsorption Ratio (SAR)", None, 15.0, "ratio", "FAO Agricultural Quality Guidelines"),
                
                # --- Groundwater ---
                ("Groundwater", "color", "Physical", "Color", None, 15.0, "Pt-Co", "National Groundwater Standard"),
                ("Groundwater", "odor", "Physical", "Odor", None, 3.0, "TON", "National Groundwater Standard"),
                ("Groundwater", "ph", "Chemical", "pH Value", 6.5, 8.5, "pH Units", "National Groundwater Standard"),
                ("Groundwater", "conductivity", "Chemical", "Conductivity", None, 1500.0, "µS/cm", "National Groundwater Standard"),
                ("Groundwater", "tds", "Chemical", "Total Dissolved Solids (TDS)", None, 1000.0, "mg/L", "National Groundwater Standard"),
                ("Groundwater", "hardness", "Chemical", "Hardness", None, 500.0, "mg/L", "National Groundwater Standard"),
                ("Groundwater", "calcium", "Chemical", "Calcium", None, 200.0, "mg/L", "National Groundwater Standard"),
                ("Groundwater", "magnesium", "Chemical", "Magnesium", None, 150.0, "mg/L", "National Groundwater Standard"),
                ("Groundwater", "chloride", "Chemical", "Chloride", None, 250.0, "mg/L", "National Groundwater Standard"),
                ("Groundwater", "fluoride", "Chemical", "Fluoride", None, 1.5, "mg/L", "National Groundwater Standard"),
                ("Groundwater", "nitrate", "Chemical", "Nitrate", None, 45.0, "mg/L", "National Groundwater Standard"),
                ("Groundwater", "iron", "Chemical", "Iron", None, 0.3, "mg/L", "National Groundwater Standard")
            ]
            
            for s_type, p_name, p_cat, p_label, min_v, max_v, unit, source in standards:
                db.execute(text("""
                    INSERT INTO water_quality_standards (sample_type, parameter_name, parameter_category, parameter_label, min_value, max_value, unit, standard_source)
                    VALUES (:type, :name, :cat, :label, :min, :max, :unit, :source)
                """), {
                    "type": s_type, "name": p_name, "cat": p_cat, "label": p_label, 
                    "min": min_v, "max": max_v, "unit": unit, "source": source
                })
            db.commit()
            logger.info("Water Quality Standards seeded successfully.")

        # 2. Check lab profile
        profile_count = db.execute(text("SELECT COUNT(*) FROM laboratory_profiles")).scalar()
        if profile_count == 0:
            logger.info("Seeding default Laboratory Profile...")
            db.execute(text("""
                INSERT INTO laboratory_profiles (laboratory_name, laboratory_logo, laboratory_address, laboratory_email, laboratory_phone, accreditation_number)
                VALUES (:name, :logo, :address, :email, :phone, :accreditation)
            """), {
                "name": "Astrext National Environmental Testing Laboratories",
                "logo": "",
                "address": "404 Science & Research Boulevard, Sector 7, Tech City",
                "email": "accreditations@astrext-labs.org",
                "phone": "+1 (555) 420-9900",
                "accreditation": "ISO/IEC 17025 ACCREDITED - NO. ACCR-2026-8899"
            })
            db.commit()
            logger.info("Default Laboratory Profile seeded.")
    except Exception as e:
        logger.error(f"Seeding error: {e}")
        db.rollback()
