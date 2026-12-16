-- LotLink Part III: SQL directly aligned with original dealership use cases.
SET search_path TO lotlink, public;

-- Q1: A single VIN's historical events across the three dealerships.
-- Explicitly retain different event classes; file lookup is separate Q3.
WITH events AS (
  SELECT ir.vehicle_id, ir.arrival_date AS event_date, 'INVENTORY_ARRIVAL'::text AS event_type,
         ir.dealership_id, ir.inventory_id AS event_id, ir.inventory_status::text AS detail
    FROM lotlink.inventory_records ir
  UNION ALL
  SELECT vt.vehicle_id, vt.transfer_date, 'TRANSFER', vt.to_dealership_id, vt.transfer_id,
         ('from ' || vt.from_dealership_id || ' to ' || vt.to_dealership_id)
    FROM lotlink.vehicle_transfers vt
  UNION ALL
  SELECT ir.vehicle_id, s.sale_date, 'SALE', ir.dealership_id, s.sale_id, s.sale_status
    FROM lotlink.sales s JOIN lotlink.inventory_records ir ON ir.inventory_id=s.inventory_id
  UNION ALL
  SELECT so.vehicle_id, so.opened_on, 'SERVICE', so.dealership_id, so.service_order_id, so.concern_code
    FROM lotlink.service_orders so
)
SELECT e.event_date,e.event_type,d.dealership_name,e.event_id,e.detail
FROM events e JOIN lotlink.dealerships d USING(dealership_id)
WHERE e.vehicle_id=8 ORDER BY e.event_date,e.event_type;

-- Q2: Inventory aging from the verified frozen sample (not a live KPI).
SELECT dealership_name, COUNT(*) AS inventory_stays,
       ROUND(AVG(days_in_stay)::numeric,1) AS mean_days_in_stay,
       MAX(days_in_stay) AS max_days_in_stay
FROM lotlink.mv_inventory_stays_asof
GROUP BY dealership_id,dealership_name ORDER BY dealership_id;

-- Q3: The Brooklyn brake note linked through Document (service_order 1).
SELECT so.service_order_id, so.vehicle_id, so.opened_on, d.blob_path, d.mime_type, d.sha256
FROM lotlink.service_orders so JOIN lotlink.documents d USING(service_order_id)
WHERE so.service_order_id=1 ORDER BY d.document_id;

-- Q4: SQL baseline for recurring EXACT concern codes, not semantic ML matching.
SELECT later_so.service_order_id AS later_id, earlier_so.service_order_id AS earlier_id,
       later_so.vehicle_id, later_so.concern_code, earlier_so.opened_on AS earlier_date,
       later_so.opened_on AS later_date
FROM lotlink.service_orders later_so
JOIN lotlink.service_orders earlier_so ON earlier_so.vehicle_id=later_so.vehicle_id
    AND earlier_so.concern_code=later_so.concern_code AND earlier_so.opened_on<later_so.opened_on
WHERE later_so.vehicle_id=8 ORDER BY later_so.opened_on;

-- Q5: A hypothetical real recall classification record. DOES NOT imply VIN recall.
SELECT nhtsa_campaign_number,predicted_category,model_version,evaluation_partition
FROM lotlink_analytics.nhtsa_defect_predictions
ORDER BY nhtsa_campaign_number LIMIT 10;

-- Q6: model-suggested earlier technician notes, for manual review only.
SELECT s.query_service_order_id,s.prior_service_order_id,
       s.similarity_score,s.review_status,prior.opened_on AS prior_date,
       doc.blob_path AS prior_document_path
FROM lotlink_analytics.service_note_suggestions s
JOIN lotlink.service_orders prior ON prior.service_order_id=s.prior_service_order_id
LEFT JOIN lotlink.documents doc ON doc.service_order_id=prior.service_order_id
WHERE s.query_service_order_id=2
ORDER BY s.similarity_score DESC,prior.opened_on;

-- Q7: Actual joined decision-support case for ALL dated same-vehicle prior-note
-- candidates. A human reviews notes; similarity score is not diagnostic certainty.
SELECT newer.service_order_id AS query_order, old.service_order_id AS earlier_order,
       newer.vehicle_id, current_lot.dealership_name AS query_dealership,
       prior_lot.dealership_name AS prior_dealership,
       newer.opened_on AS query_date, old.opened_on AS earlier_date,
       old.concern_code AS earlier_structured_concern,
       sug.similarity_score, docs.blob_path AS earlier_note_blob,
       sug.review_status
FROM lotlink_analytics.service_note_suggestions sug
JOIN lotlink.service_orders newer ON newer.service_order_id=sug.query_service_order_id
JOIN lotlink.service_orders old ON old.service_order_id=sug.prior_service_order_id
JOIN lotlink.dealerships current_lot ON current_lot.dealership_id=newer.dealership_id
JOIN lotlink.dealerships prior_lot ON prior_lot.dealership_id=old.dealership_id
JOIN lotlink.documents docs ON docs.service_order_id=old.service_order_id AND docs.mime_type='text/plain'
WHERE newer.vehicle_id=old.vehicle_id AND old.opened_on<newer.opened_on
ORDER BY newer.service_order_id,sug.similarity_score DESC,old.opened_on;
