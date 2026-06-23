from typing import Dict, Any, Tuple

# Standard parameters configuration: (Standard Limit S_i, Unit Weight w_i, Ideal Value V_ideal)
# Note: Unit weights reflect relative importance of parameters.
WQI_PARAMETERS = {
    "ph": {"limit": 8.5, "weight": 0.219, "ideal": 7.0},
    "dissolved_oxygen": {"limit": 5.0, "weight": 0.370, "ideal": 14.6},
    "turbidity": {"limit": 5.0, "weight": 0.097, "ideal": 0.0},
    "tds": {"limit": 500.0, "weight": 0.097, "ideal": 0.0},
    "conductivity": {"limit": 300.0, "weight": 0.097, "ideal": 0.0},
    "bod": {"limit": 5.0, "weight": 0.370, "ideal": 0.0},
    "cod": {"limit": 10.0, "weight": 0.097, "ideal": 0.0},
    "nitrate": {"limit": 45.0, "weight": 0.049, "ideal": 0.0},
    "chloride": {"limit": 250.0, "weight": 0.009, "ideal": 0.0},
    "total_coliforms": {"limit": 50.0, "weight": 0.370, "ideal": 0.0},
    "e_coli": {"limit": 1.0, "weight": 0.370, "ideal": 0.0}
}

def calculate_wqi(measurements: Dict[str, Any]) -> Tuple[float, str]:
    """
    Calculates the Water Quality Index (WQI) using the Weighted Arithmetic Index method.
    Formula: WQI = sum(q_i * w_i) / sum(w_i)
    Where:
        q_i = 100 * (V_i - V_ideal) / (S_i - V_ideal)
        w_i = unit weight of parameter i
    """
    sum_q_w = 0.0
    sum_w = 0.0

    for param, config in WQI_PARAMETERS.items():
        val = measurements.get(param)
        if val is None:
            continue

        limit = config["limit"]
        weight = config["weight"]
        ideal = config["ideal"]

        # Calculate Quality Rating (q_i)
        if param == "ph":
            # pH has a specific formula where it can deviate above or below 7
            q_i = 100 * (abs(val - 7.0) / (8.5 - 7.0))
        elif param == "dissolved_oxygen":
            # For Dissolved Oxygen, higher is better. Ideal is 14.6, standard minimum limit is 5.0
            if val >= 14.6:
                q_i = 0.0
            else:
                q_i = 100 * ((14.6 - val) / (14.6 - 5.0))
        else:
            # Standard contaminants (ideal is 0)
            q_i = 100 * (val / limit)

        sum_q_w += q_i * weight
        sum_w += weight

    # If no valid parameters for calculation, return default poor/neutral values
    if sum_w == 0.0:
        return 50.0, "Poor"

    wqi_score = sum_q_w / sum_w

    # Classifications based on Weighted Arithmetic WQI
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
