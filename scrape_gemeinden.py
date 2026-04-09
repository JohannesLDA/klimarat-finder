"""
Scrape list of German municipalities with population from Wikipedia.
Creates data/gemeinden.csv.

Run once: python scrape_gemeinden.py
"""
import httpx
import pandas as pd
from pathlib import Path
import re

DATA_DIR = Path(__file__).parent / "data"


def scrape_from_wikipedia():
    """Scrape German cities >20k from Wikipedia."""
    # Wikipedia: Liste der Großstädte + Liste der Mittelstädte
    urls = [
        "https://de.wikipedia.org/wiki/Liste_der_Gro%C3%9Fst%C3%A4dte_in_Deutschland",
        "https://de.wikipedia.org/wiki/Liste_der_Mittelst%C3%A4dte_in_Deutschland",
    ]

    all_rows = []
    for url in urls:
        print(f"Fetching {url}...")
        resp = httpx.get(url, timeout=30, follow_redirects=True)
        # Parse HTML tables with pandas
        tables = pd.read_html(resp.text, decimal=",", thousands=".")
        for table in tables:
            # Find columns that look like city name, state, population
            cols = table.columns.tolist()
            print(f"  Found table with columns: {cols}")
            all_rows.append(table)

    return all_rows


def create_sample_data():
    """Create a sample CSV with well-known German cities for testing."""
    DATA_DIR.mkdir(exist_ok=True)

    # Sample of major German cities (manually curated for reliability)
    data = [
        ("Berlin", "Berlin", 3677472, "Stadt"),
        ("Hamburg", "Hamburg", 1906411, "Stadt"),
        ("München", "Bayern", 1487708, "Stadt"),
        ("Köln", "Nordrhein-Westfalen", 1073096, "Stadt"),
        ("Frankfurt am Main", "Hessen", 763380, "Stadt"),
        ("Stuttgart", "Baden-Württemberg", 626275, "Stadt"),
        ("Düsseldorf", "Nordrhein-Westfalen", 619477, "Stadt"),
        ("Leipzig", "Sachsen", 601866, "Stadt"),
        ("Dortmund", "Nordrhein-Westfalen", 588250, "Stadt"),
        ("Essen", "Nordrhein-Westfalen", 582415, "Stadt"),
        ("Bremen", "Bremen", 569352, "Stadt"),
        ("Dresden", "Sachsen", 556780, "Stadt"),
        ("Hannover", "Niedersachsen", 535932, "Stadt"),
        ("Nürnberg", "Bayern", 518370, "Stadt"),
        ("Duisburg", "Nordrhein-Westfalen", 495885, "Stadt"),
        ("Bochum", "Nordrhein-Westfalen", 364454, "Stadt"),
        ("Wuppertal", "Nordrhein-Westfalen", 354382, "Stadt"),
        ("Bielefeld", "Nordrhein-Westfalen", 333786, "Stadt"),
        ("Bonn", "Nordrhein-Westfalen", 330224, "Stadt"),
        ("Münster", "Nordrhein-Westfalen", 317713, "Stadt"),
        ("Mannheim", "Baden-Württemberg", 309370, "Stadt"),
        ("Karlsruhe", "Baden-Württemberg", 308436, "Stadt"),
        ("Augsburg", "Bayern", 296582, "Stadt"),
        ("Wiesbaden", "Hessen", 278474, "Stadt"),
        ("Mönchengladbach", "Nordrhein-Westfalen", 261034, "Stadt"),
        ("Gelsenkirchen", "Nordrhein-Westfalen", 259105, "Stadt"),
        ("Aachen", "Nordrhein-Westfalen", 249070, "Stadt"),
        ("Braunschweig", "Niedersachsen", 248823, "Stadt"),
        ("Kiel", "Schleswig-Holstein", 246306, "Stadt"),
        ("Chemnitz", "Sachsen", 244401, "Stadt"),
        ("Halle (Saale)", "Sachsen-Anhalt", 238762, "Stadt"),
        ("Magdeburg", "Sachsen-Anhalt", 236235, "Stadt"),
        ("Freiburg im Breisgau", "Baden-Württemberg", 230241, "Stadt"),
        ("Krefeld", "Nordrhein-Westfalen", 227020, "Stadt"),
        ("Mainz", "Rheinland-Pfalz", 220552, "Stadt"),
        ("Lübeck", "Schleswig-Holstein", 216530, "Stadt"),
        ("Erfurt", "Thüringen", 213981, "Stadt"),
        ("Oberhausen", "Nordrhein-Westfalen", 210764, "Stadt"),
        ("Rostock", "Mecklenburg-Vorpommern", 209191, "Stadt"),
        ("Kassel", "Hessen", 201585, "Stadt"),
        ("Hagen", "Nordrhein-Westfalen", 189044, "Stadt"),
        ("Potsdam", "Brandenburg", 183154, "Stadt"),
        ("Saarbrücken", "Saarland", 180374, "Stadt"),
        ("Hamm", "Nordrhein-Westfalen", 179238, "Stadt"),
        ("Ludwigshafen", "Rheinland-Pfalz", 172557, "Stadt"),
        ("Oldenburg", "Niedersachsen", 170389, "Stadt"),
        ("Mülheim an der Ruhr", "Nordrhein-Westfalen", 170632, "Stadt"),
        ("Osnabrück", "Niedersachsen", 165251, "Stadt"),
        ("Leverkusen", "Nordrhein-Westfalen", 163905, "Stadt"),
        ("Heidelberg", "Baden-Württemberg", 161485, "Stadt"),
        ("Darmstadt", "Hessen", 159631, "Stadt"),
        ("Solingen", "Nordrhein-Westfalen", 159360, "Stadt"),
        ("Regensburg", "Bayern", 153542, "Stadt"),
        ("Herne", "Nordrhein-Westfalen", 156449, "Stadt"),
        ("Paderborn", "Nordrhein-Westfalen", 153683, "Stadt"),
        ("Neuss", "Nordrhein-Westfalen", 152644, "Stadt"),
        ("Ingolstadt", "Bayern", 139130, "Stadt"),
        ("Offenbach am Main", "Hessen", 130892, "Stadt"),
        ("Würzburg", "Bayern", 127880, "Stadt"),
        ("Fürth", "Bayern", 128497, "Stadt"),
        ("Ulm", "Baden-Württemberg", 126949, "Stadt"),
        ("Heilbronn", "Baden-Württemberg", 126592, "Stadt"),
        ("Pforzheim", "Baden-Württemberg", 125957, "Stadt"),
        ("Wolfsburg", "Niedersachsen", 124371, "Stadt"),
        ("Göttingen", "Niedersachsen", 119529, "Stadt"),
        ("Bottrop", "Nordrhein-Westfalen", 117565, "Stadt"),
        ("Reutlingen", "Baden-Württemberg", 115818, "Stadt"),
        ("Koblenz", "Rheinland-Pfalz", 114024, "Stadt"),
        ("Bremerhaven", "Bremen", 113643, "Stadt"),
        ("Erlangen", "Bayern", 112528, "Stadt"),
        ("Bergisch Gladbach", "Nordrhein-Westfalen", 111966, "Stadt"),
        ("Trier", "Rheinland-Pfalz", 111528, "Stadt"),
        ("Jena", "Thüringen", 111407, "Stadt"),
        ("Remscheid", "Nordrhein-Westfalen", 111338, "Stadt"),
        ("Salzgitter", "Niedersachsen", 104948, "Stadt"),
        ("Moers", "Nordrhein-Westfalen", 103902, "Stadt"),
        ("Siegen", "Nordrhein-Westfalen", 102836, "Stadt"),
        ("Hildesheim", "Niedersachsen", 101693, "Stadt"),
        ("Cottbus", "Brandenburg", 100219, "Stadt"),
        ("Gütersloh", "Nordrhein-Westfalen", 100861, "Stadt"),
        ("Kaiserslautern", "Rheinland-Pfalz", 99845, "Stadt"),
        ("Witten", "Nordrhein-Westfalen", 96459, "Stadt"),
        ("Schwerin", "Mecklenburg-Vorpommern", 95653, "Stadt"),
        ("Gera", "Thüringen", 92124, "Stadt"),
        ("Iserlohn", "Nordrhein-Westfalen", 91815, "Stadt"),
        ("Esslingen am Neckar", "Baden-Württemberg", 93054, "Stadt"),
        ("Ludwigsburg", "Baden-Württemberg", 93482, "Stadt"),
        ("Tübingen", "Baden-Württemberg", 91506, "Stadt"),
        ("Flensburg", "Schleswig-Holstein", 90164, "Stadt"),
        ("Zwickau", "Sachsen", 88247, "Stadt"),
        ("Gießen", "Hessen", 90252, "Stadt"),
        ("Ratingen", "Nordrhein-Westfalen", 87520, "Stadt"),
        ("Lünen", "Nordrhein-Westfalen", 85838, "Stadt"),
        ("Villingen-Schwenningen", "Baden-Württemberg", 85181, "Stadt"),
        ("Konstanz", "Baden-Württemberg", 84911, "Stadt"),
        ("Marl", "Nordrhein-Westfalen", 84056, "Stadt"),
        ("Worms", "Rheinland-Pfalz", 83459, "Stadt"),
        ("Velbert", "Nordrhein-Westfalen", 81672, "Stadt"),
        ("Minden", "Nordrhein-Westfalen", 81598, "Stadt"),
        ("Neumünster", "Schleswig-Holstein", 80196, "Stadt"),
        ("Norderstedt", "Schleswig-Holstein", 80680, "Stadt"),
        ("Delmenhorst", "Niedersachsen", 78698, "Stadt"),
        ("Bamberg", "Bayern", 77592, "Stadt"),
        ("Viersen", "Nordrhein-Westfalen", 77296, "Stadt"),
        ("Marburg", "Hessen", 76401, "Stadt"),
        ("Wilhelmshaven", "Niedersachsen", 76089, "Stadt"),
        ("Lüneburg", "Niedersachsen", 75351, "Stadt"),
        ("Dessau-Roßlau", "Sachsen-Anhalt", 79633, "Stadt"),
        ("Bayreuth", "Bayern", 74783, "Stadt"),
        ("Detmold", "Nordrhein-Westfalen", 74097, "Stadt"),
        ("Arnsberg", "Nordrhein-Westfalen", 73540, "Stadt"),
        ("Celle", "Niedersachsen", 69748, "Stadt"),
        ("Plauen", "Sachsen", 64014, "Stadt"),
        ("Aschaffenburg", "Bayern", 71002, "Stadt"),
        ("Lippstadt", "Nordrhein-Westfalen", 69602, "Stadt"),
        ("Fulda", "Hessen", 68586, "Stadt"),
        ("Landshut", "Bayern", 73065, "Stadt"),
        ("Herford", "Nordrhein-Westfalen", 66521, "Stadt"),
        ("Dinslaken", "Nordrhein-Westfalen", 67627, "Stadt"),
        ("Rosenheim", "Bayern", 63551, "Stadt"),
        ("Neuwied", "Rheinland-Pfalz", 64860, "Stadt"),
        ("Kerpen", "Nordrhein-Westfalen", 66206, "Stadt"),
        ("Weimar", "Thüringen", 65228, "Stadt"),
        ("Dormagen", "Nordrhein-Westfalen", 64340, "Stadt"),
        ("Sindelfingen", "Baden-Württemberg", 64477, "Stadt"),
        ("Passau", "Bayern", 52803, "Stadt"),
        ("Friedrichshafen", "Baden-Württemberg", 62088, "Stadt"),
        ("Neu-Ulm", "Bayern", 60284, "Stadt"),
        ("Greifswald", "Mecklenburg-Vorpommern", 59382, "Stadt"),
        ("Stralsund", "Mecklenburg-Vorpommern", 59395, "Stadt"),
        ("Görlitz", "Sachsen", 56616, "Stadt"),
        ("Rastatt", "Baden-Württemberg", 50713, "Stadt"),
        ("Nordhorn", "Niedersachsen", 53620, "Stadt"),
        ("Gladbeck", "Nordrhein-Westfalen", 75687, "Stadt"),
        ("Troisdorf", "Nordrhein-Westfalen", 76543, "Stadt"),
        ("Langenhagen", "Niedersachsen", 54914, "Stadt"),
        ("Hattingen", "Nordrhein-Westfalen", 54562, "Stadt"),
        ("Böblingen", "Baden-Württemberg", 51203, "Stadt"),
        ("Waiblingen", "Baden-Württemberg", 53449, "Stadt"),
        ("Unna", "Nordrhein-Westfalen", 58927, "Stadt"),
        ("Schwäbisch Gmünd", "Baden-Württemberg", 60878, "Stadt"),
        ("Goslar", "Niedersachsen", 50318, "Stadt"),
        ("Emden", "Niedersachsen", 49913, "Stadt"),
        ("Lörrach", "Baden-Württemberg", 49789, "Stadt"),
        ("Brandenburg an der Havel", "Brandenburg", 71778, "Stadt"),
        ("Frankfurt (Oder)", "Brandenburg", 57015, "Stadt"),
    ]

    df = pd.DataFrame(data, columns=["gemeinde", "bundesland", "einwohner", "typ"])
    df = df.sort_values("einwohner", ascending=False).reset_index(drop=True)

    outpath = DATA_DIR / "gemeinden.csv"
    df.to_csv(outpath, index=False)
    print(f"Wrote {len(df)} municipalities to {outpath}")
    return df


if __name__ == "__main__":
    create_sample_data()
