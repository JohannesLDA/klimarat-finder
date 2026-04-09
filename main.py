"""
Klimarat-Finder: Searches for official climate councils in German municipalities.
Uses Perplexity Sonar API for web search + analysis.

Usage:
    uv run main.py                  # Run full search
    uv run main.py --test           # Test with 5 cities
    uv run main.py --min-pop 50000  # Custom population threshold
"""
import asyncio
import json
import argparse
import re
import html as html_lib
import pandas as pd
import httpx
from tqdm import tqdm
from pathlib import Path

from config import MAX_CONCURRENCY, MIN_POPULATION
from api import search_klimarat
from gemeinden import load_gemeinden

RESULTS_DIR = Path(__file__).parent / "results"


def clean_field(val) -> str:
    """Return empty string for None, NaN, 'nan', 'None', etc."""
    if val is None:
        return ""
    s = str(val)
    if s.lower() in ("nan", "none", "null", "unklar"):
        return ""
    # Strip inline citation markers like [1], [3][5], etc.
    s = re.sub(r'\[(\d+)\]', '', s).strip()
    return s


def escape(val) -> str:
    """Clean field value and HTML-escape it."""
    return html_lib.escape(clean_field(val))


async def run_search(df: pd.DataFrame, max_concurrent: int = MAX_CONCURRENCY) -> list[dict]:
    """Run parallel searches for all municipalities."""
    semaphore = asyncio.Semaphore(max_concurrent)
    results = []

    async with httpx.AsyncClient() as client:
        tasks = []
        for _, row in df.iterrows():
            task = search_klimarat(
                client=client,
                gemeinde=row["gemeinde"],
                bundesland=row["bundesland"],
                typ=row.get("typ", "Stadt"),
                semaphore=semaphore,
            )
            tasks.append(task)

        pbar = tqdm(total=len(tasks), desc="Searching municipalities")
        for coro in asyncio.as_completed(tasks):
            result = await coro
            results.append(result)
            n = len(result.get("gefundene_gremien", []))
            status = f"✓ {n}" if n > 0 else "✗"
            if result.get("error"):
                status = "⚠"
            pbar.set_postfix_str(f"{result['gemeinde']} {status}")
            pbar.update(1)
        pbar.close()

    return results


def build_klimarat_table(results: list[dict]) -> pd.DataFrame:
    """Build a flat table organized by Klimarat (not by Gemeinde)."""
    rows = []
    for r in results:
        gremien = r.get("gefundene_gremien", [])
        citations = r.get("citations", [])

        if not gremien:
            rows.append({
                "gesucht_in": r["gemeinde"],
                "gesucht_bundesland": r["bundesland"],
                "name": None,
                "zugehoerige_kommune": None,
                "typ": None,
                "status": None,
                "gruendungsjahr": None,
                "klima_mandat": None,
                "beschreibung": r.get("keine_ergebnisse_bemerkung") or r.get("error"),
                "primaerquelle_url": None,
                "kontakt_email": None,
                "kontakt_person": None,
                "konfidenz": r.get("konfidenz"),
                "citations": "; ".join(citations) if citations else None,
            })
        else:
            for g in gremien:
                rows.append({
                    "gesucht_in": r["gemeinde"],
                    "gesucht_bundesland": r["bundesland"],
                    "name": g.get("name"),
                    "zugehoerige_kommune": g.get("zugehoerige_kommune"),
                    "typ": g.get("typ"),
                    "status": g.get("status"),
                    "gruendungsjahr": g.get("gruendungsjahr"),
                    "klima_mandat": g.get("klima_mandat"),
                    "beschreibung": g.get("beschreibung"),
                    "primaerquelle_url": g.get("primaerquelle_url"),
                    "kontakt_email": g.get("kontakt_email"),
                    "kontakt_person": g.get("kontakt_person"),
                    "konfidenz": r.get("konfidenz"),
                    "citations": "; ".join(citations) if citations else None,
                })

    return pd.DataFrame(rows)


def save_results(results: list[dict]):
    """Save results as CSV, JSON, and interactive HTML."""
    RESULTS_DIR.mkdir(exist_ok=True)

    # JSON (full raw data)
    json_path = RESULTS_DIR / "ergebnisse_raw.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    # Build klimarat-centric table
    df = build_klimarat_table(results)

    # CSV
    csv_path = RESULTS_DIR / "ergebnisse.csv"
    df.to_csv(csv_path, index=False, encoding="utf-8")

    # Interactive HTML
    html_path = RESULTS_DIR / "ergebnisse.html"
    generate_html_table(df, html_path)

    # Summary
    found = df[df["name"].notna()]
    aktiv = found[found["status"] == "aktiv"]
    errors = [r for r in results if r.get("error")]

    print(f"\n--- Ergebnisse ---")
    print(f"Gemeinden durchsucht: {len(results)}")
    print(f"Gremien gefunden: {len(found)} ({len(aktiv)} aktiv)")
    print(f"Fehler: {len(errors)}")
    print(f"\nDateien:")
    print(f"  {csv_path}")
    print(f"  {json_path}")
    print(f"  {html_path}")


def generate_html_table(df: pd.DataFrame, path: Path):
    """Generate an interactive HTML table with expandable detail rows."""
    found = df[df["name"].notna()].copy()
    no_result = df[df["name"].isna()]

    rows_html = ""
    for idx, r in found.iterrows():
        # Citations as clickable links
        citations_html = ""
        if clean_field(r.get("citations")):
            for i, url in enumerate(str(r["citations"]).split("; "), 1):
                url = url.strip()
                if url.startswith("http"):
                    citations_html += f'<a href="{html_lib.escape(url)}" target="_blank">[{i}]</a> '

        primaer_html = ""
        purl = clean_field(r.get("primaerquelle_url"))
        if purl.startswith("http"):
            citations_html = f'<a href="{html_lib.escape(purl)}" target="_blank">Webseite</a> ' + citations_html

        kontakt = ""
        email = clean_field(r.get("kontakt_email"))
        person = clean_field(r.get("kontakt_person"))
        if person:
            kontakt = html_lib.escape(person)
        if email:
            kontakt += f'{"<br>" if kontakt else ""}<a href="mailto:{html_lib.escape(email)}">{html_lib.escape(email)}</a>'

        status_class = {
            "aktiv": "status-aktiv",
            "aufgelöst": "status-aufgeloest",
        }.get(str(r.get("status", "")), "status-unklar")

        mandat = escape(r.get("klima_mandat"))
        beschreibung = escape(r.get("beschreibung"))

        rows_html += f"""<tr class="row-main" onclick="toggleDetail('detail-{idx}')">
            <td><strong>{escape(r['name'])}</strong></td>
            <td>{escape(r.get('zugehoerige_kommune')) or escape(r['gesucht_in'])}</td>
            <td>{escape(r.get('gesucht_bundesland'))}</td>
            <td>{escape(r.get('typ'))}</td>
            <td><span class="{status_class}">{escape(r.get('status'))}</span></td>
            <td>{escape(r.get('gruendungsjahr'))}</td>
            <td>{mandat[:120] + '...' if len(mandat) > 120 else mandat}</td>
            <td>{kontakt}</td>
        </tr>
        <tr class="row-detail" id="detail-{idx}">
            <td colspan="8">
                <div class="detail-grid">
                    <div class="detail-section">
                        <h4>Klima-Mandat</h4>
                        <p>{mandat or '<em>Nicht angegeben</em>'}</p>
                    </div>
                    <div class="detail-section">
                        <h4>Beschreibung</h4>
                        <p>{beschreibung or '<em>Nicht angegeben</em>'}</p>
                    </div>
                    <div class="detail-section">
                        <h4>Quellen</h4>
                        <p>{citations_html or '<em>Keine</em>'}</p>
                        <p class="cite-note">Quellen aus der Suche zu: {escape(r['gesucht_in'])}</p>
                    </div>
                </div>
            </td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<title>Klimaräte in Deutschland</title>
<style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 20px; background: #f5f5f5; color: #333; }}
    h1 {{ color: #2d5016; margin-bottom: 8px; }}
    .subtitle {{ color: #666; margin-bottom: 20px; }}
    .summary {{ background: white; padding: 15px 20px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); display: flex; gap: 24px; }}
    .stat {{ text-align: center; }}
    .stat-num {{ font-size: 28px; font-weight: 700; color: #2d5016; }}
    .stat-label {{ font-size: 12px; color: #666; }}
    input#search {{ width: 100%; padding: 10px 14px; margin-bottom: 15px; border: 1px solid #ccc; border-radius: 6px; font-size: 14px; }}
    table {{ border-collapse: collapse; width: 100%; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
    th {{ background: #2d5016; color: white; padding: 10px 8px; text-align: left; font-size: 13px; cursor: pointer; white-space: nowrap; }}
    th:hover {{ background: #3a6b1e; }}
    td {{ padding: 8px; border-bottom: 1px solid #eee; font-size: 13px; vertical-align: top; }}
    .row-main {{ cursor: pointer; }}
    .row-main:hover {{ background: #f0f7e8; }}
    .row-detail {{ display: none; background: #fafdf6; }}
    .row-detail.open {{ display: table-row; }}
    .detail-grid {{ display: grid; grid-template-columns: 1fr 2fr 1fr; gap: 20px; padding: 12px 8px; }}
    .detail-section h4 {{ margin: 0 0 6px 0; color: #2d5016; font-size: 13px; }}
    .detail-section p {{ margin: 0; font-size: 13px; line-height: 1.5; }}
    .cite-note {{ margin-top: 8px !important; font-size: 11px !important; color: #999; font-style: italic; }}
    a {{ color: #2d5016; }}
    .status-aktiv {{ background: #d4edda; color: #155724; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
    .status-aufgeloest {{ background: #f8d7da; color: #721c24; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
    .status-unklar {{ background: #fff3cd; color: #856404; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
    .hint {{ font-size: 12px; color: #999; margin-bottom: 10px; }}
</style>
</head>
<body>
<h1>Klimaräte in Deutschland</h1>
<p class="subtitle">Übersicht offiziell eingerichteter Klimagremien in deutschen Kommunen</p>
<div class="summary">
    <div class="stat"><div class="stat-num">{len(found)}</div><div class="stat-label">Gremien gefunden</div></div>
    <div class="stat"><div class="stat-num">{len(found[found['status']=='aktiv'])}</div><div class="stat-label">davon aktiv</div></div>
    <div class="stat"><div class="stat-num">{len(no_result)}</div><div class="stat-label">Kommunen ohne Ergebnis</div></div>
</div>
<input type="text" id="search" placeholder="Suche nach Name, Kommune, Bundesland..." onkeyup="filterTable()">
<p class="hint">Klicke auf eine Zeile für Details, Beschreibung und Quellen.</p>
<table id="results">
<thead><tr>
    <th onclick="sortTable(0)">Name ↕</th>
    <th onclick="sortTable(1)">Kommune ↕</th>
    <th onclick="sortTable(2)">Bundesland ↕</th>
    <th onclick="sortTable(3)">Typ ↕</th>
    <th onclick="sortTable(4)">Status ↕</th>
    <th onclick="sortTable(5)">Seit ↕</th>
    <th onclick="sortTable(6)">Klima-Mandat ↕</th>
    <th>Kontakt</th>
</tr></thead>
<tbody>{rows_html}</tbody>
</table>
<script>
function toggleDetail(id) {{
    const el = document.getElementById(id);
    el.classList.toggle('open');
}}
function filterTable() {{
    const q = document.getElementById('search').value.toLowerCase();
    const rows = document.querySelectorAll('#results tbody tr.row-main');
    rows.forEach(row => {{
        const detail = row.nextElementSibling;
        const match = row.textContent.toLowerCase().includes(q) ||
                      (detail && detail.textContent.toLowerCase().includes(q));
        row.style.display = match ? '' : 'none';
        if (detail) detail.style.display = match && detail.classList.contains('open') ? '' : 'none';
    }});
}}
function sortTable(col) {{
    const tbody = document.querySelector('#results tbody');
    const mainRows = Array.from(tbody.querySelectorAll('tr.row-main'));
    const asc = tbody.dataset.sortCol == col ? !(tbody.dataset.sortAsc === 'true') : true;
    mainRows.sort((a, b) => {{
        const av = a.cells[col].textContent.trim();
        const bv = b.cells[col].textContent.trim();
        return asc ? av.localeCompare(bv, 'de') : bv.localeCompare(av, 'de');
    }});
    mainRows.forEach(row => {{
        const detail = row.nextElementSibling;
        tbody.appendChild(row);
        if (detail && detail.classList.contains('row-detail')) tbody.appendChild(detail);
    }});
    tbody.dataset.sortCol = col;
    tbody.dataset.sortAsc = asc;
}}
</script>
</body>
</html>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)


def main():
    parser = argparse.ArgumentParser(description="Find Klimaräte in German municipalities")
    parser.add_argument("--test", action="store_true", help="Test with 5 cities only")
    parser.add_argument("--min-pop", type=int, default=MIN_POPULATION, help="Min population")
    parser.add_argument("--concurrency", type=int, default=MAX_CONCURRENCY, help="Max parallel requests")
    parser.add_argument("--resume", action="store_true", help="Skip municipalities already in ergebnisse_raw.json")
    args = parser.parse_args()

    df = load_gemeinden(min_pop=args.min_pop)

    if args.test:
        test_cities = ["Berlin", "Köln", "Freiburg im Breisgau", "Heidelberg", "Passau"]
        df = df[df["gemeinde"].isin(test_cities)]
        print(f"TEST MODE: Searching {len(df)} cities")

    existing_results = []
    if args.resume:
        raw_path = RESULTS_DIR / "ergebnisse_raw.json"
        if raw_path.exists():
            with open(raw_path, encoding="utf-8") as f:
                existing_results = json.load(f)
            done = {r["gemeinde"] for r in existing_results if not r.get("error")}
            before = len(df)
            df = df[~df["gemeinde"].isin(done)]
            existing_results = [r for r in existing_results if not r.get("error")]
            print(f"RESUME: Skipping {len(done)} successful, retrying errors, {len(df)} remaining")

    results = asyncio.run(run_search(df, max_concurrent=args.concurrency))
    save_results(existing_results + results)


if __name__ == "__main__":
    main()
