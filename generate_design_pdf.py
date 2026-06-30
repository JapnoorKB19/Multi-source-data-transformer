"""Generates the one-page technical design document PDF."""
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)

OUTPUT = "JapnoorKaur_kaurjapnoor123@gmail.com_Eightfold.pdf"

def build():
    doc = SimpleDocTemplate(
        OUTPUT,
        pagesize=letter,
        leftMargin=0.65*inch,
        rightMargin=0.65*inch,
        topMargin=0.55*inch,
        bottomMargin=0.5*inch,
    )
    styles = getSampleStyleSheet()

    BLUE = colors.HexColor("#1a4e8a")
    DARK = colors.HexColor("#1a1a1a")
    MID = colors.HexColor("#444444")
    LIGHT_BG = colors.HexColor("#f0f4fa")
    BORDER = colors.HexColor("#c5d3e8")

    title_style = ParagraphStyle("title", parent=styles["Normal"],
        fontSize=14, textColor=BLUE, fontName="Helvetica-Bold",
        spaceAfter=1, leading=17)
    sub_style = ParagraphStyle("sub", parent=styles["Normal"],
        fontSize=8, textColor=MID, fontName="Helvetica",
        spaceAfter=3, leading=10)
    section_style = ParagraphStyle("section", parent=styles["Normal"],
        fontSize=9, textColor=BLUE, fontName="Helvetica-Bold",
        spaceBefore=4, spaceAfter=2, leading=11)
    body_style = ParagraphStyle("body", parent=styles["Normal"],
        fontSize=7.8, textColor=DARK, fontName="Helvetica",
        spaceAfter=1, leading=10.5)
    bullet_style = ParagraphStyle("bullet", parent=styles["Normal"],
        fontSize=7.6, textColor=DARK, fontName="Helvetica",
        leftIndent=10, spaceAfter=1, leading=10,
        bulletIndent=2, bulletText="•")
    mono_style = ParagraphStyle("mono", parent=styles["Normal"],
        fontSize=7, textColor=DARK, fontName="Courier",
        leftIndent=10, spaceAfter=1, leading=9.5)

    cell_style = ParagraphStyle("cell", parent=styles["Normal"],
        fontSize=6.8, textColor=DARK, fontName="Helvetica",
        leading=9.5, spaceAfter=0)
    cell_bold = ParagraphStyle("cell_bold", parent=styles["Normal"],
        fontSize=6.8, textColor=DARK, fontName="Helvetica-Bold",
        leading=9.5, spaceAfter=0)
    hdr_style = ParagraphStyle("hdr", parent=styles["Normal"],
        fontSize=6.8, textColor=colors.white, fontName="Helvetica-Bold",
        leading=9.5, spaceAfter=0)

    def S(n=2): return Spacer(1, n)
    def HR(): return HRFlowable(width="100%", thickness=0.5, color=BORDER, spaceAfter=3, spaceBefore=3)
    def sec(t): return Paragraph(t, section_style)
    def body(t): return Paragraph(t, body_style)
    def b(t): return Paragraph(t, bullet_style)
    def m(t): return Paragraph(t, mono_style)
    def C(t, bold=False): return Paragraph(t, cell_bold if bold else cell_style)
    def CH(t): return Paragraph(t, hdr_style)

    story = []

    # Header
    story.append(Paragraph("Multi-Source Candidate Data Transformer — Technical Design", title_style))
    story.append(Paragraph("Japnoor Kaur &nbsp;|&nbsp; kaurjapnoor123@gmail.com &nbsp;|&nbsp; Eightfold Assignment", sub_style))
    story.append(HR())

    # ── PIPELINE ──────────────────────────────────────────────────────────────
    story.append(sec("1. Pipeline Stages"))
    pipeline_data = [
        [CH("Stage"), CH("What happens"), CH("Key decisions")],
        [C("Detect",True), C("Infer source type from file extension + name"), C("CSV→csv_extractor; .json→ats_json; .txt→notes; 'github' in name→github_extractor")],
        [C("Extract",True), C("Source-specific parser → RawCandidate (flat intermediate)"), C("ATS field names remapped (org→company, from→start); notes: regex/keywords only")],
        [C("Normalize",True), C("Phone→E.164; date→YYYY-MM; country→ISO-3166-alpha2; skill→canonical"), C("Applied inside merger, not extractors — keeps extractors dumb and testable")],
        [C("Merge",True), C("Group by email (primary key), name fallback; resolve scalars, union lists"), C("Scalar winner = highest-priority source; conflict → 15% confidence penalty")],
        [C("Confidence",True), C("Per-field weight from source; overall = avg over populated required fields"), C("Priority: ats_json(4) > csv(3) > github(2) > notes(1)")],
        [C("Project",True), C("Apply runtime config: select fields, rename, normalize, toggle provenance"), C("Clean split: CanonicalProfile (internal) → projected dict (external)")],
        [C("Validate",True), C("Check required fields per on_missing policy (null / omit / error)"), C("Errors logged; failing profiles excluded, rest of pipeline continues")],
    ]
    t = Table(pipeline_data, colWidths=[0.85*inch, 2.1*inch, 3.6*inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), BLUE),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [LIGHT_BG, colors.white]),
        ("GRID", (0,0), (-1,-1), 0.4, BORDER),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("LEFTPADDING", (0,0), (-1,-1), 4),
        ("RIGHTPADDING", (0,0), (-1,-1), 4),
        ("TOPPADDING", (0,0), (-1,-1), 2),
        ("BOTTOMPADDING", (0,0), (-1,-1), 2),
    ]))
    story.append(t)
    story.append(S())

    # ── TWO-COLUMN: SCHEMA + MERGE ────────────────────────────────────────────
    schema_content = [
        sec("2. Canonical Schema &amp; Normalization"),
        S(1),
        body("<b>candidate_id</b> — SHA-1(sorted emails) | SHA-1(name)"),
        body("<b>emails</b> string[] · <b>phones</b> string[] (E.164) · <b>headline</b> string|null"),
        body("<b>location</b> {city, region, country: <b>ISO-3166-alpha2</b>}"),
        body("<b>links</b> {linkedin, github, portfolio, other[]}"),
        body("<b>years_experience</b> number|null"),
        body("<b>skills</b> [{name, confidence, sources[]}] — canonical names"),
        body("<b>experience</b> [{company, title, start, end, summary}] — <b>YYYY-MM</b>"),
        body("<b>education</b> [{institution, degree, field, end_year}]"),
        body("<b>provenance</b> [{field, source, method}] · <b>overall_confidence</b> 0–1"),
        S(2),
        body("<b>Normalization:</b>"),
        b("Phones → E.164 via <i>phonenumbers</i>; unparseable → null"),
        b("Dates → YYYY-MM (YYYY-MM-DD, 'Jan 2021', YYYY, present→null)"),
        b("Country → ISO-3166-alpha2 via alias map + pycountry fuzzy"),
        b("Skills → canonical map; unknown → title-case, never invented"),
    ]

    merge_content = [
        sec("3. Merge &amp; Conflict Resolution"),
        S(1),
        body("<b>Identity matching:</b>"),
        b("Primary key: normalized email (lowercase)"),
        b("Fallback: exact normalized name when no email"),
        b("Any shared email collapses two groups into one"),
        S(2),
        body("<b>Scalar fields</b> (name, headline, location, yoe):"),
        b("Winner = highest source_priority; ties → source_confidence"),
        b("Conflict (sources disagree) → penalty: conf × 0.85"),
        S(2),
        body("<b>List fields</b> (emails, phones, skills, exp, edu):"),
        b("Union across sources; deduped by lowercase key"),
        b("Experience key: (company.lower, title.lower)"),
        S(2),
        body("<b>Confidence:</b>"),
        b("Per-field: ats=0.90 · csv=0.85 · github=0.80 · notes=0.70"),
        b("overall = avg(populated required fields); floor 0.5"),
    ]

    col1 = [[item] for item in schema_content]
    col2 = [[item] for item in merge_content]

    # Interleave as two-column table
    from reportlab.platypus import KeepInFrame
    left_frame = KeepInFrame(3.2*inch, 4*inch, schema_content, mode='shrink')
    right_frame = KeepInFrame(3.2*inch, 4*inch, merge_content, mode='shrink')
    two_col = Table([[left_frame, right_frame]], colWidths=[3.3*inch, 3.3*inch])
    two_col.setStyle(TableStyle([
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("LEFTPADDING", (0,0), (-1,-1), 0),
        ("RIGHTPADDING", (0,0), (-1,-1), 6),
        ("TOPPADDING", (0,0), (-1,-1), 0),
        ("BOTTOMPADDING", (0,0), (-1,-1), 0),
        ("LINEBEFORE", (1,0), (1,-1), 0.5, BORDER),
        ("LEFTPADDING", (1,0), (1,-1), 8),
    ]))
    story.append(two_col)
    story.append(HR())

    # ── CONFIG + EDGE CASES ───────────────────────────────────────────────────
    story.append(sec("4. Runtime Config — Projection + Validation"))
    story.append(body(
        "The engine always builds a full <b>CanonicalProfile</b> internally. A runtime config drives a "
        "<b>projection layer</b> that reshapes the output without touching extraction or merge logic. "
        "Config keys: <b>fields[]</b> (path, from, type, normalize, required), <b>include_confidence</b>, "
        "<b>include_provenance</b>, <b>on_missing</b> (null | omit | error)."
    ))
    story.append(S(2))
    story.append(body("<b>Path syntax:</b> simple key · nested (location.city) · array index (emails[0]) · array map (skills[].name)"))
    story.append(body("<b>Validation:</b> after projection, required fields checked per on_missing; per-field type checked; errors logged, profile excluded."))
    story.append(S(3))

    story.append(sec("5. Edge Cases &amp; Scope Decisions"))

    GREEN = colors.HexColor("#1a7a1a")
    ORANGE = colors.HexColor("#8a4a00")
    cell_green = ParagraphStyle("cg", parent=cell_style, textColor=GREEN)
    cell_orange = ParagraphStyle("co", parent=cell_style, textColor=ORANGE)

    edge_data = [
        [CH("Edge case"), CH("Handling"), CH("Status")],
        [C("Same candidate in multiple sources with different emails",True),
         C("Any shared email collapses groups; otherwise treated as separate candidates"),
         Paragraph("Handled", cell_green)],
        [C("Garbage / malformed source file (bad JSON, empty CSV)",True),
         C("Extractor catches exception, logs error, returns []; pipeline continues on remaining sources"),
         Paragraph("Handled", cell_green)],
        [C("Phone in local format: (415) 555-2671 or 415-555-2671",True),
         C("phonenumbers.parse(raw, default_region='US') → E.164; invalid → null, never coerced"),
         Paragraph("Handled", cell_green)],
        [C("ATS record with null / missing required fields",True),
         C("Each field independently null-guarded; extractor returns sparse RawCandidate; pipeline continues"),
         Paragraph("Handled", cell_green)],
        [C("Skill variants: 'k8s', 'Kubernetes', 'kubernetes'",True),
         C("Static canonical lookup table; unknown skills title-cased, never invented or hallucinated"),
         Paragraph("Handled", cell_green)],
        [C("LinkedIn / resume PDF scraping",True),
         C("LinkedIn requires OAuth; resume PDF needs NLP/OCR. Both descoped — URL stored in links only."),
         Paragraph("Descoped\n(noted)", cell_orange)],
        [C("Fuzzy name dedup (Alice J. vs Alice Johnson)",True),
         C("Exact normalized match only; Levenshtein risks false merges without a labeled ground-truth corpus"),
         Paragraph("Descoped\n(noted)", cell_orange)],
    ]
    et = Table(edge_data, colWidths=[1.75*inch, 3.55*inch, 1.25*inch])
    et.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), BLUE),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [LIGHT_BG, colors.white]),
        ("GRID", (0,0), (-1,-1), 0.4, BORDER),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("LEFTPADDING", (0,0), (-1,-1), 4),
        ("RIGHTPADDING", (0,0), (-1,-1), 4),
        ("TOPPADDING", (0,0), (-1,-1), 2),
        ("BOTTOMPADDING", (0,0), (-1,-1), 2),
    ]))
    story.append(et)

    doc.build(story)
    print(f"Generated: {OUTPUT}")


if __name__ == "__main__":
    build()
