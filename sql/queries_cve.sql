-- 1. Уникальные CVE (Stat). Фильтр существующего дашборда year.
SELECT COUNT(DISTINCT l.cve) AS value
FROM alt_cve_links l JOIN alt_cve_packages p USING (bulletin_id)
WHERE l.is_valid AND p.id_year IN (${year:csv});

-- 2. Высокая и критическая опасность (Stat).
SELECT COUNT(DISTINCT l.cve) AS value
FROM alt_cve_links l JOIN alt_cve_packages p USING (bulletin_id)
WHERE l.is_valid AND l.severity IN ('HIGH','CRITICAL')
AND p.id_year IN (${year:csv});

-- 3. Критичность уникальных CVE (Bar chart / Pie chart).
-- Если оценки отличаются, берём максимальную известную категорию.
WITH ranked AS (
    SELECT l.cve, MAX(CASE l.severity
        WHEN 'CRITICAL' THEN 4 WHEN 'HIGH' THEN 3
        WHEN 'MEDIUM' THEN 2 WHEN 'LOW' THEN 1 ELSE 0 END) AS rank
    FROM alt_cve_links l JOIN alt_cve_packages p USING (bulletin_id)
    WHERE l.is_valid AND p.id_year IN (${year:csv})
    GROUP BY l.cve
)
SELECT CASE rank WHEN 4 THEN 'Critical' WHEN 3 THEN 'High'
    WHEN 2 THEN 'Medium' WHEN 1 THEN 'Low' ELSE 'Unknown' END AS severity,
    COUNT(*) AS total
FROM ranked GROUP BY rank ORDER BY rank DESC;

-- 4. Топ 10 пакетов (Bar chart, horizontal).
SELECT p.package_name AS package, COUNT(DISTINCT l.cve) AS total
FROM alt_cve_links l JOIN alt_cve_packages p USING (bulletin_id)
WHERE l.is_valid AND p.id_year IN (${year:csv})
GROUP BY p.package_name ORDER BY total DESC, package LIMIT 10;

-- 5. Доля полученных PU с валидным CVE (Gauge, Percent 0-100).
SELECT ROUND(100.0 * COUNT(DISTINCT l.bulletin_id)
    / NULLIF(COUNT(DISTINCT p.bulletin_id),0),2) AS value
FROM alt_cve_packages p LEFT JOIN alt_cve_links l
    ON p.bulletin_id=l.bulletin_id AND l.is_valid
WHERE p.id_year IN (${year:csv});

-- 6. Уникальные CVE по году в ID бюллетеня (Bar chart).
SELECT p.id_year::text AS year, COUNT(DISTINCT l.cve) AS total
FROM alt_cve_packages p LEFT JOIN alt_cve_links l
    ON p.bulletin_id=l.bulletin_id AND l.is_valid
WHERE p.id_year IN (${year:csv})
GROUP BY p.id_year ORDER BY p.id_year;

-- 7. Полнота выгрузки PU (Stat, Percent 0-100).
SELECT ROUND(100.0 * COUNT(p.bulletin_id) / NULLIF(COUNT(*),0),2) AS value
FROM alt_bulletins b LEFT JOIN alt_cve_packages p ON b.base_id=p.bulletin_id
WHERE b.kind='PU' AND b.id_year IN (${year:csv});
