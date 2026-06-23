import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.main import app
from backend.app.database import Base, get_db
from backend.app import models
from backend.app.services.wqi_calculator import calculate_wqi

# Use a local file-based database for testing to ensure connection stability across threads
TEST_DB_FILE = "./test_temp.db"
SQLALCHEMY_DATABASE_URL = f"sqlite:///{TEST_DB_FILE}"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Override the database dependency in FastAPI
def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    # Remove database file if it was left over from a previous crashed run
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except Exception:
            pass

    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    
    # Close any open connections in the engine connection pool
    engine.dispose()
    
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except Exception:
            pass

def test_wqi_math_calculator():
    # Test perfect measurements (zero contaminants, neutral pH, saturated oxygen)
    clean_water = {
        "ph": 7.0,
        "dissolved_oxygen": 14.6,
        "turbidity": 0.0,
        "tds": 0.0,
        "total_coliforms": 0.0
    }
    wqi_score, wqi_class = calculate_wqi(clean_water)
    assert wqi_score == 0.0
    assert wqi_class == "Excellent"

    # Test contaminated water values
    dirty_water = {
        "ph": 5.0, # Acidic
        "dissolved_oxygen": 3.0, # Low DO
        "turbidity": 40.0, # High turbidity
        "tds": 600.0, # High TDS
        "total_coliforms": 500.0 # High bacteria
    }
    wqi_score_dirty, wqi_class_dirty = calculate_wqi(dirty_water)
    assert wqi_score_dirty > 100.0
    assert wqi_class_dirty == "Unsuitable"

def test_sample_registration_and_ingress_flow():
    # 1. Register a sample
    sample_data = {
        "collection_date": "2026-06-22T10:00:00",
        "location": "Test Reservoir Alpha",
        "source_type": "Lake",
        "notes": "Testing automated API flow"
    }
    response = client.post("/api/v1/samples", json=sample_data)
    assert response.status_code == 201
    sample = response.json()
    assert sample["id"] is not None
    assert sample["status"] == "Registered"

    sample_id = sample["id"]

    # 2. Ingest invalid measurements (trigger data validation agent error)
    bad_measurements = {
        "ph": 16.5, # Physically impossible
        "temperature": 25.0
    }
    response_bad = client.post(f"/api/v1/samples/{sample_id}/measurements", json=bad_measurements)
    assert response_bad.status_code == 422
    assert "errors" in response_bad.json()["detail"]

    # 3. Ingest valid measurements (passes validation)
    good_measurements = {
        "ph": 7.2,
        "temperature": 24.0,
        "turbidity": 3.5,
        "dissolved_oxygen": 7.5,
        "e_coli": 0
    }
    response_good = client.post(f"/api/v1/samples/{sample_id}/measurements", json=good_measurements)
    assert response_good.status_code == 200
    res_data = response_good.json()
    assert res_data["status"] == "success"
    assert res_data["measurements"]["ph"] == 7.2

    # Check status updated
    response_sample = client.get(f"/api/v1/samples/{sample_id}")
    assert response_sample.json()["status"] == "Measured"

    # 4. Trigger Analysis
    response_analysis = client.post(f"/api/v1/analysis/{sample_id}")
    assert response_analysis.status_code == 200
    report = response_analysis.json()
    assert report["wqi_score"] is not None
    assert report["wqi_classification"] in ["Excellent", "Good", "Poor", "Very Poor", "Unsuitable"]
    assert len(report["full_report_markdown"]) > 0

    # Check status updated to Analyzed
    response_sample_final = client.get(f"/api/v1/samples/{sample_id}")
    assert response_sample_final.json()["status"] == "Analyzed"
