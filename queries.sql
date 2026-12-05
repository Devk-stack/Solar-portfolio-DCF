-- name: annual
SELECT project_id, weather_year, round(sum(mwh),0) AS mwh FROM read_csv_auto('{raw}') GROUP BY 1,2 ORDER BY 1,2;
-- name: yield_stats
WITH a AS (SELECT project_id, weather_year, sum(mwh) AS mwh FROM read_csv_auto('{raw}') GROUP BY 1,2)
SELECT project_id, round(median(mwh),0) AS p50_mwh, round(quantile_cont(mwh,0.10),0) AS p90_mwh, round(stddev(mwh)/avg(mwh),4) AS cv, round(min(mwh),0) AS worst_year_mwh FROM a GROUP BY 1 ORDER BY 1;
-- name: monthly_profile
SELECT project_id, month, round(avg(mwh_m),0) AS avg_mwh FROM (SELECT project_id, weather_year, month, sum(mwh) AS mwh_m FROM read_csv_auto('{raw}') GROUP BY 1,2,3) GROUP BY 1,2 ORDER BY 1,2;
-- name: monthly_by_year
SELECT project_id, weather_year, month, round(sum(mwh),0) AS mwh FROM read_csv_auto('{raw}') GROUP BY 1,2,3 ORDER BY 1,2,3;
-- name: hourly_shape
SELECT project_id, hour, round(avg(mwh),3) AS avg_mwh FROM read_csv_auto('{raw}') GROUP BY 1,2 ORDER BY 1,2;
