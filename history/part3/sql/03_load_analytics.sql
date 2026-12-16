-- LOAD AFTER 02_physical_extensions.sql. These are independent holdout predictions
-- linked to source system 6 (real NHTSA raw extract); never to fictitious VINs.
COPY lotlink_analytics.nhtsa_defect_predictions
(nhtsa_campaign_number, source_system_id, predicted_category, model_name, model_version, evaluation_partition, created_on)
FROM '/analytics/analytics_holdout_predictions.csv' WITH (FORMAT csv, HEADER true);

COPY lotlink_analytics.service_note_suggestions
(query_service_order_id,prior_service_order_id,similarity_score,model_version,created_on,review_status)
FROM '/analytics/analytics_service_suggestions.csv' WITH (FORMAT csv, HEADER true);
