\# Movie Data Pipeline – Data Engineering Assignment



\## Overview

This project builds a data pipeline that:

\- Reads MovieLens `movies.csv` and `ratings.csv`

\- Enriches movie information using the OMDb API

\- Cleans, transforms, and loads the final data into MySQL

\- Runs analytical SQL queries to answer business questions



\## Tech Stack

\- Python 3

\- MySQL

\- pandas, SQLAlchemy, PyMySQL

\- requests

\- python-dotenv



\## Setup Instructions



\### 1. Create virtual environment

python -m venv venv

venv\\Scripts\\activate

pip install -r requirements.txt



\### 2. Setup MySQL database

CREATE DATABASE movies\_db;

Run `schema.sql` in MySQL Workbench.



\### 3. Environment variables

Create `.env`:

DB\_USER=root

DB\_PASSWORD=your\_password

DB\_HOST=localhost

DB\_PORT=3306

DB\_NAME=movies\_db

OMDB\_API\_KEY=your\_api\_key





\### 4. Run the pipeline

Download the “ml-latest-small” dataset from MovieLens and copy:

movies.csv

ratings.csv

into the project folder.

python etl.py





\## Repository Structure

etl.py

schema.sql

queries.sql

README.md

requirements.txt

movies.csv

ratings.csv



This will:



* Read movies.csv and ratings.csv
* Parse movie titles and extract release year
* Call OMDb for each movie to fetch extra fields:

&nbsp;  imdb\_id, director, box\_office, runtime\_minutes, language, country

* Normalize genres into a separate genres and movie\_genres tables
* Convert UNIX rating timestamps to DATETIME
* Perform a full refresh of the MySQL tables:

movies, genres, movie\_genres, users, ratings



The script is idempotent: each run truncates the tables first and then reloads them, so there are no duplicate rows.



6\. Run analytical queries



Open queries.sql in MySQL Workbench and execute it.



It answers:

Movie with the highest average rating

Top 5 genres by average rating

Director with the most movies (based on OMDb enrichment)

Average rating per release year



Data Model



The schema is a simple relational model:

movies:

movieId (PK)

title

release\_year

imdb\_id

director

box\_office

runtime\_minutes

language

country



genres:

genre\_id (PK)

name (unique)



movie\_genres:

movieId (FK → movies.movieId)

genre\_id (FK → genres.genre\_id)

Composite PK on (movieId, genre\_id)



users:

userId (PK)

ratings

userId (FK → users.userId)

movieId (FK → movies.movieId)



rating:

rating\_timestamp

Composite PK on (userId, movieId, rating\_timestamp)



Key design points:



* Genres are normalized into a separate table to handle the many-to-many relationship between movies and genres.
* Users are modeled as a separate table even though MovieLens ratings already contain userId, to match a more realistic OLTP schema.
* The ETL uses a full-refresh strategy (truncate + reload) to keep the pipeline idempotent and simple.



Error Handling and Data Quality



* If OMDb does not find a movie or returns an error, those enrichment fields are left as NULL; the record is still loaded.
* Box office and runtime are parsed from strings into numeric fields when possible; invalid values become NULL.
* Movie titles are parsed to extract release\_year from patterns like "Toy Story (1995)"; if the year cannot be parsed, it remains NULL.



Challenges: 

Handling special characters in DB password-

My password contained @, which breaks URL-based DB connection strings.

Solution: Used sqlalchemy.engine.URL.create() for safe credential handling.



Foreign key constraints during test runs-

When testing with only 500 movies, ratings referenced movies not in the subset.

Solution: Filtered ratings when testing. Full run uses all movies, so no issue.



OMDb not returning results for every title-

Some MovieLens titles don't match OMDb exactly.

Solution: Handled failures (store NULL values, never crash the pipeline).



Rate limiting during OMDb calls-

MovieLens dataset has 9700+ movies.

Solution: Added time.sleep(0.1) between calls to avoid API throttling.









