-- Scripts neste diretório são executados automaticamente pelo container
-- do PostgreSQL apenas na PRIMEIRA inicialização do volume de dados.
-- As tabelas da aplicação são criadas via Alembic (backend/alembic), não aqui.

-- Habilita a extensão PostGIS, usada para consultas geoespaciais mais
-- avançadas no futuro (a validação geográfica atual usa shapely em Python,
-- mas esta extensão fica disponível para evoluções do projeto).
CREATE EXTENSION IF NOT EXISTS postgis;
