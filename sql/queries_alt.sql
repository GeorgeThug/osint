-- Уникальные бюллетени
SELECT count(*) AS value FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026);

-- Пакетные (PU)
SELECT count(*) AS value FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026) AND kind='PU';

-- Веточные (BU)
SELECT count(*) AS value FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026) AND kind='BU';

-- Тип SA
SELECT count(*) AS value FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026) AND kind='SA';

-- Год в идентификаторе
SELECT id_year::text AS year, count(*) AS "Бюллетени" FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026) GROUP BY id_year ORDER BY id_year;

-- Редакция больше 1, доля
SELECT round(100.0*count(*) FILTER (WHERE revision>1)/nullif(count(*),0),2) AS value FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026);

-- Максимальный номер редакции
SELECT max(revision) AS value FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026);

-- Типы по годам
SELECT id_year::text AS year, count(*) FILTER (WHERE kind='PU') AS "PU", count(*) FILTER (WHERE kind='BU') AS "BU", count(*) FILTER (WHERE kind='SA') AS "SA" FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026) GROUP BY id_year ORDER BY id_year;

-- Распределение номеров редакций
SELECT CASE WHEN revision>=5 THEN '5+' ELSE revision::text END AS "Редакция", count(*) AS "Бюллетени" FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026) GROUP BY 1 ORDER BY 1;

-- Доля редакций > 1 по годам
SELECT id_year::text AS year, round(100.0*count(*) FILTER (WHERE revision>1)/nullif(count(*),0),2) AS "Доля" FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026) GROUP BY id_year ORDER BY id_year;

-- Примеры бюллетеней
SELECT full_id AS "ID", kind AS "Тип", id_year AS "Год", revision AS "Редакция" FROM alt_bulletins WHERE id_year IN (2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026) ORDER BY id_year DESC, serial DESC LIMIT 50;

-- Контроль качества полной выгрузки
SELECT processed_at, source, raw_count, exact_duplicates, extra_revisions, unique_count, sha256 FROM alt_collection_info;
