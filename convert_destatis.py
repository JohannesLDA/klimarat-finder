"""
Convert Destatis Gemeindeverzeichnis XLSX to gemeinden.csv.
Filters by population cutoff from config.

Usage: uv run convert_destatis.py
"""
import openpyxl
import csv
from pathlib import Path
from config import MIN_POPULATION

DATA_DIR = Path(__file__).parent / "data"
XLSX_FILE = DATA_DIR / "AuszugGV3QAktuell.xlsx"
CSV_FILE = DATA_DIR / "gemeinden.csv"

# Satzart 60 = Gemeinde-Ebene (die eigentlichen Gemeinden mit Daten)
SATZART_GEMEINDE = "60"


def convert():
    wb = openpyxl.load_workbook(XLSX_FILE, read_only=True)
    ws = wb["Onlineprodukt_Gemeinden30092025"]

    gemeinden = []
    for row in ws.iter_rows(values_only=True):
        satzart = str(row[0]).strip() if row[0] else ""
        if satzart != SATZART_GEMEINDE:
            continue

        name = str(row[7]).strip() if row[7] else ""
        einwohner = row[9]  # Bevölkerung insgesamt

        if not einwohner or not isinstance(einwohner, (int, float)):
            continue

        einwohner = int(einwohner)
        if einwohner < MIN_POPULATION:
            continue

        # Bundesland from ARS Land code
        land_code = str(row[2]).strip() if row[2] else ""
        bundesland = LAND_CODES.get(land_code, "")

        # Clean name: remove ", Stadt" / ", Landeshauptstadt" etc. for search
        clean_name = name
        for suffix in [", Freie und Hansestadt", ", Freie Hansestadt",
                       ", Stadt", ", Landeshauptstadt", ", Hansestadt",
                       ", Universitätsstadt", ", Bundesstadt",
                       ", kreisfreie Stadt", ", Große Kreisstadt"]:
            clean_name = clean_name.replace(suffix, "")

        # Determine typ
        typ = "Stadt" if ", Stadt" in name or ", Landeshauptstadt" in name or ", Hansestadt" in name else "Gemeinde"

        gemeinden.append({
            "gemeinde": clean_name,
            "bundesland": bundesland,
            "einwohner": einwohner,
            "typ": typ,
            "name_original": name,
        })

    wb.close()

    # Sort by population descending
    gemeinden.sort(key=lambda x: x["einwohner"], reverse=True)

    # Write CSV
    with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["gemeinde", "bundesland", "einwohner", "typ"])
        writer.writeheader()
        for g in gemeinden:
            writer.writerow({k: g[k] for k in ["gemeinde", "bundesland", "einwohner", "typ"]})

    print(f"Wrote {len(gemeinden)} municipalities (>= {MIN_POPULATION:,} inhabitants) to {CSV_FILE}")
    print(f"Top 10:")
    for g in gemeinden[:10]:
        print(f"  {g['gemeinde']:30s} {g['bundesland']:25s} {g['einwohner']:>10,}")


LAND_CODES = {
    "01": "Schleswig-Holstein",
    "02": "Hamburg",
    "03": "Niedersachsen",
    "04": "Bremen",
    "05": "Nordrhein-Westfalen",
    "06": "Hessen",
    "07": "Rheinland-Pfalz",
    "08": "Baden-Württemberg",
    "09": "Bayern",
    "10": "Saarland",
    "11": "Berlin",
    "12": "Brandenburg",
    "13": "Mecklenburg-Vorpommern",
    "14": "Sachsen",
    "15": "Sachsen-Anhalt",
    "16": "Thüringen",
}


if __name__ == "__main__":
    convert()
