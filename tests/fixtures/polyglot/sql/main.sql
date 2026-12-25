CREATE TABLE numbers (value INTEGER NOT NULL);
INSERT INTO numbers VALUES (40), (2);
SELECT 'fca sql ' || sum(value) FROM numbers;
