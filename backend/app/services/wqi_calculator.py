from typing import Dict, Any, Tuple, Optional
from sqlalchemy import text
from sqlalchemy.orm import Session

# Configuration of mathematical weights and ideal values for WQI parameters
# Formula: WQI = sum(q_i * w_i) / sum(w_i)
# Weights and ideals represent biological/chemical significance and do not vary by type.
WQI_CONFIG = {
    "ph": {"weight": 0.219, "ideal": 7.0, "default_limit": 8.5},
    "dissolved_oxygen": {"weight": 0.370, "ideal": 14.6, "default_limit": 5.0},
    "turbidity": {"weight": 0.097, "ideal": 0.0, "default_limit": 5.0},
    "tds": {"weight": 0.097, "ideal": 0.0, "default_limit": 500.0},
    "conductivity": {"weight": 0.097, "ideal": 0.0, "default_limit": 300.0},
    "electrical_conductivity": {"weight": 0.097, "ideal": 0.0, "default_limit": 300.0},
    "bod": {"weight": 0.370, "ideal": 0.0, "default_limit": 5.0},
    "cod": {"weight": 0.097, "ideal": 0.0, "default_limit": 10.0},
    "nitrate": {"weight": 0.049, "ideal": 0.0, "default_limit": 45.0},
    "chloride": {"weight": 0.009, "ideal": 0.0, "default_limit": 250.0},
    "total_coliforms": {"weight": 0.370, "ideal": 0.0, "default_limit": 50.0},
    "e_coli": {"weight": 0.370, "ideal": 0.0, "default_limit": 1.0}
}

def calculate_wqi(measurements: Dict[str, Any], sample_type: str = "Drinking Water", db: Optional[Session] = None) -> Tuple[float, str]:
    """
    Calculates the Water Quality Index (WQI) using the Weighted Arithmetic Index method.
    Dynamic standard thresholds are fetched from the database for the given sample_type.
    Falls back to hardcoded default limits if db is not provided.
    """
    sum_q_w = 0.0
    sum_w = 0.0

    # Fetch standards from DB if session is available
    standards_dict = {}
    if db is not None:
        try:
            standards_rows = db.execute(
                text("SELECT parameter_name, min_value, max_value FROM water_quality_standards WHERE sample_type = :type"),
                {"type": sample_type}
            ).all()
            standards_dict = {row.parameter_name: row for row in standards_rows}
        except Exception:
            pass

    for param, config in WQI_CONFIG.items():
        val = measurements.get(param)
        if val is None:
            continue
        
        try:
            float_val = float(val)
        except ValueError:
            continue

        weight = config["weight"]
        ideal = config["ideal"]
        
        std_row = standards_dict.get(param) if standards_dict else None
        
        if param == "ph":
            limit = std_row.max_value if std_row else config["default_limit"]
            if limit is None:
                limit = 8.5
            q_i = 100 * (abs(float_val - 7.0) / (limit - 7.0)) if limit > 7.0 else 100.0
        elif param == "dissolved_oxygen":
            limit = std_row.min_value if std_row else config["default_limit"]
            if limit is None:
                limit = 5.0
            if float_val >= 14.6:
                q_i = 0.0
            else:
                q_i = 100 * ((14.6 - float_val) / (14.6 - limit)) if 14.6 > limit else 100.0
        else:
            limit = std_row.max_value if std_row else config["default_limit"]
            if limit is None:
                limit = config["default_limit"]
            q_i = 100 * (float_val / limit) if limit > 0.0 else 100.0

        sum_q_w += q_i * weight
        sum_w += weight

    if sum_w == 0.0:
        return 50.0, "Poor"

    wqi_score = sum_q_w / sum_w

    if wqi_score <= 25.0:
        classification = "Excellent"
    elif wqi_score <= 50.0:
        classification = "Good"
    elif wqi_score <= 75.0:
        classification = "Poor"
    elif wqi_score <= 100.0:
        classification = "Very Poor"
    else:
        classification = "Unsuitable"

    return round(wqi_score, 2), classification
