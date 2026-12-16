-- Idempotent development-only refresh of PART III analytics suggestions.
-- Does not delete, replace, or update any of the thirteen operational tables.
-- Needed if a teammate ran an older package before the six-pair enhancement.
BEGIN;
TRUNCATE TABLE lotlink_analytics.service_note_suggestions;
COPY lotlink_analytics.service_note_suggestions
(query_service_order_id,prior_service_order_id,similarity_score,model_version,created_on,review_status)
FROM '/analytics/analytics_service_suggestions.csv' WITH (FORMAT csv, HEADER true);
DO $$ BEGIN
  IF (SELECT count(*) FROM lotlink_analytics.service_note_suggestions) <> 6
  THEN RAISE EXCEPTION 'Expected 6 historical notes after refresh'; END IF;
END $$;
COMMIT;
