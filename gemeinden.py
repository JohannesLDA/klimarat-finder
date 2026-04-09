"""Load and filter German municipalities."""
import pandas as pd
from pathlib import Path
from config import MIN_POPULATION

# Bundled CSV with municipalities >= MIN_POPULATION
# Format: gemeinde,bundesland,einwohner,typ (Stadt/Gemeinde/Kreis)
GEMEINDEN_FILE = Path(__file__).parent / "data" / "gemeinden.csv"


def load_gemeinden(min_pop: int | None = None) -> pd.DataFrame:
    """Load municipalities filtered by population."""
    pop = min_pop or MIN_POPULATION
    df = pd.read_csv(GEMEINDEN_FILE)
    df = df[df["einwohner"] >= pop].sort_values("einwohner", ascending=False)
    print(f"Loaded {len(df)} municipalities with >= {pop:,} inhabitants")
    return df.reset_index(drop=True)


def generate_gemeinden_csv():
    """
    Helper to generate the initial gemeinden.csv.
    Run this once with: python gemeinden.py

    Uses the Wikipedia list of German cities by population.
    You can also use the official Destatis Gemeindeverzeichnis.
    """
    # Placeholder: In practice, download from
    # https://www.destatis.de/DE/Themen/Laender-Regionen/Regionales/Gemeindeverzeichnis/_inhalt.html
    # or scrape from Wikipedia
    print("Please provide data/gemeinden.csv with columns: gemeinde,bundesland,einwohner,typ")
    print("You can download the official list from Destatis (Gemeindeverzeichnis)")
    print("or use the provided scrape_gemeinden.py script.")


if __name__ == "__main__":
    generate_gemeinden_csv()
