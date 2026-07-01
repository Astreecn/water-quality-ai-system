import re
from io import BytesIO
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from backend.app import models

def clean_xml(text_str: str) -> str:
    """Escapes XML special characters for ReportLab compatibility."""
    if not text_str:
        return ""
    text_str = str(text_str)
    # Escape & first, then others to prevent double escaping
    text_str = text_str.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return text_str

def parse_markdown_to_story(md_text: str, styles, story: list):
    """
    Parses a simple markdown string and appends styled paragraphs
    to the ReportLab story list. Handles headers, bullet items, and inline bold.
    """
    lines = md_text.split("\n")
    in_list = False
    
    for line in lines:
        line = line.strip()
        if not line:
            if in_list:
                story.append(Spacer(1, 6))
                in_list = False
            continue
            
        # Strip code blocks indicators if any
        if line.startswith("```"):
            continue

        # Match headers
        if line.startswith("# "):
            h_text = line[2:]
            cleaned = clean_xml(h_text)
            cleaned = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', cleaned)
            story.append(Paragraph(cleaned, styles["PdfTitle"]))
            story.append(Spacer(1, 8))
        elif line.startswith("## "):
            h_text = line[3:]
            cleaned = clean_xml(h_text)
            cleaned = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', cleaned)
            story.append(Paragraph(cleaned, styles["PdfH2"]))
            story.append(Spacer(1, 6))
        elif line.startswith("### "):
            h_text = line[4:]
            cleaned = clean_xml(h_text)
            cleaned = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', cleaned)
            story.append(Paragraph(cleaned, styles["PdfH3"]))
            story.append(Spacer(1, 4))
        elif line.startswith("- ") or line.startswith("* "):
            bullet_text = line[2:]
            cleaned = clean_xml(bullet_text)
            cleaned = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', cleaned)
            story.append(Paragraph(f"&bull; {cleaned}", styles["PdfBullet"]))
            in_list = True
        elif line.startswith("> "):
            quote_text = line[2:]
            cleaned = clean_xml(quote_text)
            cleaned = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', cleaned)
            story.append(Paragraph(cleaned, styles["PdfQuote"]))
            story.append(Spacer(1, 6))
        else:
            cleaned = clean_xml(line)
            cleaned = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', cleaned)
            cleaned = re.sub(r'\*(.*?)\*', r'<i>\1</i>', cleaned)
            story.append(Paragraph(cleaned, styles["PdfBody"]))
            story.append(Spacer(1, 5))

def generate_pdf_report(
    sample: models.Sample,
    report: models.AIReport,
    profile: models.LaboratoryProfile,
    standards: list
) -> BytesIO:
    """
    Builds a professional laboratory report PDF.
    """
    buffer = BytesIO()
    
    # Target margin size is 40 points (around 0.55 inches) for space efficiency
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=40,
        bottomMargin=40
    )
    
    styles = getSampleStyleSheet()
    
    # Custom Palette
    color_primary = colors.HexColor('#0369a1') # Deep Blue
    color_secondary = colors.HexColor('#0284c7') # Light Blue
    color_text = colors.HexColor('#1e293b') # Dark Charcoal
    color_background = colors.HexColor('#f8fafc')
    
    # Register styled ParagraphStyles
    styles.add(ParagraphStyle(
        'PdfTitle',
        fontName='Helvetica-Bold',
        fontSize=18,
        leading=22,
        textColor=color_primary,
        spaceAfter=10
    ))
    
    styles.add(ParagraphStyle(
        'PdfH2',
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=color_primary,
        spaceBefore=8,
        spaceAfter=6
    ))
    
    styles.add(ParagraphStyle(
        'PdfH3',
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=color_secondary,
        spaceBefore=6,
        spaceAfter=4
    ))
    
    styles.add(ParagraphStyle(
        'PdfBody',
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=color_text
    ))
    
    styles.add(ParagraphStyle(
        'PdfBullet',
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        leftIndent=15,
        firstLineIndent=-10,
        textColor=color_text,
        spaceAfter=3
    ))
    
    styles.add(ParagraphStyle(
        'PdfQuote',
        fontName='Helvetica-Oblique',
        fontSize=9,
        leading=12,
        leftIndent=15,
        textColor=colors.HexColor('#475569')
    ))
    
    story = []
    
    # ----------------------------------------------------
    # 1. Laboratory Profile Header Block
    # ----------------------------------------------------
    header_data = [
        [
            Paragraph(f"<b>{clean_xml(profile.laboratory_name)}</b><br/>"
                      f"<font size=7 textColor='#475569'>{clean_xml(profile.laboratory_address)}<br/>"
                      f"Email: {clean_xml(profile.laboratory_email)} | Phone: {clean_xml(profile.laboratory_phone)}</font>", styles["PdfBody"]),
            Paragraph(f"<font size=7 textColor='#0369a1'><b>ACCREDITATION:</b><br/>{clean_xml(profile.accreditation_number)}</font>", ParagraphStyle('RightAlignHeader', parent=styles['PdfBody'], alignment=TA_RIGHT))
        ]
    ]
    header_table = Table(header_data, colWidths=[350, 182])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 4))
    
    # Divider Rule
    line_table = Table([[""]], colWidths=[532])
    line_table.setStyle(TableStyle([
        ('LINEBELOW', (0, 0), (-1, -1), 1.5, color_secondary),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 0),
    ]))
    story.append(line_table)
    story.append(Spacer(1, 10))
    
    # Title
    story.append(Paragraph("<b>LABORATORY WATER QUALITY ASSESSMENT REPORT</b>", styles["PdfTitle"]))
    story.append(Spacer(1, 6))
    
    # ----------------------------------------------------
    # 2. Sample Registration Information
    # ----------------------------------------------------
    metadata_data = [
        [Paragraph("<b>Sample ID:</b>", styles["PdfBody"]), Paragraph(str(sample.id), styles["PdfBody"]),
         Paragraph("<b>Sample Name:</b>", styles["PdfBody"]), Paragraph(clean_xml(sample.sample_name), styles["PdfBody"])],
        [Paragraph("<b>Sample Type:</b>", styles["PdfBody"]), Paragraph(clean_xml(sample.sample_type), styles["PdfBody"]),
         Paragraph("<b>Source Location:</b>", styles["PdfBody"]), Paragraph(clean_xml(sample.source_location), styles["PdfBody"])],
        [Paragraph("<b>Collection Date:</b>", styles["PdfBody"]), Paragraph(sample.collection_date.strftime("%Y-%m-%d %H:%M"), styles["PdfBody"]),
         Paragraph("<b>Registration Date:</b>", styles["PdfBody"]), Paragraph(sample.registration_date.strftime("%Y-%m-%d %H:%M"), styles["PdfBody"])],
        [Paragraph("<b>Collected By:</b>", styles["PdfBody"]), Paragraph(clean_xml(sample.collected_by or "N/A"), styles["PdfBody"]),
         Paragraph("<b>Received By:</b>", styles["PdfBody"]), Paragraph(clean_xml(sample.received_by or "N/A"), styles["PdfBody"])],
        [Paragraph("<b>Status:</b>", styles["PdfBody"]), Paragraph(clean_xml(sample.status), styles["PdfBody"]),
         Paragraph("", styles["PdfBody"]), Paragraph("", styles["PdfBody"])],
    ]
    metadata_table = Table(metadata_data, colWidths=[90, 176, 90, 176])
    metadata_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BACKGROUND', (0, 0), (-1, -1), color_background),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(Paragraph("<b>1. SAMPLE METADATA & REGISTRATION</b>", styles["PdfH2"]))
    story.append(Spacer(1, 4))
    story.append(metadata_table)
    story.append(Spacer(1, 10))
    
    # ----------------------------------------------------
    # 3. Field Observations
    # ----------------------------------------------------
    story.append(Paragraph("<b>2. FIELD OBSERVATIONS & NOTES</b>", styles["PdfH2"]))
    story.append(Spacer(1, 4))
    obs_text = clean_xml(sample.field_observation) or "No specific field observations recorded during receipt."
    obs_box = Table([[Paragraph(f"<i>Field Personnel Notes:</i> {obs_text}", styles["PdfBody"])]], colWidths=[532])
    obs_box.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0f9ff')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#bae6fd')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(obs_box)
    story.append(Spacer(1, 10))
    
    # ----------------------------------------------------
    # 4. Laboratory Parameters Table
    # ----------------------------------------------------
    results_data = [
        [
            Paragraph("<b>Parameter</b>", styles["PdfBody"]),
            Paragraph("<b>Measured Value</b>", styles["PdfBody"]),
            Paragraph("<b>Reference Standard Limit</b>", styles["PdfBody"]),
            Paragraph("<b>Unit</b>", styles["PdfBody"]),
            Paragraph("<b>Status</b>", styles["PdfBody"])
        ]
    ]
    
    std_map = {std.parameter_name: std for std in standards}
    for param in sample.parameters:
        p_name = param.parameter_name
        p_val = param.parameter_value
        p_unit = param.parameter_unit or ""
        
        std = std_map.get(p_name)
        label = std.parameter_label if std else p_name.replace("_", " ").title()
        
        status_str = "Compliant"
        status_color = "#10b981" # Green
        limit_str = "No Limit"
        
        if std:
            min_v = std.min_value
            max_v = std.max_value
            if min_v is not None and max_v is not None:
                limit_str = f"{min_v} - {max_v}"
            elif min_v is not None:
                limit_str = f"&ge; {min_v}"
            elif max_v is not None:
                limit_str = f"&le; {max_v}"
                
            try:
                val_float = float(p_val)
                if min_v is not None and val_float < min_v:
                    status_str = "Exceeded (Low)"
                    status_color = "#ef4444"
                elif max_v is not None and val_float > max_v:
                    status_str = "Exceeded"
                    status_color = "#ef4444"
            except ValueError:
                # String comparison
                if str(p_val).lower() not in ["clear", "odorless", "none", "n/a", "no"]:
                    status_str = "Anomaly"
                    status_color = "#ef4444"
        
        val_display = clean_xml(p_val)
        if status_color == "#ef4444":
            val_display = f"<font color='{status_color}'><b>{val_display}</b></font>"
            
        results_data.append([
            Paragraph(clean_xml(label), styles["PdfBody"]),
            Paragraph(val_display, styles["PdfBody"]),
            Paragraph(limit_str, styles["PdfBody"]),
            Paragraph(clean_xml(p_unit), styles["PdfBody"]),
            Paragraph(f"<b><font color='{status_color}'>{status_str}</font></b>", styles["PdfBody"])
        ])
        
    results_table = Table(results_data, colWidths=[140, 100, 120, 72, 100])
    results_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e2e8f0')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    
    story.append(Paragraph("<b>3. LABORATORY TESTING METRICS</b>", styles["PdfH2"]))
    story.append(Spacer(1, 4))
    story.append(results_table)
    story.append(Spacer(1, 10))
    
    # ----------------------------------------------------
    # 5. WQI Scorecard Display
    # ----------------------------------------------------
    wqi_val = report.wqi
    wqi_class = report.compliance_status or "Good"
    
    wqi_color = "#10b981" # Green
    if wqi_val is not None:
        if wqi_val > 100.0:
            wqi_color = "#ef4444" # Red
        elif wqi_val > 50.0:
            wqi_color = "#f97316" # Orange
            
    # Clean the markdown formatting in brief recommendations
    brief_recs = report.recommendations or "No treatment required."
    brief_recs = clean_xml(brief_recs)
    brief_recs = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', brief_recs)
    brief_recs = re.sub(r'\*(.*?)\*', r'<i>\1</i>', brief_recs)
    brief_recs = brief_recs.replace("\n", "<br/>")

    wqi_data = [
        [
            Paragraph(f"<font size=8 textColor='#475569'><b>WATER QUALITY INDEX (WQI)</b></font><br/>"
                      f"<font size=28 color='{wqi_color}'><b>{wqi_val if wqi_val is not None else '--'}</b></font><br/>"
                      f"<font size=11 color='{wqi_color}'><b>Category: {clean_xml(wqi_class)}</b></font>", styles["PdfBody"]),
            Paragraph(f"<b>Compliance Assessment:</b> {clean_xml(report.compliance_status or 'N/A')}<br/>"
                      f"<b>Health Risk Category:</b> <font color='{wqi_color}'><b>{clean_xml(report.risk_level or 'Low')}</b></font><br/><br/>"
                      f"<i>Mitigation Summary:</i><br/>{brief_recs}", styles["PdfBody"])
        ]
    ]
    wqi_table = Table(wqi_data, colWidths=[180, 352])
    wqi_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BACKGROUND', (0, 0), (-1, -1), color_background),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    
    story.append(Paragraph("<b>4. MATHEMATICAL INDEX EVALUATION</b>", styles["PdfH2"]))
    story.append(Spacer(1, 4))
    story.append(wqi_table)
    
    # ----------------------------------------------------
    # 6. Detailed Gemini AI Expert Report (Page Break)
    # ----------------------------------------------------
    story.append(PageBreak())
    story.append(Paragraph("<b>5. GEMINI AI EXPERT SCIENTIFIC INTERPRETATION</b>", styles["PdfTitle"]))
    story.append(Spacer(1, 4))
    
    # Parse markdown into PDF paragraphs
    parse_markdown_to_story(report.report_text, styles, story)
    
    # ----------------------------------------------------
    # 7. Signature Sections
    # ----------------------------------------------------
    sig_data = [
        [
            Paragraph("<b>Report Compiled By:</b><br/><br/><br/>"
                      "___________________________________________<br/>"
                      "<b>Laboratory Analyst Signature</b><br/>"
                      f"Date: {datetime.now().strftime('%Y-%m-%d')}", styles["PdfBody"]),
            Paragraph("<b>Authorized Certification & Approval:</b><br/><br/><br/>"
                      "___________________________________________<br/>"
                      "<b>Authorized Laboratory Manager Signature</b><br/>"
                      f"Date: {datetime.now().strftime('%Y-%m-%d')}", styles["PdfBody"])
        ]
    ]
    sig_table = Table(sig_data, colWidths=[266, 266])
    sig_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
    ]))
    
    story.append(KeepTogether([
        Spacer(1, 15),
        sig_table
    ]))
    
    doc.build(story)
    buffer.seek(0)
    return buffer
