import os
import time
from typing import Optional

import pandas as pd
import requests
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "movies_db")

OMDB_API_KEY = os.getenv("OMDB_API_KEY")

MOVIES_CSV_PATH = "movies.csv"
RATINGS_CSV_PATH = "ratings.csv"


def get_engine():
    """Create and return a SQLAlchemy engine with proper URL handling."""
    connection_url = URL.create(
        "mysql+pymysql",
        username=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=int(DB_PORT),
        database=DB_NAME,
    )
    return create_engine(connection_url)


def parse_title_and_year(title_raw: str):
    """
    MovieLens titles look like: "Toy Story (1995)".
    Returns (title, year or None).
    """
    if not isinstance(title_raw, str):
        return None, None
    title_raw = title_raw.strip()
    year: Optional[int] = None
    if title_raw.endswith(")") and "(" in title_raw:
        try:
            year_part = title_raw.split("(")[-1].rstrip(")")
            year = int(year_part)
            title = title_raw[: title_raw.rfind("(")].strip()
            return title, year
        except ValueError:
            pass
    return title_raw, year


def fetch_omdb_data(title: str, year: Optional[int] = None):
    """
    Fetch extra details from OMDb.
    If movie is not found or there is an error, return {}.
    """
    if not OMDB_API_KEY:
        # No key configured, skip enrichment
        return {}

    params = {"apikey": OMDB_API_KEY, "t": title}
    if year:
        params["y"] = str(year)

    try:
        resp = requests.get("http://www.omdbapi.com/", params=params, timeout=10)
        if resp.status_code != 200:
            return {}
        data = resp.json()
        if data.get("Response") != "True":
            return {}
        return data
    except requests.RequestException:
        return {}


def parse_box_office(value: Optional[str]):
    """
    OMDb BoxOffice string -> integer (e.g. "$100,000,000" -> 100000000).
    """
    if not value or not isinstance(value, str):
        return None
    digits = "".join(ch for ch in value if ch.isdigit())
    if not digits:
        return None
    try:
        return int(digits)
    except ValueError:
        return None


def parse_runtime(value: Optional[str]):
    """
    OMDb Runtime like "142 min" -> 142.
    """
    if not value or not isinstance(value, str):
        return None
    parts = value.split()
    for part in parts:
        if part.isdigit():
            return int(part)
    return None


def extract():
    """
    Extract step:
    - Read movies.csv and ratings.csv into pandas DataFrames.
    """
    print("Reading movies.csv and ratings.csv ...")
    movies = pd.read_csv(MOVIES_CSV_PATH)
    ratings = pd.read_csv(RATINGS_CSV_PATH)
    print(f"Loaded {len(movies)} movies and {len(ratings)} ratings.")
    return movies, ratings


def transform(movies_df: pd.DataFrame, ratings_df: pd.DataFrame):
    """
    Transform step:
    - Parse title + year
    - Call OMDb for each movie
    - Split genres into a separate movie_genres table
    - Convert ratings timestamp
    """

    # --- Parse title and year from MovieLens title ---
    print("Parsing title and release_year...")
    movies_df[["clean_title", "release_year"]] = movies_df["title"].apply(
        lambda t: pd.Series(parse_title_and_year(t))
    )

    # --- Fetch OMDb data per movie ---
    omdb_rows = []
    print(f"Fetching OMDb data for {len(movies_df)} movies...")
    for idx, row in movies_df.iterrows():
        title = row["clean_title"]
        year = row["release_year"]
        omdb = fetch_omdb_data(title, year)
        omdb_rows.append(
            {
                "movieId": row["movieId"],
                "imdb_id": omdb.get("imdbID"),
                "director": omdb.get("Director"),
                "box_office": parse_box_office(omdb.get("BoxOffice")),
                "runtime_minutes": parse_runtime(omdb.get("Runtime")),
                "language": omdb.get("Language"),
                "country": omdb.get("Country"),
            }
        )
        # Be nice to the free API (rate limiting)
        time.sleep(0.1)
        if idx and idx % 200 == 0:
            print(f"...processed {idx} movies")

    omdb_df = pd.DataFrame(omdb_rows)

    # --- Split genres into rows ---
    print("Splitting genres into separate rows...")
    movie_genres_rows = []
    for _, row in movies_df.iterrows():
        genres_str = row["genres"]
        if not isinstance(genres_str, str) or genres_str == "(no genres listed)":
            continue
        for g in genres_str.split("|"):
            movie_genres_rows.append({"movieId": row["movieId"], "genre_name": g})

    movie_genres_df = pd.DataFrame(movie_genres_rows)

    # --- Convert rating timestamps for ALL ratings ---
    print("Converting rating timestamps...")
    if "timestamp" in ratings_df.columns:
        ratings_df["rating_timestamp"] = pd.to_datetime(
            ratings_df["timestamp"], unit="s"
        )
    else:
        ratings_df["rating_timestamp"] = pd.NaT

    return movies_df, ratings_df, movie_genres_df, omdb_df


def load(movies_df, ratings_df, movie_genres_df, omdb_df):
    """
    Load step (idempotent full refresh):
    - Truncate tables
    - Insert movies, genres, movie_genres, users, ratings
    - Enrich movies table with OMDb columns
    """
    print("Connecting to database...")
    engine = get_engine()
    with engine.begin() as conn:
        print("Clearing existing data (full refresh)...")
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        conn.execute(text("TRUNCATE TABLE ratings;"))
        conn.execute(text("TRUNCATE TABLE movie_genres;"))
        conn.execute(text("TRUNCATE TABLE genres;"))
        conn.execute(text("TRUNCATE TABLE movies;"))
        conn.execute(text("TRUNCATE TABLE users;"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))

        # --- movies table ---
        print("Loading movies...")
        movies_to_insert = movies_df[["movieId", "clean_title", "release_year"]].rename(
            columns={"clean_title": "title"}
        )
        movies_to_insert.to_sql("movies", conn, if_exists="append", index=False)

        # --- genres table ---
        print("Loading genres...")
        unique_genres = movie_genres_df["genre_name"].dropna().drop_duplicates()
        genres_df = pd.DataFrame({"name": unique_genres}).reset_index(drop=True)
        genres_df.to_sql("genres", conn, if_exists="append", index=False)

        # After inserting, we need a lookup from name -> genre_id
        genres_lookup_df = pd.read_sql(text("SELECT genre_id, name FROM genres"), conn)
        genres_lookup = genres_lookup_df.set_index("name")["genre_id"].to_dict()

        # --- movie_genres table ---
        print("Loading movie_genres...")
        movie_genres_df["genre_id"] = movie_genres_df["genre_name"].map(genres_lookup)
        movie_genres_to_insert = movie_genres_df[["movieId", "genre_id"]].dropna()
        movie_genres_to_insert.to_sql(
            "movie_genres", conn, if_exists="append", index=False
        )

        # --- users table ---
        print("Loading users...")
        users_df = ratings_df[["userId"]].drop_duplicates()
        users_df.to_sql("users", conn, if_exists="append", index=False)

        # --- ratings table ---
        print("Loading ratings...")
        ratings_to_insert = ratings_df[
            ["userId", "movieId", "rating", "rating_timestamp"]
        ]
        ratings_to_insert.to_sql("ratings", conn, if_exists="append", index=False)

        # --- OMDb enrichment ---
        print("Applying OMDb enrichment to movies...")
        omdb_df.to_sql("omdb_temp", conn, if_exists="replace", index=False)

        conn.execute(
            text(
                """
            UPDATE movies m
            JOIN omdb_temp o ON o.movieId = m.movieId
            SET
                m.imdb_id = o.imdb_id,
                m.director = o.director,
                m.box_office = o.box_office,
                m.runtime_minutes = o.runtime_minutes,
                m.language = o.language,
                m.country = o.country;
        """
            )
        )
        conn.execute(text("DROP TABLE omdb_temp;"))

    print("Load completed.")


def main():
    print("Starting ETL...")
    movies_df, ratings_df = extract()
    print("Extracted CSVs.")
    movies_df, ratings_df, movie_genres_df, omdb_df = transform(movies_df, ratings_df)
    print("Transformed data.")
    load(movies_df, ratings_df, movie_genres_df, omdb_df)
    print("ETL completed successfully.")


if __name__ == "__main__":
    main()
