-- A controlled PostgreSQL EXPLAIN benchmark. Must be run on real PostgreSQL.
-- 127 rows are too small for robust indexing speed claims; benchmark on
-- an isolated 127,000-row synthetic TEMPORARY expanded test relation.
\timing on
CREATE TEMP TABLE service_orders_benchmark AS
SELECT so.service_order_id + (g.n * 1000000) AS synthetic_id,
       so.vehicle_id, so.opened_on, so.service_status, so.concern_code
FROM lotlink.service_orders so CROSS JOIN generate_series(1,1000) AS g(n);
ANALYZE service_orders_benchmark;
\echo 'BEFORE: no index on expanded temporary benchmark'
EXPLAIN (ANALYZE, BUFFERS)
SELECT synthetic_id, opened_on, concern_code
FROM service_orders_benchmark WHERE vehicle_id=8
ORDER BY opened_on DESC LIMIT 20;
CREATE INDEX benchmark_vehicle_date ON service_orders_benchmark(vehicle_id,opened_on DESC);
ANALYZE service_orders_benchmark;
\echo 'AFTER: vehicle and date composite index on expanded temporary benchmark'
EXPLAIN (ANALYZE, BUFFERS)
SELECT synthetic_id, opened_on, concern_code
FROM service_orders_benchmark WHERE vehicle_id=8
ORDER BY opened_on DESC LIMIT 20;
-- Record planning/execution time from actual output, repeat to assess caching.
-- Do not report these synthetic stress results as performance on only 675 records.
