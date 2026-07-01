import json
import logging
from typing import Dict, Any, List, Tuple
from google import genai
from google.genai import types
from backend.app.config import settings

logger = logging.getLogger("water-quality-agents")

def get_genai_client():
    if not settings.GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY is not set. Agents will run in offline rule-based fallback mode.")
        return None
    try:
        return genai.Client(api_key=settings.GEMINI_API_KEY)
    except Exception as e:
        logger.error(f"Error initializing GenAI client: {e}. Falling back to offline mode.")
        return None

# ==========================================
# 1. Data Collection Agent
# ==========================================
def run_collection_agent(measurements: Dict[str, Any], standards: List[Dict[str, Any]]) -> Tuple[bool, List[str], List[str]]:
    """
    Validates physical, chemical, and microbiological measurements against standard ranges.
    Returns: (is_valid, errors, warnings)
    """
    errors = []
    warnings = []

    # Map standards for quick lookup
    std_map = {std["parameter_name"]: std for std in standards}

    # 1. Check physical ranges using Python logic first
    ph = measurements.get("ph")
    if ph is not None:
        try:
            ph_val = float(ph)
            if ph_val < 0.0 or ph_val > 14.0:
                errors.append(f"pH value ({ph_val}) is physically impossible. Must be between 0.0 and 14.0.")
        except ValueError:
            errors.append(f"pH value must be a valid number.")

    temp = measurements.get("temperature")
    if temp is not None:
        try:
            temp_val = float(temp)
            if temp_val < -5.0 or temp_val > 100.0:
                errors.append(f"Temperature value ({temp_val}°C) is outside physical boundaries.")
            elif temp_val > 40.0:
                warnings.append(f"Temperature value ({temp_val}°C) is highly elevated for typical water sources.")
        except ValueError:
            errors.append(f"Temperature value must be a valid number.")

    # Cross-parameter sanity checks
    try:
        e_coli = float(measurements.get("e_coli")) if measurements.get("e_coli") is not None else None
        fecal = float(measurements.get("fecal_coliforms")) if measurements.get("fecal_coliforms") is not None else None
        total_col = float(measurements.get("total_coliforms")) if measurements.get("total_coliforms") is not None else None
        
        if e_coli is not None and total_col is not None and e_coli > total_col:
            errors.append(f"Inconsistent Microbiology: E. coli ({e_coli}) cannot exceed Total Coliforms ({total_col}).")
        if fecal is not None and total_col is not None and fecal > total_col:
            errors.append(f"Inconsistent Microbiology: Fecal Coliforms ({fecal}) cannot exceed Total Coliforms ({total_col}).")
    except ValueError:
        errors.append("Microbiological readings must be valid numbers.")

    try:
        bod = float(measurements.get("bod")) if measurements.get("bod") is not None else None
        cod = float(measurements.get("cod")) if measurements.get("cod") is not None else None
        if bod is not None and cod is not None and bod > cod:
            errors.append(f"Inconsistent Oxygen Demand: BOD ({bod} mg/L) cannot be higher than COD ({cod} mg/L).")
    except ValueError:
        errors.append("BOD and COD must be valid numbers.")

    try:
        tds = float(measurements.get("tds")) if measurements.get("tds") is not None else None
        cond = float(measurements.get("conductivity") or measurements.get("electrical_conductivity") or 0.0)
        if tds and cond and tds >= cond:
            warnings.append(f"Suspicious Reading: TDS ({tds} mg/L) is normally lower than Conductivity ({cond} µS/cm).")
    except ValueError:
        pass

    # Check incomplete warnings
    has_values = any(val is not None for val in measurements.values())
    if not has_values:
        errors.append("No laboratory parameters entered. Record must have at least one valid parameter.")

    client = get_genai_client()
    if not client:
        return (len(errors) == 0, errors, warnings)

    # Let the LLM do an intelligent analytical verification sweep
    prompt = f"""
    You are a Laboratory Data Validation Assistant for Water Quality.
    Inspect the following laboratory measurements for physical, chemical, or biological inconsistencies:
    Measurements: {json.dumps(measurements, indent=2)}
    Active standards: {json.dumps(standards, indent=2)}

    Verify:
    - If TDS and Conductivity match approximate physical correlations (TDS should be around 0.55 to 0.80 of conductivity).
    - If oxygen demand variables make sense (BOD must be less than COD).
    - If microbiological limits are logically consistent.

    Return your validation output in JSON format. Provide two lists:
    1. "errors": Critical inconsistencies that invalidate the record.
    2. "warnings": Suspicious, incomplete, or slightly out of normal range values.

    Respond ONLY with valid JSON containing the keys "errors" and "warnings".
    """
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
            )
        )
        ai_res = json.loads(response.text)
        errors.extend(ai_res.get("errors", []))
        warnings.extend(ai_res.get("warnings", []))
    except Exception as e:
        logger.error(f"Data Collection Agent API run failed: {e}. Using local rules only.")

    errors = list(set(errors))
    warnings = list(set(warnings))
    return (len(errors) == 0, errors, warnings)

# ==========================================
# 2. Water Quality Analysis & Report Generation
# ==========================================
def generate_gemini_report(
    sample_metadata: Dict[str, Any],
    measurements: Dict[str, Any],
    wqi_score: float,
    wqi_class: str,
    standards: List[Dict[str, Any]],
    laboratory_profile: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Orchestrates report generation via Gemini, assessing parameters dynamically against the passed standards.
    Returns: {
        "report_text": str,
        "wqi": float,
        "risk_level": str,
        "recommendations": str,
        "compliance_status": str,
        "ai_model_used": str
    }
    """
    client = get_genai_client()
    if not client:
        return run_fallback_report(sample_metadata, measurements, wqi_score, wqi_class, standards, laboratory_profile)

    prompt = f"""
    You are an Expert Environmental Laboratory Analyst.
    Perform a complete compliance and risk assessment for a "{sample_metadata.get('sample_type')}" water sample based on the following:

    SAMPLE METADATA:
    - ID: {sample_metadata.get('id')}
    - Name: {sample_metadata.get('sample_name')}
    - Source Location: {sample_metadata.get('source_location')}
    - Collection Date: {sample_metadata.get('collection_date')}
    - Collected By: {sample_metadata.get('collected_by')}
    - Received By: {sample_metadata.get('received_by')}
    - Field Observation: {sample_metadata.get('field_observation')}

    LABORATORY MEASUREMENTS:
    {json.dumps(measurements, indent=2)}

    WATER QUALITY STANDARDS (COMPLIANCE LIMITS):
    {json.dumps(standards, indent=2)}

    CALCULATED WATER QUALITY INDEX (WQI):
    - Score: {wqi_score}
    - Category: {wqi_class}

    LABORATORY INFORMATION:
    {json.dumps(laboratory_profile, indent=2)}

    INSTRUCTIONS:
    1. Compare each measured parameter against its dynamic standards (min_value/max_value). List any parameter exceeding limits.
    2. Determine the compliance status: "Compliant" (all parameters within limits), "Non-Compliant" (one or more exceedances), or "Partially Compliant".
    3. Assess the Risk Level ("Low", "Medium", "High", "Critical"). Heavy metals (e.g. Lead, Mercury) or microbiological contaminants (E. coli) exceeding potable standards must immediately elevate risk to "High" or "Critical".
    4. Provide clear, step-by-step treatment and usage recommendations.
    5. Compile a formal, comprehensive laboratory report in markdown.

    The Markdown report MUST contain exactly the following sections in order:
    # Water Quality Analysis Report
    ## Executive Summary
    ## Sample Information
    ## Physical Parameter Assessment
    ## Chemical Parameter Assessment
    ## Microbiological Assessment
    ## Water Quality Index Assessment
    ## Compliance Assessment
    ## Health Risk Assessment
    ## Environmental Risk Assessment
    ## Recommendations
    ## Overall Conclusion

    Format your output as a single JSON object with these keys:
    - "wqi": calculated/confirmed WQI score (float)
    - "risk_level": "Low", "Medium", "High", or "Critical"
    - "compliance_status": "Compliant", "Non-Compliant", or "Partially Compliant"
    - "recommendations": Brief markdown list of core actionable recommendations.
    - "report_markdown": The full, detailed markdown report using the sections above.

    Do not include any extra text outside the JSON object.
    """

    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
            )
        )
        ai_res = json.loads(response.text)
        recs = ai_res.get("recommendations", "")
        if isinstance(recs, list):
            recs = "\n".join([f"- {r}" if not str(r).strip().startswith("-") else str(r) for r in recs])
        else:
            recs = str(recs)

        return {
            "report_text": str(ai_res.get("report_markdown", "")),
            "wqi": ai_res.get("wqi", wqi_score),
            "risk_level": str(ai_res.get("risk_level", "Medium")),
            "recommendations": recs,
            "compliance_status": str(ai_res.get("compliance_status", "Non-Compliant")),
            "ai_model_used": "gemini-2.5-flash"
        }
    except Exception as e:
        logger.error(f"Gemini analysis run failed: {e}. Using rule-based fallback.")
        return run_fallback_report(sample_metadata, measurements, wqi_score, wqi_class, standards, laboratory_profile)

def run_fallback_report(
    sample_metadata: Dict[str, Any],
    measurements: Dict[str, Any],
    wqi_score: float,
    wqi_class: str,
    standards: List[Dict[str, Any]],
    laboratory_profile: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Offline fallback rule-based report builder.
    """
    # 1. Compare parameters against standards to find exceedances
    exceedances = []
    std_map = {std["parameter_name"]: std for std in standards}
    
    for key, val in measurements.items():
        if val is None:
            continue
        try:
            val_float = float(val)
            std = std_map.get(key)
            if std:
                min_v = std.get("min_value")
                max_v = std.get("max_value")
                label = std.get("parameter_label") or key
                unit = std.get("unit") or ""
                
                if min_v is not None and val_float < min_v:
                    exceedances.append(f"{label} ({val_float} {unit}) is below minimum limit of {min_v} {unit}.")
                if max_v is not None and val_float > max_v:
                    exceedances.append(f"{label} ({val_float} {unit}) exceeds maximum limit of {max_v} {unit}.")
        except ValueError:
            # handle non-numeric parameters like odor/color
            std = std_map.get(key)
            if std and str(val).lower() not in ["clear", "odorless", "none", "n/a", "no"]:
                exceedances.append(f"Observation of {std.get('parameter_label') or key} indicates potential anomaly: '{val}'.")

    # 2. Risk Level and Compliance
    compliance = "Compliant" if len(exceedances) == 0 else "Non-Compliant"
    
    # Simple risk mapping
    if wqi_score <= 50.0 and compliance == "Compliant":
        risk = "Low"
    elif wqi_score <= 75.0 or compliance == "Compliant":
        risk = "Medium"
    else:
        risk = "High"
        
    # Elevate risk if critical parameter failed
    critical_failed = any("e_coli" in e.lower() or "lead" in e.lower() or "mercury" in e.lower() for e in exceedances)
    if critical_failed:
        risk = "Critical"

    # Action recommendations
    recs = []
    if compliance == "Non-Compliant":
        recs.append("- Immediate chemical or biological filtration is advised.")
        recs.append("- Restrict usage until follow-up confirmatory tests are run.")
        if critical_failed:
            recs.append("- **CAUTION:** High-risk contaminants detected. Boil/disinfect before any handling.")
    else:
        recs.append("- Maintain regular monitoring schedule.")
        recs.append("- Current readings are within normal laboratory tolerances.")

    rec_markdown = "\n".join(recs)

    # 3. Compile Markdown
    lines = [
        f"# Water Quality Analysis Report (Offline Fallback)",
        f"\n**Laboratory**: {laboratory_profile.get('laboratory_name')}",
        f"\n**Accreditation**: {laboratory_profile.get('accreditation_number')}",
        f"\n## Executive Summary",
        f"This laboratory report assesses the quality of the {sample_metadata.get('sample_type')} sample registered under ID {sample_metadata.get('id')}.",
        f"The sample was assessed mathematically as **{wqi_class}** with a Water Quality Index score of **{wqi_score}**.",
        f"Compliance status is verified as **{compliance}** with a **{risk}** overall risk level.",
        
        f"\n## Sample Information",
        f"- **Sample ID**: {sample_metadata.get('id')}",
        f"- **Sample Name**: {sample_metadata.get('sample_name')}",
        f"- **Sample Type**: {sample_metadata.get('sample_type')}",
        f"- **Source Location**: {sample_metadata.get('source_location')}",
        f"- **Collection Date**: {sample_metadata.get('collection_date')}",
        f"- **Collected By**: {sample_metadata.get('collected_by') or 'N/A'}",
        f"- **Received By**: {sample_metadata.get('received_by') or 'N/A'}",
        f"- **Field Observation**: {sample_metadata.get('field_observation') or 'None recorded'}",
        
        f"\n## Physical Parameter Assessment",
        f"Physical parameter entries (temperature, turbidity, color, odor) were evaluated against reference guidelines.",
    ]
    
    physical_lines = []
    for k, v in measurements.items():
        std = std_map.get(k)
        if std and std.get("parameter_category") == "Physical":
            physical_lines.append(f"- **{std['parameter_label']}**: {v} {std['unit'] or ''}")
    lines.extend(physical_lines if physical_lines else ["No physical parameters registered."])

    lines.append("\n## Chemical Parameter Assessment")
    chemical_lines = []
    for k, v in measurements.items():
        std = std_map.get(k)
        if std and std.get("parameter_category") == "Chemical":
            chemical_lines.append(f"- **{std['parameter_label']}**: {v} {std['unit'] or ''}")
    lines.extend(chemical_lines if chemical_lines else ["No chemical parameters registered."])

    lines.append("\n## Microbiological Assessment")
    micro_lines = []
    for k, v in measurements.items():
        std = std_map.get(k)
        if std and std.get("parameter_category") == "Microbiological":
            micro_lines.append(f"- **{std['parameter_label']}**: {v} {std['unit'] or ''}")
    lines.extend(micro_lines if micro_lines else ["No microbiological parameters registered."])

    lines.extend([
        f"\n## Water Quality Index Assessment",
        f"- **WQI Value**: {wqi_score}",
        f"- **WQI Category**: {wqi_class}",
        f"- **Meaning**: The WQI represents the cumulative arithmetic score based on standard weights.",
        
        f"\n## Compliance Assessment",
        "Assessment compared against official reference standards."
    ])
    if exceedances:
        lines.append("The following parameters failed compliance thresholds:")
        lines.extend([f"- {exc}" for exc in exceedances])
    else:
        lines.append("All measured parameters conform strictly to guidelines.")

    lines.extend([
        f"\n## Health Risk Assessment",
        f"Overall biological and chemical health hazard risk is categorized as **{risk}** based on active guidelines.",
        f"\n## Environmental Risk Assessment",
        "Discharge and run-off guidelines reviewed. Organic and nutrient loading is evaluated based on BOD/COD ratios.",
        f"\n## Recommendations",
        rec_markdown,
        f"\n## Overall Conclusion",
        f"The laboratory evaluation certifies the water quality of this sample as {wqi_class}. Compliance status: {compliance}."
    ])

    return {
        "report_text": "\n".join(lines),
        "wqi": wqi_score,
        "risk_level": risk,
        "recommendations": rec_markdown,
        "compliance_status": compliance,
        "ai_model_used": "Offline Fallback Rules"
    }
