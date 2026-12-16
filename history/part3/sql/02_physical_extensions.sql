-- LotLink Part III: physical-layer reporting and analytics extension.
-- Maintains all 13 Part II operational tables unchanged.
-- Intentional nonchoices: no partitioning or CLUSTER on 675 synthetic rows.
SET search_path TO lotlink, public;

-- Fixed as-of date (2026-11-15) matches the Part II sample snapshot.
-- Selective materialization: historical aggregate frequently requested by inventory managers.
CREATE MATERIALIZED VIEW IF NOT EXISTS lotlink.mv_inventory_stays_asof AS
SELECT ir.inventory_id, ir.vehicle_id, ir.dealership_id, d.dealership_name,
       ir.arrival_date, ir.departure_date, ir.inventory_status,
       GREATEST(0, COALESCE(ir.departure_date, DATE '2026-11-15') - ir.arrival_date) AS days_in_stay,
       DATE '2026-11-15' AS snapshot_date
FROM lotlink.inventory_records ir
JOIN lotlink.dealerships d ON d.dealership_id=ir.dealership_id;

CREATE UNIQUE INDEX IF NOT EXISTS ix_mv_inventory_id ON lotlink.mv_inventory_stays_asof (inventory_id);
CREATE INDEX IF NOT EXISTS ix_mv_dealer_days ON lotlink.mv_inventory_stays_asof (dealership_id, days_in_stay);
-- For the frozen synthetic snapshot, no refresh needed. For new source data,
-- refresh after ingestion and adapt the as-of date (view definition is snapshot-specific).

-- Do not mix real NHTSA text classifications with synthetic VIN-level recall checks.
CREATE SCHEMA IF NOT EXISTS lotlink_analytics;
CREATE TABLE IF NOT EXISTS lotlink_analytics.nhtsa_defect_predictions (
  nhtsa_campaign_number VARCHAR(20) PRIMARY KEY,
  source_system_id INTEGER NOT NULL REFERENCES lotlink.source_systems(source_system_id),
  predicted_category VARCHAR(60) NOT NULL,
  model_name VARCHAR(80) NOT NULL,
  model_version VARCHAR(80) NOT NULL,
  evaluation_partition VARCHAR(20) NOT NULL,
  created_on DATE NOT NULL,
  CONSTRAINT ck_nhtsa_eval_partition CHECK (evaluation_partition IN ('HOLDOUT','INFERENCE'))
);

-- Recommendations are suggestions for a human to review, not service diagnoses.
CREATE TABLE IF NOT EXISTS lotlink_analytics.service_note_suggestions (
  query_service_order_id INTEGER NOT NULL REFERENCES lotlink.service_orders(service_order_id),
  prior_service_order_id INTEGER NOT NULL REFERENCES lotlink.service_orders(service_order_id),
  similarity_score NUMERIC(6,5) NOT NULL CHECK (similarity_score BETWEEN 0 AND 1),
  model_version VARCHAR(80) NOT NULL,
  created_on DATE NOT NULL,
  review_status VARCHAR(20) NOT NULL CHECK (review_status IN ('PENDING','REVIEWED_RELEVANT','REVIEWED_IRRELEVANT')),
  PRIMARY KEY (query_service_order_id,prior_service_order_id,model_version),
  CONSTRAINT ck_distinct_service_orders CHECK (query_service_order_id <> prior_service_order_id)
);
-- Same vehicle and earlier opened_on must be checked in workflow/query logic.

-- Physical choices: existing ix_service_vehicle_open(vehicle_id, opened_on),
-- ix_inventory_dealership_arrival(dealership_id, arrival_date),
-- and ix_sales_customer_date(customer_id, sale_date) support use-case access paths.
-- No generic extra indexes on every column: they add write/maintenance cost.
