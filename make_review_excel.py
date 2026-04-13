"""Generate a review Excel file merging search results with validation data.
Designed for manual review by non-technical users (FÖJler).
"""
import json
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

RESULTS_DIR = Path(__file__).parent / "results"


def load_data():
    raw_path = RESULTS_DIR / "ergebnisse_raw.json"
    ver_path = RESULTS_DIR / "verified" / "verifiziert_raw.json"

    with open(raw_path, encoding="utf-8") as f:
        search_results = json.load(f)

    verified = {}
    if ver_path.exists():
        with open(ver_path, encoding="utf-8") as f:
            for v in json.load(f):
                key = (v.get("name", ""), v.get("zugehoerige_kommune", ""))
                verified[key] = v

    # Flatten: one row per found Gremium
    rows = []
    for r in search_results:
        citations = r.get("citations", [])
        for g in r.get("gefundene_gremien", []):
            key = (g.get("name", ""), g.get("zugehoerige_kommune", ""))
            v = verified.get(key, {})

            rows.append({
                "name": g.get("name"),
                "kommune": g.get("zugehoerige_kommune") or r.get("gemeinde"),
                "bundesland": r.get("bundesland"),
                "typ": g.get("typ"),
                "status": g.get("status"),
                "gruendungsjahr": g.get("gruendungsjahr"),
                "klima_mandat": v.get("korrigiertes_mandat") or g.get("klima_mandat"),
                "beschreibung": v.get("korrigierte_beschreibung") or g.get("beschreibung"),
                "primaerquelle_url": g.get("primaerquelle_url"),
                "kontakt_email": g.get("kontakt_email"),
                "kontakt_person": g.get("kontakt_person"),
                "alle_quellen": citations,  # full list of Perplexity citations
                # Validation columns
                "ki_validierung": v.get("validierung", "ausstehend"),
                "ki_begruendung": v.get("validierung_begruendung"),
                "nicht_belegte_aussagen": "; ".join(v.get("nicht_belegte_aussagen", [])) or None,
                "relevante_quellen": v.get("relevante_quellen", []),
            })

    return rows


def create_workbook(rows):
    wb = Workbook()
    ws = wb.active
    ws.title = "Prüfung Klimaräte"

    # Colors
    header_fill = PatternFill("solid", fgColor="2D5016")
    header_font = Font(bold=True, color="FFFFFF", name="Arial", size=10)
    section_fill = PatternFill("solid", fgColor="E8F0DC")
    section_font = Font(bold=True, color="2D5016", name="Arial", size=10)
    normal_font = Font(name="Arial", size=10)
    link_font = Font(name="Arial", size=10, color="0563C1", underline="single")
    wrap = Alignment(wrap_text=True, vertical="top")
    thin_border = Border(
        bottom=Side(style="thin", color="CCCCCC"),
    )

    # Validation status colors
    val_colors = {
        "ja": PatternFill("solid", fgColor="D4EDDA"),
        "teilweise": PatternFill("solid", fgColor="FFF3CD"),
        "nein": PatternFill("solid", fgColor="F8D7DA"),
        "nicht_pruefbar": PatternFill("solid", fgColor="E2E3E5"),
        "fehler": PatternFill("solid", fgColor="F8D7DA"),
        "ausstehend": PatternFill("solid", fgColor="E2E3E5"),
    }

    # Review status colors (for dropdown)
    review_colors = {
        "bestätigt": PatternFill("solid", fgColor="D4EDDA"),
        "fraglich": PatternFill("solid", fgColor="FFF3CD"),
        "raus": PatternFill("solid", fgColor="F8D7DA"),
    }

    # Headers: 3 sections
    headers = [
        # Section 1: Gremium-Daten (A-L)
        ("Name", 28),
        ("Kommune", 18),
        ("Bundesland", 16),
        ("Typ", 18),
        ("Status", 10),
        ("Gründungsjahr", 14),
        ("Klima-Mandat", 40),
        ("Beschreibung", 50),
        ("Primärquelle", 35),
        ("Alle Quellen", 45),
        ("Kontakt E-Mail", 25),
        ("Kontakt Person", 20),
        # Section 2: KI-Validierung (M-P)
        ("KI-Validierung", 16),
        ("KI-Begründung", 40),
        ("Nicht belegte Aussagen", 40),
        ("Relevante Quellen", 45),
        # Section 3: Manuelle Prüfung (Q-S, leer)
        ("Prüfstatus", 14),
        ("Typ korrigiert", 18),
        ("Kommentar Prüfer", 40),
    ]

    # Section header row (row 1)
    ws.merge_cells("A1:L1")
    ws["A1"] = "Gremium-Daten (aus KI-Suche)"
    ws["A1"].fill = section_fill
    ws["A1"].font = section_font

    ws.merge_cells("M1:P1")
    ws["M1"] = "KI-Validierung (automatisch)"
    ws["M1"].fill = section_fill
    ws["M1"].font = section_font

    ws.merge_cells("Q1:S1")
    ws["Q1"] = "Manuelle Prüfung (hier ausfüllen)"
    ws["Q1"].fill = PatternFill("solid", fgColor="FFF3CD")
    ws["Q1"].font = section_font

    # Column headers (row 2)
    for col, (name, width) in enumerate(headers, 1):
        cell = ws.cell(row=2, column=col, value=name)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(col)].width = width

    # Data validation for Prüfstatus column
    from openpyxl.worksheet.datavalidation import DataValidation
    dv = DataValidation(
        type="list",
        formula1='"bestätigt,fraglich,raus"',
        allow_blank=True,
        showDropDown=False,
    )
    dv.prompt = "Prüfstatus wählen"
    dv.promptTitle = "Prüfstatus"
    ws.add_data_validation(dv)

    # Data rows
    for i, row in enumerate(rows, 3):
        # Build plain-text URL lists
        alle_quellen = row.get("alle_quellen", [])
        quellen_display = "\n".join(alle_quellen) if alle_quellen else None

        rel_quellen = row.get("relevante_quellen", [])
        rel_display = "\n".join(rel_quellen) if rel_quellen else None

        vals = [
            row["name"],
            row["kommune"],
            row["bundesland"],
            row["typ"],
            row["status"],
            row["gruendungsjahr"],
            row["klima_mandat"],
            row["beschreibung"],
            row["primaerquelle_url"],
            quellen_display,  # Alle Quellen as [1] [2] ...
            row["kontakt_email"],
            row["kontakt_person"],
            row["ki_validierung"],
            row["ki_begruendung"],
            row["nicht_belegte_aussagen"],
            rel_display,  # Relevante Quellen as [1] [2] ...
            None,  # Prüfstatus (leer)
            None,  # Typ korrigiert (leer)
            None,  # Kommentar (leer)
        ]

        for col, val in enumerate(vals, 1):
            cell = ws.cell(row=i, column=col, value=val)
            cell.font = normal_font
            cell.alignment = wrap
            cell.border = thin_border

        # Make Primärquelle URL clickable
        url = row.get("primaerquelle_url")
        if url and str(url).startswith("http"):
            cell_url = ws.cell(row=i, column=9)
            cell_url.hyperlink = url
            cell_url.font = link_font

        # Alle Quellen already written as plain text with newlines

        email = row.get("kontakt_email")
        if email and "@" in str(email):
            cell_email = ws.cell(row=i, column=11)
            cell_email.hyperlink = f"mailto:{email}"
            cell_email.font = link_font

        # Relevante Quellen already written as plain text with newlines

        # Color-code KI-Validierung cell (column M = 13)
        val_status = row.get("ki_validierung", "")
        if val_status in val_colors:
            ws.cell(row=i, column=13).fill = val_colors[val_status]

        # Add data validation to Prüfstatus cell (column Q = 17)
        dv.add(ws.cell(row=i, column=17))

        # Light yellow background for manual review columns (Q-S = 17-19)
        for col in (17, 18, 19):
            ws.cell(row=i, column=col).fill = PatternFill("solid", fgColor="FFFEF0")

    # Freeze panes: header rows + name column
    ws.freeze_panes = "B3"

    # Row height for data rows
    for row_num in range(3, len(rows) + 3):
        ws.row_dimensions[row_num].height = 45

    ws.row_dimensions[1].height = 22
    ws.row_dimensions[2].height = 30

    # Auto-filter
    ws.auto_filter.ref = f"A2:S{len(rows) + 2}"

    # Legend sheet
    ws_legend = wb.create_sheet("Legende")
    ws_legend.column_dimensions["A"].width = 25
    ws_legend.column_dimensions["B"].width = 60

    legend_data = [
        ("Prüfstatus-Optionen", ""),
        ("bestätigt", "Gremium existiert, Infos korrekt (grün markieren)"),
        ("fraglich", "Unklar, weitere Recherche nötig (gelb markieren)"),
        ("raus", "Falsch gefunden, kein echtes Klimagremium (rot markieren)"),
        ("", ""),
        ("KI-Validierung", ""),
        ("ja", "Kernaussagen durch Quellen belegt"),
        ("teilweise", "Gremium existiert, aber nicht alle Details belegbar"),
        ("nein", "Keine Quelle bestätigt Existenz"),
        ("nicht_pruefbar", "Keine der Quellen war erreichbar"),
        ("", ""),
        ("Hinweise", ""),
        ("Typ korrigiert", "Falls der Typ falsch ist, hier den richtigen eintragen"),
        ("Kommentar Prüfer", "Freitext: Anmerkungen, Korrekturen, URLs"),
        ("Primärquelle", "Klickbare Links zur offiziellen Seite"),
    ]

    for i, (a, b) in enumerate(legend_data, 1):
        ws_legend.cell(row=i, column=1, value=a).font = Font(name="Arial", size=10, bold=not b)
        ws_legend.cell(row=i, column=2, value=b).font = Font(name="Arial", size=10)

    return wb


def main():
    rows = load_data()
    print(f"Gremien für Review: {len(rows)}")

    wb = create_workbook(rows)
    out_path = RESULTS_DIR / "review_klimaraete.xlsx"
    wb.save(out_path)
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
