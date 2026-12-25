"""
datasets.py - one class that knows how to fetch, clean and save the data from an API.
Subclasses change only the cleaning step (inheritance).
"""

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import requests

DATA_DIR = Path(__file__).parent.parent / "DATA"


@dataclass
class Dataset:
    """The settings for one API, plus what we do with them."""

    label: str
    table: str
    filename: str
    url: str
    keep: list
    must_have: list
    params: dict = field(default_factory=dict)
    records_key: str | None = None
    rename: dict = field(default_factory=dict)

    @property
    def path(self):
        return DATA_DIR / self.filename

    def fetch(self):
        """Ask the API. Returns the JSON reply, or None if something went wrong."""
        try:
            response = requests.get(self.url, params=self.params, timeout=30,
                                    headers={"User-Agent": "CST1510_CW2 student project"})
            response.raise_for_status()
            return response.json()
        except requests.RequestException as error:
            print("Could not get the data:", error)
            return None

    def clean(self, df):
        """Extra cleaning. The base class has none; subclasses override this."""
        return df

    def tidy(self, data):
        """Turn the JSON reply into a clean table."""
        records = data[self.records_key] if self.records_key else data
        df = pd.json_normalize(records, sep="_").rename(columns=self.rename)
        df = self.clean(df)[self.keep].replace("", None)
        df = df.dropna(subset=self.must_have)
        if pd.api.types.is_float_dtype(df["id"]):          # keep number ids as whole numbers
            df = df.astype({"id": "Int64"})
        return df

    def save(self, df):
        self.path.parent.mkdir(exist_ok=True)
        df.to_csv(self.path, index=False)
        print(f"Saved {len(df)} rows to {self.path}")

# this class splits out coordinates and depth, and makes the time readable
class EarthquakeDataset(Dataset):
    def clean(self, df):
        """Coordinates arrive as a list [longitude, latitude, depth]; time is in milliseconds."""
        coords = df["geometry_coordinates"]
        return df.assign(
            longitude=coords.str[0], latitude=coords.str[1], depth_km=coords.str[2],
            time=pd.to_datetime(df["time"], unit="ms").dt.strftime("%Y-%m-%d %H:%M:%S"),
        )

# this class takes each country's latitude and longitude for the interactive map
class CovidDataset(Dataset):
    def clean(self, df):
        """Each country's coordinates are inside countryInfo. Missing ones stay empty."""
        df = df.rename(columns={"countryInfo_lat": "latitude", "countryInfo_long": "longitude"})
        return df.reindex(columns=self.keep)

# this class keeps the first author and language, and handles missing fields
class BookDataset(Dataset):
    def fetch(self):
        """Search each subject in turn and label every book with it."""
        books = []
        for subject in ["fantasy", "history", "science", "cybersecurity", "coding", "non-fiction"]:
            self.params = {**self.params, "q": f"subject:{subject}"}
            data = super().fetch()
            if data is not None:
                for book in data["docs"]:
                    books.append({**book, "subject": subject})
        return {"docs": books} if books else None
    def clean(self, df):
        """Authors and languages arrive as lists: keep the first. A book may lack a field."""
        df = df.reindex(columns=self.keep)
        for column in ("author", "language"):
            df[column] = df[column].apply(lambda v: v[0] if isinstance(v, list) and v else None)
        return df.astype({"first_publish_year": "Int64"})


EARTHQUAKES = EarthquakeDataset(
    label="Earthquakes", table="records", filename="earthquakes.csv",
    url="https://earthquake.usgs.gov/fdsnws/event/1/query",
    params={"format": "geojson", "minmagnitude": 2.5, "limit": 500},
    records_key="features",
    rename={"properties_mag": "mag", "properties_place": "place", "properties_time": "time",
            "properties_magType": "mag_type", "properties_sig": "significance",
            "properties_tsunami": "tsunami"},
    keep=["id", "time", "place", "mag", "mag_type", "depth_km", "significance", "tsunami",
          "latitude", "longitude"],
    must_have=["mag"],
)

COVID = CovidDataset(
    label="COVID-19", table="covid", filename="covid.csv",
    url="https://disease.sh/v3/covid-19/countries",
    rename={"countryInfo__id": "id"},
    keep=["id", "country", "continent", "cases", "deaths", "recovered", "tests", "population", "active",
          "latitude", "longitude"],
    must_have=["cases", "continent"],
)

GITHUB = Dataset(
    label="GitHub repos", table="github", filename="github.csv",
    url="https://api.github.com/orgs/python/repos",
    params={"per_page": 100},
    keep=["id", "name", "language", "stargazers_count", "forks_count", "open_issues_count", "size",
          "created_at"],
    must_have=["language"],
)

OPEN_LIBRARY = BookDataset(
    label="Open Library", table="openlibrary", filename="openlibrary.csv",
    url="https://openlibrary.org/search.json",
    params={"q": "python", "limit": 100,
            "fields": "key,title,author_name,language,edition_count,first_publish_year"},
    records_key="docs",
    rename={"key": "id", "author_name": "author"},
    keep=["id", "subject", "title", "author", "language", "edition_count", "first_publish_year"],
    must_have=["title", "edition_count"],
)

ALL = [EARTHQUAKES, COVID, GITHUB, OPEN_LIBRARY]
