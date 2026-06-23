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
def run_collection_agent(measurements: Dict[str, Any]) -> Tuple[bool, List[str], List[str]]:
    """
    Validates physical, chemical, and microbiological measurements.
    Returns: (is_valid, errors, warnings)
    """
    # 1. Python baseline validation checks (Always run as base checks)
    errors = []
    warnings = []

    # Value ranges
    ph = measurements.get("ph")
    if ph is not None and (ph < 0.0 or ph > 14.0):
        errors.append(f"pH value ({ph}) is physically impossible. Must be between 0.0 and 14.0.")
    
    temp = measurements.get("temperature")
    if temp is not None:
        if temp < -5.0 or temp > 100.0:
            errors.append(f"Temperature value ({temp}°C) is outside physical boundaries.")
        elif temp > 40.0:
            warnings.append(f"Temperature value ({temp}°C) is highly elevated for typical natural water sources.")

    # Cross-parameter logic
    e_coli = measurements.get("e_coli")
    fecal = measurements.get("fecal_coliforms")
    total_col = measurements.get("total_coliforms")

    if e_coli is not None and fecal is not None and e_coli > fecal:
        errors.append(f"Inconsistent Microbiology: E. coli count ({e_coli} CFU) cannot exceed Fecal Coliforms ({fecal} CFU).")
    
    if fecal is not None and total_col is not None and fecal > total_col:
        errors.append(f"Inconsistent Microbiology: Fecal Coliforms ({fecal} CFU) cannot exceed Total Coliforms ({total_col} CFU).")

    bod = measurements.get("bod")
    cod = measurements.get("cod")
    if bod is not None and cod is not None and bod > cod:
        errors.append(f"Inconsistent Oxygen Demand: BOD ({bod} mg/L) cannot be higher than COD ({cod} mg/L).")

    tds = measurements.get("tds")
    cond = measurements.get("conductivity")
    if tds is not None and cond is not None and tds >= cond:
        warnings.append(f"Suspicious Reading: TDS ({tds} mg/L) is normally lower than Conductivity ({cond} µS/cm) (TDS ~ 0.67 * Conductivity).")

    # Incompleteness checks
    micro_fields = [e_coli, fecal, total_col, measurements.get("total_plate_count")]
    if all(v is None for v in micro_fields):
        warnings.append("No microbiological parameters entered. Report cannot certify biological potability.")

    client = get_genai_client()
    if not client:
        # Offline validation return
        return (len(errors) == 0, errors, warnings)

    # Let the LLM do an intelligent analytical verification sweep
    prompt = f"""
    You are a Laboratory Data Validation Assistant for Water Quality.
    Inspect the following laboratory measurements for physical, chemical, or biological inconsistencies:
    {json.dumps(measurements, indent=2)}

    Verify:
    - If TDS and Conductivity match approximate physical correlations (TDS should be around 0.55 to 0.80 of conductivity).
    - If oxygen demand variables make sense (BOD must be less than COD, dissolved oxygen shouldn't be high if temperature is near boiling).
    - If microbiological limits are logically consistent.

    Return your validation output in JSON format. Provide two lists:
    1. "errors": Critical inconsistencies that invalidate the record.
    2. "warnings": Suspicious, incomplete, or slightly out of normal environmental range values.

    Respond ONLY with valid JSON containing the keys "errors" and "warnings".
    """
    try:
        response = client.models.generate_content(
            model='gemini-1.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
            )
        )
        ai_res = json.loads(response.text)
        # Append AI issues to our base list
        errors.extend(ai_res.get("errors", []))
        warnings.extend(ai_res.get("warnings", []))
    except Exception as e:
        logger.error(f"Data Collection Agent API run failed: {e}. Using local rules only.")

    # Remove duplicates
    errors = list(set(errors))
    warnings = list(set(warnings))
    return (len(errors) == 0, errors, warnings)

# ==========================================
# 2. Water Quality Analysis Agent
# ==========================================
def run_analysis_agent(measurements: Dict[str, Any], wqi_score: float, wqi_class: str, source_type: str) -> Dict[str, Any]:
    """
    Performs standard compliance comparisons and diagnoses potential pollution signatures.
    """
    client = get_genai_client()
    if not client:
        # Offline rule-based fallback
        diagnostic = f"Mathematical Water Quality Index (WQI) calculation results in a score of {wqi_score} ({wqi_class})."
        recs = "Maintain regular testing intervals. "
        
        ph = measurements.get("ph")
        do = measurements.get("dissolved_oxygen")
        e_coli = measurements.get("e_coli")

        exceeded = []
        if ph is not None and (ph < 6.5 or ph > 8.5):
            exceeded.append("pH outside potability range (6.5 - 8.5)")
        if do is not None and do < 5.0:
            exceeded.append("Dissolved Oxygen low (< 5.0 mg/L)")
        if e_coli is not None and e_coli > 0:
            exceeded.append("Escherichia coli detected (> 0 CFU/100mL)")

        if exceeded:
            diagnostic += f" Exceeded guidelines detected: {', '.join(exceeded)}."
            recs += "Apply appropriate filtration, disinfection, or chemical adjustment."
        else:
            diagnostic += " Measured parameters are within typical guidelines."
            recs += "Water is suitable for general local use."

        return {
            "wqi_score": wqi_score,
            "wqi_classification": wqi_class,
            "diagnostic_summary": diagnostic,
            "recommendations": recs
        }

    prompt = f"""
    You are an Environmental Water Quality Expert.
    Analyze these water measurements for a sample collected from a "{source_type}" source:
    Measurements: {json.dumps(measurements, indent=2)}
    WQI Score: {wqi_score}
    WQI Classification: {wqi_class}

    Guidelines reference:
    - Potable limits: pH (6.5 - 8.5), Turbidity (< 5 NTU), TDS (< 500 mg/L), E. coli (0 CFU/100mL), Nitrate (< 10 mg/L).
    - Agricultural limits: E. coli (< 100 CFU/100mL), TDS (< 2000 mg/L).

    Perform these tasks:
    1. Compare parameters against these standard guidelines. Highlight any exceedances.
    2. Analyze relationships to pinpoint pollution sources:
       - Low DO + high BOD/COD indicates organic waste loading.
       - High Nitrate + Phosphate + Coliforms indicates agricultural runoff or sewage.
       - High TDS + Conductivity indicates saline intrusion or industrial runoffs.
    3. Draft:
       - A structured diagnostic summary (Markdown formatting).
       - Actionable mitigation recommendations.

    Return your output in JSON format with the keys:
    - "diagnostic_summary": String (Markdown format) summarizing parameter comparisons and pollution diagnoses.
    - "recommendations": String (Markdown format) outlining clear treatment and usage constraints.

    Respond ONLY with valid JSON.
    """
    try:
        response = client.models.generate_content(
            model='gemini-1.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
            )
        )
        ai_res = json.loads(response.text)
        return {
            "wqi_score": wqi_score,
            "wqi_classification": wqi_class,
            "diagnostic_summary": ai_res.get("diagnostic_summary", "WQI Index calculated successfully."),
            "recommendations": ai_res.get("recommendations", "Treatment advised based on classification.")
        }
    except Exception as e:
        logger.error(f"Analysis Agent API run failed: {e}. Falling back.")
        # Fallback to local parsing
        return run_analysis_agent.__wrapped__(measurements, wqi_score, wqi_class, source_type)

# ==========================================
# 3. Report Generation Agent
# ==========================================
def run_report_agent(sample_metadata: Dict[str, Any], measurements: Dict[str, Any], analysis: Dict[str, Any]) -> str:
    """
    Synthesizes metadata, measurements, and diagnosis into a final markdown document.
    """
    client = get_genai_client()
    if not client:
        # Offline markdown fallback generator
        lines = [
            f"# Water Quality Assessment Report",
            f"**Sample ID**: {sample_metadata.get('id')}",
            f"**Location**: {sample_metadata.get('location')}",
            f"**Date**: {sample_metadata.get('collection_date')}",
            f"**Source**: {sample_metadata.get('source_type')}",
            f"**Status**: {sample_metadata.get('status')}",
            f"\n## Index Evaluation Scorecard",
            f"- **Water Quality Index (WQI) Score**: {analysis.get('wqi_score')}",
            f"- **Classification Grade**: {analysis.get('wqi_classification')}",
            f"\n## Measured Laboratory Parameters",
            "| Parameter | Measured Value | Standard Limit (WHO/EPA) |",
            "| :--- | :---: | :---: |"
        ]
        for key, val in measurements.items():
            if val is not None and key not in ["id", "sample_id", "recorded_at"]:
                lines.append(f"| {key.replace('_', ' ').title()} | {val} | Referenced in guidelines |")
        
        lines.append(f"\n## AI Diagnostic Summary\n{analysis.get('diagnostic_summary')}")
        lines.append(f"\n## Mitigation & Recommendations\n{analysis.get('recommendations')}")
        return "\n".join(lines)

    prompt = f"""
    You are a Scientific Report Compiler. Create a comprehensive, publication-quality Water Quality Assessment Report in Markdown.
    
    Inputs:
    - Metadata: {json.dumps(sample_metadata, default=str)}
    - Measurements: {json.dumps(measurements, default=str)}
    - Analysis and Recommendations: {json.dumps(analysis, default=str)}

    Structure the Markdown Report cleanly using these sections:
    1. Report Header & Metadata Block
    2. Executive Summary (Overview of status, index scores, and key highlights)
    3. Laboratory Parameters Table (Contrast measured values side-by-side with referenced standards, colorizing or adding caution symbols to exceedances)
    4. Diagnostic Interpretation (Detailed description of parameters, biological oxygen load, coliform hazards, chemical balance)
    5. Action Plan & Recommendations (Step-by-step filtration, treatment, and usage restrictions)

    Ensure high-grade terminology suitable for laboratory technicians, students, and academic researchers.
    """
    try:
        response = client.models.generate_content(
            model='gemini-1.5-flash',
            contents=prompt
        )
        return response.text
    except Exception as e:
        logger.error(f"Report Agent API run failed: {e}. Generating baseline markdown.")
        # Trigger offline compile
        return run_report_agent.__wrapped__(sample_metadata, measurements, analysis)
