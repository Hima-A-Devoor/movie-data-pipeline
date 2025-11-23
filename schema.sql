USE movies_db;

DROP TABLE IF EXISTS ratings;
DROP TABLE IF EXISTS movie_genres;
DROP TABLE IF EXISTS genres;
DROP TABLE IF EXISTS movies;
DROP TABLE IF EXISTS users;

CREATE TABLE movies (
    movieId         INT PRIMARY KEY,
    title           VARCHAR(255) NOT NULL,
    release_year    INT,
    imdb_id         VARCHAR(20),
    director        VARCHAR(255),
    box_office      BIGINT,
    runtime_minutes INT,
    language        VARCHAR(255),
    country         VARCHAR(255)
);

CREATE TABLE genres (
    genre_id    INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE movie_genres (
    movieId     INT NOT NULL,
    genre_id    INT NOT NULL,
    PRIMARY KEY (movieId, genre_id),
    FOREIGN KEY (movieId) REFERENCES movies(movieId),
    FOREIGN KEY (genre_id) REFERENCES genres(genre_id)
);

CREATE TABLE users (
    userId  INT PRIMARY KEY
);

CREATE TABLE ratings (
    userId          INT NOT NULL,
    movieId         INT NOT NULL,
    rating          DECIMAL(2,1) NOT NULL,
    rating_timestamp DATETIME,
    PRIMARY KEY (userId, movieId, rating_timestamp),
    FOREIGN KEY (userId) REFERENCES users(userId),
    FOREIGN KEY (movieId) REFERENCES movies(movieId)
);
