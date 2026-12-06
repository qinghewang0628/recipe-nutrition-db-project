\set ON_ERROR_STOP on
\getenv reader_password RECIPE_READER_PASSWORD
CREATE ROLE recipe_reader LOGIN PASSWORD :'reader_password';
GRANT CONNECT ON DATABASE recipe_person_c TO recipe_reader;
GRANT USAGE ON SCHEMA public TO recipe_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO recipe_reader;

