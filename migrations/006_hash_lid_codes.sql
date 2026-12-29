-- Hashed lid codes are longer than the old plain codes.
ALTER TABLE public.bottles ALTER COLUMN code TYPE VARCHAR(255);
