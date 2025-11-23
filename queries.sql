USE movies_db;

-- 1. Which movie has the highest average rating?
SELECT
    m.title,
    m.release_year,
    AVG(r.rating) AS avg_rating,
    COUNT(*) AS rating_count
FROM movies m
JOIN ratings r ON m.movieId = r.movieId
GROUP BY m.movieId, m.title, m.release_year
ORDER BY avg_rating DESC
LIMIT 1;

-- 2. What are the top 5 movie genres that have the highest average rating?
SELECT
    g.name AS genre,
    AVG(r.rating) AS avg_rating,
    COUNT(*) AS rating_count
FROM genres g
JOIN movie_genres mg ON g.genre_id = mg.genre_id
JOIN ratings r ON mg.movieId = r.movieId
GROUP BY g.genre_id, g.name
ORDER BY avg_rating DESC
LIMIT 5;

-- 3. Who is the director with the most movies in this dataset?
SELECT
    director,
    COUNT(*) AS movie_count
FROM movies
WHERE director IS NOT NULL AND director <> ''
GROUP BY director
ORDER BY movie_count DESC
LIMIT 1;

-- 4. What is the average rating of movies released each year?
SELECT
    m.release_year,
    AVG(r.rating) AS avg_rating,
    COUNT(*) AS rating_count
FROM movies m
JOIN ratings r ON m.movieId = r.movieId
WHERE m.release_year IS NOT NULL
GROUP BY m.release_year
ORDER BY m.release_year;

