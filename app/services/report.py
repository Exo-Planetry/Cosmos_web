import html
import json
from xml.sax.saxutils import escape as xml_escape


def _extract_fields(result: dict) -> dict:
    return result.get("target_data") or result.get("properties") or {}


def _extract_assessment(result: dict) -> dict:
    a = result.get("candidate_assessment")
    if isinstance(a, dict):
        return a
    val = result.get("validation") or {}
    hab = result.get("habitability") or {}
    return {
        "score": round(float(hab.get("score", 0) or 0) * 100, 1),
        "label": hab.get("status", "Assessment"),
        "false_positive_risk": round(float(val.get("false_positive_prob", 0) or 0) * 100, 1),
    }


def render_report(result: dict) -> str:
    d = _extract_fields(result)
    a = _extract_assessment(result)
    title = result.get("target_name") or result.get("target") or "Unknown Target"
    rows = "".join(
        f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>"
        for k, v in d.items()
        if v is not None
    )
    score_txt = html.escape(str(a.get("score", "—")))
    label_txt = html.escape(str(a.get("label", "Assessment")))
    fp_txt = html.escape(str(a.get("false_positive_risk", "—")))
    evidence = result.get("evidence_fusion") or result.get("special_outputs") or {}
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        "<title>COSMOS Report</title>"
        "<style>body{font:16px system-ui;background:#07111f;color:#eaf2ff;max-width:980px;margin:auto;padding:24px}"
        "section{background:#101d30;border:1px solid #263b59;border-radius:18px;padding:22px;margin:16px 0}"
        "table{width:100%;border-collapse:collapse}td{padding:9px;border-bottom:1px solid #263b59}"
        "pre{white-space:pre-wrap;overflow:auto}</style></head><body>"
        "<h1>COSMOS Scientific Report</h1>"
        "<p>Evidence-based assessment; not scientific confirmation.</p>"
        f"<section><h2>{html.escape(str(title))}</h2>"
        f"<h3>{score_txt}/100 · {label_txt}</h3>"
        f"<p>False-positive risk: {fp_txt}%</p></section>"
        f"<section><h2>Target data</h2><table>{rows}</table></section>"
        f"<section><h2>Evidence</h2><pre>{html.escape(json.dumps(evidence, indent=2, default=str))}</pre></section>"
        f"<section><h2>Provenance</h2><pre>{html.escape(json.dumps(result.get('provenance', {}), indent=2, default=str))}</pre></section>"
        "</body></html>"
    )


def render_pdf(result: dict) -> bytes:
    from io import BytesIO
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title = result.get("target_name") or result.get("target") or "Unknown"
    a = _extract_assessment(result)
    d = _extract_fields(result)

    story = [
        Paragraph("COSMOS Scientific Report", styles["Title"]),
        Paragraph("Evidence-based candidate assessment — not planet confirmation.", styles["BodyText"]),
        Spacer(1, 12),
        Paragraph(xml_escape(str(title)), styles["Heading2"]),
        Paragraph(f"Score: {xml_escape(str(a.get('score', '—')))}/100", styles["Heading3"]),
        Paragraph(f"False-positive risk: {xml_escape(str(a.get('false_positive_risk', '—')))}%", styles["BodyText"]),
        Spacer(1, 12),
    ]
    rows = [[Paragraph("<b>Field</b>", styles["BodyText"]), Paragraph("<b>Value</b>", styles["BodyText"])]]
    for k, v in d.items():
        if v is not None:
            rows.append(
                [
                    Paragraph(xml_escape(str(k)), styles["BodyText"]),
                    Paragraph(xml_escape(str(v)), styles["BodyText"]),
                ]
            )
    t = Table(rows, colWidths=[160, 350])
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story += [
        t,
        Spacer(1, 12),
        Paragraph("Provenance", styles["Heading3"]),
        Paragraph(xml_escape(json.dumps(result.get("provenance", {}), default=str)), styles["BodyText"]),
    ]
    doc.build(story)
    return buf.getvalue()
