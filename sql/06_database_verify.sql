-- Part III read-only database verification plus rolled-back constraint probes.
-- Run after normal Docker initialization. ON_ERROR_STOP is passed by shell wrapper.
\echo '=== LOTLINK DATABASE VERIFICATION ==='
SELECT version() AS postgres_version;
SELECT count(*) AS operational_tables
FROM information_schema.tables WHERE table_schema='lotlink' AND table_type='BASE TABLE';
SELECT count(*) AS operational_attributes
FROM information_schema.columns WHERE table_schema='lotlink';
SELECT count(*) AS foreign_key_roles
FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace
WHERE n.nspname='lotlink' AND c.contype='f';
SELECT 'operational_total' AS category,
(SELECT count(*) FROM lotlink.dealerships)+
(SELECT count(*) FROM lotlink.source_systems)+
(SELECT count(*) FROM lotlink.customers)+
(SELECT count(*) FROM lotlink.customer_source_records)+
(SELECT count(*) FROM lotlink.vehicles)+
(SELECT count(*) FROM lotlink.inventory_records)+
(SELECT count(*) FROM lotlink.vehicle_transfers)+
(SELECT count(*) FROM lotlink.sales)+
(SELECT count(*) FROM lotlink.trade_ins)+
(SELECT count(*) FROM lotlink.service_orders)+
(SELECT count(*) FROM lotlink.documents)+
(SELECT count(*) FROM lotlink.recall_campaigns)+
(SELECT count(*) FROM lotlink.vehicle_recall_matches) AS records;
SELECT 'model_predictions' AS category,count(*) AS records FROM lotlink_analytics.nhtsa_defect_predictions
UNION ALL
SELECT 'service_note_suggestions',count(*) FROM lotlink_analytics.service_note_suggestions;
DO $$
DECLARE num_tables int; num_cols int; num_fks int; num_rows int; num_predictions int; num_suggestions int;
BEGIN
 SELECT COUNT(*) INTO num_tables FROM information_schema.tables WHERE table_schema='lotlink' AND table_type='BASE TABLE';
 SELECT COUNT(*) INTO num_cols FROM information_schema.columns WHERE table_schema='lotlink';
 SELECT COUNT(*) INTO num_fks FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace WHERE n.nspname='lotlink' AND c.contype='f';
 SELECT
 (SELECT count(*) FROM lotlink.dealerships)+(SELECT count(*) FROM lotlink.source_systems)+
 (SELECT count(*) FROM lotlink.customers)+(SELECT count(*) FROM lotlink.customer_source_records)+
 (SELECT count(*) FROM lotlink.vehicles)+(SELECT count(*) FROM lotlink.inventory_records)+
 (SELECT count(*) FROM lotlink.vehicle_transfers)+(SELECT count(*) FROM lotlink.sales)+
 (SELECT count(*) FROM lotlink.trade_ins)+(SELECT count(*) FROM lotlink.service_orders)+
 (SELECT count(*) FROM lotlink.documents)+(SELECT count(*) FROM lotlink.recall_campaigns)+
 (SELECT count(*) FROM lotlink.vehicle_recall_matches) INTO num_rows;
 SELECT count(*) INTO num_predictions FROM lotlink_analytics.nhtsa_defect_predictions;
 SELECT count(*) INTO num_suggestions FROM lotlink_analytics.service_note_suggestions;
 IF (num_tables,num_cols,num_fks,num_rows,num_predictions)!=(13,112,25,675,26) THEN
   RAISE EXCEPTION 'Database structure or data mismatch: tables %, cols %, FKs %, rows %, predictions %',num_tables,num_cols,num_fks,num_rows,num_predictions;
 END IF;
 IF num_suggestions!=6 THEN RAISE EXCEPTION 'Expected 6 traceable prior-note candidates, found %', num_suggestions; END IF;
 RAISE NOTICE 'PASS: 13 operational tables, 112 columns, 25 FKs, 675 rows, 26 SVM predictions and % note suggestion(s)',num_suggestions;
END $$;
-- Check that actual PostgreSQL constraints reject invalid input. DO blocks are atomic;
-- violating inserts are automatically rolled back using PL/pgSQL exception subtransactions.
DO $$
BEGIN
 BEGIN
   INSERT INTO lotlink.vehicles(vin,make,model,model_year,created_on)
   SELECT vin,make,model,model_year,created_on FROM lotlink.vehicles LIMIT 1;
   RAISE EXCEPTION 'FAIL: duplicate VIN was accepted';
 EXCEPTION WHEN unique_violation THEN RAISE NOTICE 'PASS: unique VIN constraint'; END;
 BEGIN
   INSERT INTO lotlink.inventory_records (vehicle_id,dealership_id,source_system_id,arrival_date,
      departure_date,inventory_status,acquisition_type,asking_price)
   SELECT vehicle_id,dealership_id,source_system_id,arrival_date,departure_date,
      inventory_status,acquisition_type,-1 FROM lotlink.inventory_records
   WHERE departure_date IS NOT NULL LIMIT 1;
   RAISE EXCEPTION 'FAIL: negative asking price was accepted';
 EXCEPTION WHEN check_violation THEN RAISE NOTICE 'PASS: asking-price CHECK constraint'; END;
 BEGIN
   INSERT INTO lotlink.inventory_records (vehicle_id,dealership_id,source_system_id,arrival_date,
      departure_date,inventory_status,acquisition_type,asking_price)
   SELECT vehicle_id,dealership_id,source_system_id,arrival_date,departure_date,
      inventory_status,acquisition_type,asking_price FROM lotlink.inventory_records
   WHERE departure_date IS NULL LIMIT 1;
   RAISE EXCEPTION 'FAIL: duplicate open inventory stay was accepted';
 EXCEPTION WHEN unique_violation THEN RAISE NOTICE 'PASS: one-open-stay partial unique index'; END;
 BEGIN
   INSERT INTO lotlink.documents (source_system_id,blob_path,file_name,mime_type,uploaded_at,sha256,is_synthetic)
   VALUES (1,'synthetic-invalid-test-only','test.txt','text/plain',CURRENT_TIMESTAMP,repeat('0',64),true);
   RAISE EXCEPTION 'FAIL: orphan document was accepted';
 EXCEPTION WHEN check_violation THEN RAISE NOTICE 'PASS: document-exactly-one-parent CHECK'; END;
END $$;
\echo '=== ALL DATABASE VERIFICATION CHECKS PASSED ==='

-- Validate the service-note output as a source-linked decision support product:
-- no other-vehicle comparisons, no future notes, every prior note has a source document.
DO $$
DECLARE invalid int; with_source int; cross_lot int;
BEGIN
 SELECT count(*) INTO invalid FROM lotlink_analytics.service_note_suggestions s
 JOIN lotlink.service_orders q ON q.service_order_id=s.query_service_order_id
 JOIN lotlink.service_orders p ON p.service_order_id=s.prior_service_order_id
 WHERE q.vehicle_id<>p.vehicle_id OR p.opened_on>=q.opened_on;
 IF invalid<>0 THEN RAISE EXCEPTION 'Invalid same-VIN/date service candidates: %',invalid; END IF;
 SELECT count(*) INTO with_source FROM lotlink_analytics.service_note_suggestions s
 WHERE EXISTS (SELECT 1 FROM lotlink.documents d WHERE d.service_order_id=s.prior_service_order_id AND d.mime_type='text/plain');
 IF with_source<>6 THEN RAISE EXCEPTION 'Expected six sourced note candidates, found %',with_source; END IF;
 SELECT count(*) INTO cross_lot FROM lotlink_analytics.service_note_suggestions s
 JOIN lotlink.service_orders q ON q.service_order_id=s.query_service_order_id
 JOIN lotlink.service_orders p ON p.service_order_id=s.prior_service_order_id
 WHERE q.dealership_id<>p.dealership_id;
 RAISE NOTICE 'PASS: six dated, same-vehicle document suggestions; % cross-location candidate links',cross_lot;
END $$;
