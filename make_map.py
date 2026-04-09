"""Generate an interactive Leaflet map of Klimaräte in Germany.

Run locally: uv run make_map.py
Geocodes municipalities via Nominatim (requires internet, ~1 req/sec).
Results are cached in results/geocode_cache.json.
"""
import json
import time
import pandas as pd
from pathlib import Path
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut

RESULTS_DIR = Path(__file__).parent / "results"
CACHE_FILE = RESULTS_DIR / "geocode_cache.json"


def load_coords_cache() -> dict:
    if CACHE_FILE.exists():
        with open(CACHE_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_coords_cache(cache: dict):
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def geocode_gemeinden(names: list[str]) -> dict:
    """Geocode municipality names via Nominatim. Uses disk cache."""
    cache = load_coords_cache()
    missing = [n for n in names if n not in cache]

    if missing:
        print(f"Geocoding {len(missing)} new municipalities ({len(names)-len(missing)} cached)...")
        geolocator = Nominatim(user_agent="KlimaraeteFinder/1.0")

        for i, name in enumerate(missing):
            search = name.split(",")[0].strip()  # drop suffixes like ", documenta-Stadt"
            try:
                loc = geolocator.geocode(f"{search}, Deutschland", timeout=10)
                if loc:
                    cache[name] = [loc.latitude, loc.longitude]
                else:
                    print(f"  Not found: {name}")
                    cache[name] = None
            except (GeocoderTimedOut, Exception) as e:
                print(f"  Error {name}: {e}")
                cache[name] = None

            if (i + 1) % 20 == 0:
                print(f"  {i+1}/{len(missing)}...")
                save_coords_cache(cache)
            time.sleep(1.1)  # Nominatim rate limit

        save_coords_cache(cache)

    found = sum(1 for v in cache.values() if v is not None)
    print(f"Coordinates: {found}/{len(names)} resolved")
    return cache


# Keep existing static coords as fallback (from previous run with 195 cities)
COORDS_FALLBACK = {
    "Berlin": [52.5200, 13.4050],
    "Hamburg": [53.5753, 10.0153],
    "München": [48.1351, 11.5820],
    "Köln": [50.9333, 6.9500],
    "Frankfurt am Main": [50.1109, 8.6821],
    "Düsseldorf": [51.2217, 6.7762],
    "Stuttgart": [48.7758, 9.1829],
    "Leipzig": [51.3397, 12.3731],
    "Dortmund": [51.5139, 7.4653],
    "Bremen": [53.0793, 8.8017],
    "Essen": [51.4556, 7.0116],
    "Dresden": [51.0504, 13.7373],
    "Nürnberg": [49.4521, 11.0767],
    "Hannover": [52.3759, 9.7320],
    "Duisburg": [51.4344, 6.7623],
    "Bochum": [51.4819, 7.2162],
    "Wuppertal": [51.2562, 7.1508],
    "Bielefeld": [52.0302, 8.5325],
    "Bonn": [50.7374, 7.0982],
    "Mannheim": [49.4875, 8.4660],
    "Karlsruhe": [49.0069, 8.4037],
    "Münster": [51.9607, 7.6261],
    "Augsburg": [48.3705, 10.8978],
    "Wiesbaden": [50.0782, 8.2398],
    "Gelsenkirchen": [51.5177, 7.0857],
    "Mönchengladbach": [51.1805, 6.4428],
    "Aachen": [50.7753, 6.0839],
    "Braunschweig": [52.2689, 10.5268],
    "Kiel": [54.3233, 10.1228],
    "Chemnitz": [50.8278, 12.9214],
    "Magdeburg": [52.1205, 11.6276],
    "Freiburg im Breisgau": [47.9990, 7.8421],
    "Krefeld": [51.3388, 6.5853],
    "Halle (Saale)": [51.4825, 11.9695],
    "Mainz": [49.9929, 8.2473],
    "Erfurt": [50.9787, 11.0328],
    "Lübeck": [53.8655, 10.6866],
    "Oberhausen": [51.4963, 6.8637],
    "Rostock, Hanse- und Universitätsstadt": [54.0924, 12.0991],
    "Kassel, documenta-Stadt": [51.3127, 9.4797],
    "Hagen der FernUniversität": [51.3671, 7.4632],
    "Potsdam": [52.3906, 13.0645],
    "Saarbrücken": [49.2401, 6.9969],
    "Hamm": [51.6739, 7.8151],
    "Ludwigshafen am Rhein": [49.4774, 8.4452],
    "Oldenburg (Oldb)": [53.1435, 8.2146],
    "Mülheim an der Ruhr": [51.4267, 6.8828],
    "Leverkusen": [51.0459, 6.9893],
    "Darmstadt, Wissenschaftsstadt": [49.8728, 8.6512],
    "Osnabrück": [52.2799, 8.0472],
    "Solingen, Klingenstadt": [51.1786, 7.0831],
    "Paderborn": [51.7189, 8.7575],
    "Herne": [51.5363, 7.2197],
    "Heidelberg": [49.3988, 8.6724],
    "Neuss": [51.1983, 6.6878],
    "Regensburg": [49.0134, 12.1016],
    "Ingolstadt": [48.7665, 11.4257],
    "Pforzheim": [48.8913, 8.6938],
    "Würzburg": [49.7944, 9.9294],
    "Offenbach am Main": [50.0956, 8.7761],
    "Fürth": [49.4777, 10.9888],
    "Heilbronn": [49.1427, 9.2109],
    "Ulm": [48.3984, 9.9908],
    "Wolfsburg": [52.4227, 10.7865],
    "Göttingen": [51.5413, 9.9158],
    "Reutlingen": [48.4914, 9.2078],
    "Bremerhaven": [53.5396, 8.5809],
    "Bottrop": [51.5236, 6.9226],
    "Erlangen": [49.5897, 11.0079],
    "Recklinghausen": [51.6153, 7.1978],
    "Remscheid": [51.1793, 7.1898],
    "Koblenz": [50.3569, 7.5890],
    "Bergisch Gladbach": [50.9921, 7.1282],
    "Jena": [50.9272, 11.5899],
    "Salzgitter": [52.1519, 10.3433],
    "Trier": [49.7488, 6.6371],
    "Siegen": [50.8747, 8.0243],
    "Moers": [51.4531, 6.6267],
    "Gütersloh": [51.9065, 8.3786],
    "Kaiserslautern": [49.4440, 7.7689],
    "Hildesheim": [52.1516, 9.9519],
    "Schwerin": [53.6355, 11.4012],
    "Hanau, Brüder-Grimm-Stadt": [50.1333, 8.9167],
    "Flensburg": [54.7833, 9.4333],
    "Esslingen am Neckar": [48.7406, 9.3077],
    "Gera": [50.8773, 12.0810],
    "Cottbus/Chóśebuz": [51.7563, 14.3329],
    "Düren": [50.8042, 6.4890],
    "Ludwigsburg": [48.8975, 9.1922],
    "Tübingen": [48.5216, 9.0576],
    "Iserlohn": [51.3757, 7.7049],
    "Witten": [51.4412, 7.3534],
    "Villingen-Schwenningen": [48.0602, 8.4596],
    "Ratingen": [51.2975, 6.8500],
    "Gießen": [50.5840, 8.6780],
    "Zwickau, Hochschulstadt": [50.7168, 12.4942],
    "Konstanz": [47.6628, 9.1756],
    "Marl": [51.6594, 7.0945],
    "Worms": [49.6317, 8.3653],
    "Lünen": [51.6157, 7.5220],
    "Minden": [52.2893, 8.9124],
    "Norderstedt": [53.6939, 9.9989],
    "Velbert": [51.3415, 7.0440],
    "Delmenhorst": [53.0511, 8.6317],
    "Neumünster": [54.0714, 9.9883],
    "Viersen": [51.2549, 6.3934],
    "Rheine": [52.2804, 7.4402],
    "Bamberg": [49.8988, 10.9028],
    "Troisdorf": [50.8145, 7.1540],
    "Wilhelmshaven": [53.5288, 8.1068],
    "Gladbeck": [51.5712, 6.9855],
    "Dessau-Roßlau": [51.8384, 12.2330],
    "Dorsten": [51.6603, 6.9650],
    "Arnsberg": [51.3983, 8.0706],
    "Lüneburg": [53.2494, 10.4070],
    "Detmold": [51.9345, 8.8792],
    "Brandenburg an der Havel": [52.4126, 12.5543],
    "Marburg": [50.8021, 8.7712],
    "Castrop-Rauxel": [51.5549, 7.3104],
    "Bocholt": [51.8393, 6.6156],
    "Aschaffenburg": [49.9757, 9.1525],
    "Bayreuth": [49.9456, 11.5713],
    "Landshut": [48.5374, 12.1521],
    "Lüdenscheid": [51.2195, 7.6279],
    "Lippstadt": [51.6736, 8.3441],
    "Kempten (Allgäu)": [47.7267, 10.3152],
    "Aalen": [48.8368, 10.0930],
    "Herford": [52.1132, 8.6811],
    "Neuwied": [50.4307, 7.4616],
    "Dinslaken": [51.5657, 6.7385],
    "Celle": [52.6249, 10.0806],
    "Kerpen, Kolpingstadt": [50.8730, 6.6958],
    "Grevenbroich": [51.0889, 6.5878],
    "Weimar": [50.9795, 11.3235],
    "Rüsselsheim am Main": [49.9938, 8.4135],
    "Plauen, Hochschulstadt": [50.4999, 12.1353],
    "Fulda": [50.5555, 9.6752],
    "Rosenheim": [47.8561, 12.1289],
    "Schwäbisch Gmünd": [48.8007, 9.7981],
    "Dormagen": [51.0966, 6.8314],
    "Offenburg": [48.4729, 7.9408],
    "Friedrichshafen": [47.6540, 9.4788],
    "Neu-Ulm, GKSt": [48.3930, 10.0133],
    "Hürth": [50.8678, 6.8607],
    "Bergheim": [50.9572, 6.6453],
    "Sindelfingen": [48.7111, 9.0011],
    "Herten": [51.5961, 7.1352],
    "Wesel": [51.6603, 6.6168],
    "Neubrandenburg, Vier-Tore-Stadt": [53.5560, 13.2609],
    "Euskirchen": [50.6601, 6.7878],
    "Langenfeld (Rheinland)": [51.1083, 6.9497],
    "Garbsen": [52.4220, 9.5965],
    "Göppingen": [48.7031, 9.6534],
    "Unna": [51.5368, 7.6884],
    "Hameln": [52.1042, 9.3560],
    "Stolberg (Rhld.), Kupferstadt": [50.7706, 6.2275],
    "Eschweiler": [50.8179, 6.2733],
    "Waiblingen": [48.8295, 9.3162],
    "Frankfurt (Oder)": [52.3471, 14.5506],
    "Meerbusch": [51.2638, 6.6880],
    "Nordhorn": [52.4296, 7.0665],
    "Baden-Baden": [48.7604, 8.2401],
    "Bad Homburg v. d. Höhe": [50.2274, 8.6183],
    "Sankt Augustin": [50.7733, 7.1875],
    "Lingen (Ems)": [52.5201, 7.3135],
    "Pulheim": [51.0013, 6.8037],
    "Greifswald, Universitäts- und Hansestadt": [54.0955, 13.3816],
    "Görlitz, Hochschulstadt": [51.1545, 14.9872],
    "Hilden": [51.1724, 6.9279],
    "Wetzlar": [50.5596, 8.5034],
    "Schweinfurt": [50.0491, 10.2348],
    "Bad Kreuznach": [49.8472, 7.8649],
    "Langenhagen": [52.4424, 9.7339],
    "Stralsund": [54.3098, 13.0820],
    "Bad Salzuflen": [52.0878, 8.7498],
    "Hattingen": [51.4007, 7.1857],
    "Passau": [48.5748, 13.4647],
    "Kleve": [51.7878, 6.1390],
    "Neustadt an der Weinstraße": [49.3519, 8.1395],
    "Ahlen": [51.7637, 7.8900],
    "Wolfenbüttel": [52.1638, 10.5350],
    "Frechen": [50.9117, 6.8125],
    "Menden (Sauerland)": [51.4368, 7.7940],
    "Ibbenbüren": [52.2768, 7.7190],
    "Böblingen": [48.6870, 9.0103],
    "Lörrach": [47.6149, 7.6635],
    "Elmshorn": [53.7545, 9.6542],
    "Gummersbach": [51.0269, 7.5641],
    "Peine": [52.3213, 10.2332],
    "Lahr/Schwarzwald": [48.3399, 7.8750],
    "Rastatt": [48.8574, 8.2041],
    "Ravensburg": [47.7826, 9.6134],
    "Bad Oeynhausen": [52.2022, 8.8013],
    "Heidenheim an der Brenz": [48.6768, 10.1544],
    "Gronau (Westf.)": [52.2121, 7.0288],
}


def get_coords(name: str, geocoded: dict) -> list | None:
    """Look up coordinates: geocoded cache first, then static fallback."""
    c = geocoded.get(name)
    if c:
        return c
    return COORDS_FALLBACK.get(name)


def build_map_data(df: pd.DataFrame, geocoded: dict) -> tuple[list, list]:
    found_df = df[df["name"].notna()].copy()

    # Group found Gremien by municipality
    found_by_gemeinde = {}
    for _, row in found_df.iterrows():
        g = row["gesucht_in"]
        if g not in found_by_gemeinde:
            found_by_gemeinde[g] = {"bundesland": row["gesucht_bundesland"], "gremien": []}
        found_by_gemeinde[g]["gremien"].append({
            "name": str(row.get("name") or ""),
            "typ": str(row.get("typ") or ""),
            "status": str(row.get("status") or ""),
            "mandat": str(row.get("klima_mandat") or "")[:200],
            "url": str(row.get("primaerquelle_url") or ""),
            "email": str(row.get("kontakt_email") or ""),
            "person": str(row.get("kontakt_person") or ""),
        })

    markers_found = []
    for gemeinde, info in found_by_gemeinde.items():
        c = get_coords(gemeinde, geocoded)
        if not c:
            print(f"  No coords: {gemeinde}")
            continue
        markers_found.append({
            "lat": c[0], "lon": c[1],
            "gemeinde": gemeinde,
            "bundesland": info["bundesland"],
            "gremien": info["gremien"],
        })

    markers_none = []
    seen = set(found_by_gemeinde.keys())
    for gemeinde in df["gesucht_in"].unique():
        if gemeinde in seen:
            continue
        c = get_coords(gemeinde, geocoded)
        if not c:
            continue
        row = df[df["gesucht_in"] == gemeinde].iloc[0]
        markers_none.append({
            "lat": c[0], "lon": c[1],
            "gemeinde": gemeinde,
            "bundesland": str(row.get("gesucht_bundesland") or ""),
        })

    return markers_found, markers_none


def generate_html(markers_found: list, markers_none: list, path: Path):
    found_json = json.dumps(markers_found, ensure_ascii=False)
    none_json = json.dumps(markers_none, ensure_ascii=False)
    n_found = len(markers_found)
    n_none = len(markers_none)
    total = n_found + n_none

    html = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<title>Klimaräte in Deutschland</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css"/>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
  #map {{ height: 100vh; width: 100%; }}
  #controls {{
    position: absolute; top: 10px; right: 10px; z-index: 1000;
    background: white; padding: 14px 16px; border-radius: 10px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.2); min-width: 210px;
  }}
  #controls h3 {{ font-size: 14px; font-weight: 700; color: #2d5016; margin-bottom: 10px; }}
  .stat {{ font-size: 13px; margin-bottom: 3px; color: #555; }}
  .stat strong {{ color: #2d5016; font-size: 15px; }}
  .legend {{ margin-top: 12px; border-top: 1px solid #eee; padding-top: 10px; }}
  .legend-item {{ display: flex; align-items: center; gap: 8px; font-size: 12px; margin-bottom: 5px; color: #444; }}
  .dot {{ width: 13px; height: 13px; border-radius: 50%; flex-shrink: 0; }}
  .dot-found {{ background: #2d8a4e; border: 2px solid #1a5c33; }}
  .dot-none {{ background: #bbb; border: 2px solid #999; }}
  .filter {{ margin-top: 10px; border-top: 1px solid #eee; padding-top: 10px; }}
  .filter label {{ display: flex; align-items: center; gap: 7px; font-size: 12px; margin-bottom: 5px; color: #444; cursor: pointer; }}
  #search-wrap {{
    position: absolute; top: 10px; left: 50px; z-index: 1000;
    background: white; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.2);
    display: flex; align-items: center;
  }}
  #search {{ border: none; outline: none; padding: 9px 14px; font-size: 13px; width: 220px; border-radius: 8px; }}
  .popup-title {{ font-weight: 700; font-size: 14px; color: #2d5016; }}
  .popup-bl {{ font-size: 11px; color: #888; margin-bottom: 8px; }}
  .popup-gremium {{ border-top: 1px solid #eee; margin-top: 7px; padding-top: 7px; }}
  .popup-gremium:first-of-type {{ border-top: none; margin-top: 0; padding-top: 0; }}
  .popup-name {{ font-weight: 600; font-size: 13px; }}
  .popup-typ {{ font-size: 11px; color: #777; margin-top: 1px; }}
  .popup-mandat {{ font-size: 12px; margin-top: 4px; color: #333; line-height: 1.4; }}
  .popup-meta {{ font-size: 11px; margin-top: 4px; }}
  .popup-meta a {{ color: #2d5016; text-decoration: none; }}
  .popup-meta a:hover {{ text-decoration: underline; }}
  .badge {{ display: inline-block; padding: 1px 7px; border-radius: 4px; font-size: 10px; font-weight: 600; margin-left: 4px; vertical-align: middle; }}
  .b-aktiv {{ background: #d4edda; color: #155724; }}
  .b-unklar {{ background: #fff3cd; color: #856404; }}
  .b-aufgeloest {{ background: #f8d7da; color: #721c24; }}
</style>
</head>
<body>
<div id="map"></div>
<div id="search-wrap">
  <input type="text" id="search" placeholder="🔍  Gemeinde suchen…" oninput="searchGemeinde(this.value)">
</div>
<div id="controls">
  <h3>🌿 Klimaräte in Deutschland</h3>
  <div class="stat">Gemeinden untersucht: <strong>{total}</strong></div>
  <div class="stat">Mit Klimagremium: <strong style="color:#2d8a4e">{n_found}</strong></div>
  <div class="stat">Ohne Klimagremium: <strong style="color:#999">{n_none}</strong></div>
  <div class="legend">
    <div class="legend-item"><div class="dot dot-found"></div>Klimagremium vorhanden</div>
    <div class="legend-item"><div class="dot dot-none"></div>Kein Gremium gefunden</div>
  </div>
  <div class="filter">
    <label><input type="checkbox" checked onchange="toggleLayer('found',this.checked)"> Mit Gremium anzeigen</label>
    <label><input type="checkbox" checked onchange="toggleLayer('none',this.checked)"> Ohne Gremium anzeigen</label>
  </div>
</div>
<script>
const map = L.map('map', {{zoomControl: true}}).setView([51.3, 10.4], 6);
L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
  attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  maxZoom: 18,
}}).addTo(map);

const dataFound = {found_json};
const dataNone  = {none_json};

function badge(s) {{
  const cls = {{'aktiv':'b-aktiv','unklar':'b-unklar','aufgelöst':'b-aufgeloest'}}[s] || 'b-unklar';
  return `<span class="badge ${{cls}}">${{s||'unklar'}}</span>`;
}}

function popupFound(m) {{
  let h = `<div class="popup-title">${{m.gemeinde}}</div><div class="popup-bl">${{m.bundesland}}</div>`;
  for (const g of m.gremien) {{
    h += `<div class="popup-gremium">
      <div class="popup-name">${{g.name}}${{badge(g.status)}}</div>
      <div class="popup-typ">${{g.typ}}</div>
      ${{g.mandat ? `<div class="popup-mandat">${{g.mandat}}</div>` : ''}}
      <div class="popup-meta">
        ${{g.url && g.url.startsWith('http') ? `<a href="${{g.url}}" target="_blank">🔗 Website</a>` : ''}}
        ${{g.email ? `&nbsp;· <a href="mailto:${{g.email}}">${{g.email}}</a>` : ''}}
        ${{g.person ? `<br>👤 ${{g.person}}` : ''}}
      </div>
    </div>`;
  }}
  return h;
}}

const foundLayer = L.layerGroup();
const noneLayer  = L.layerGroup();
const markerIndex = {{}};

for (const m of dataFound) {{
  const mk = L.circleMarker([m.lat, m.lon], {{
    radius: 9, color: '#1a5c33', weight: 1.5,
    fillColor: '#2d8a4e', fillOpacity: 0.85,
  }}).bindPopup(popupFound(m), {{maxWidth: 300}})
    .bindTooltip(m.gemeinde, {{direction:'top', offset:[0,-10], opacity:0.9}});
  foundLayer.addLayer(mk);
  markerIndex[m.gemeinde.toLowerCase()] = mk;
}}

for (const m of dataNone) {{
  const mk = L.circleMarker([m.lat, m.lon], {{
    radius: 5, color: '#999', weight: 1,
    fillColor: '#ccc', fillOpacity: 0.55,
  }}).bindPopup(`<div class="popup-title">${{m.gemeinde}}</div><div class="popup-bl">${{m.bundesland}}</div><div style="font-size:12px;color:#888;margin-top:4px">Kein Klimagremium gefunden</div>`, {{maxWidth:200}})
    .bindTooltip(m.gemeinde, {{direction:'top', offset:[0,-7], opacity:0.9}});
  noneLayer.addLayer(mk);
  markerIndex[m.gemeinde.toLowerCase()] = mk;
}}

foundLayer.addTo(map);
noneLayer.addTo(map);

function toggleLayer(which, show) {{
  const layer = which === 'found' ? foundLayer : noneLayer;
  show ? layer.addTo(map) : map.removeLayer(layer);
}}

function searchGemeinde(val) {{
  if (!val || val.length < 2) return;
  const q = val.toLowerCase();
  for (const [name, mk] of Object.entries(markerIndex)) {{
    if (name.includes(q)) {{
      map.setView(mk.getLatLng(), 12, {{animate: true}});
      mk.openPopup();
      return;
    }}
  }}
}}
</script>
</body>
</html>"""

    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Saved: {path}")


def main():
    df = pd.read_csv(RESULTS_DIR / "ergebnisse.csv")
    gemeinden = df["gesucht_in"].unique().tolist()
    geocoded = geocode_gemeinden(gemeinden)
    markers_found, markers_none = build_map_data(df, geocoded)
    print(f"Markers: {len(markers_found)} with Gremium, {len(markers_none)} without")
    generate_html(markers_found, markers_none, RESULTS_DIR / "karte.html")


if __name__ == "__main__":
    main()
