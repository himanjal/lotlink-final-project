-- Generated from the Part IV ORM model. Run only on fresh v4 schema.

CREATE SCHEMA IF NOT EXISTS lotlink_v4;

CREATE TABLE lotlink_v4.dataset_versions (
	id SERIAL NOT NULL, 
	sha256 VARCHAR(64) NOT NULL, 
	path TEXT NOT NULL, 
	source_kind VARCHAR(30) NOT NULL, 
	received_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	row_count INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (sha256), 
	CHECK (row_count > 0)
);

CREATE TABLE lotlink_v4.model_versions (
	id SERIAL NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	path TEXT NOT NULL, 
	sha256 VARCHAR(64) NOT NULL, 
	train_ids TEXT NOT NULL, 
	metrics TEXT NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	CHECK (status IN ('ACTIVE','RETIRED','REJECTED'))
);

CREATE UNIQUE INDEX uq_v4_one_active_model ON lotlink_v4.model_versions (status) WHERE status = 'ACTIVE';

CREATE TABLE lotlink_v4.external_campaigns (
	id SERIAL NOT NULL, 
	dataset_id INTEGER NOT NULL, 
	campaign_no VARCHAR(30) NOT NULL, 
	published_on DATE NOT NULL, 
	defect TEXT NOT NULL, 
	consequence TEXT NOT NULL, 
	remedy TEXT NOT NULL, 
	source_labels TEXT NOT NULL, 
	authoritative_category VARCHAR(60), 
	safety_flags TEXT NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (dataset_id, campaign_no), 
	FOREIGN KEY(dataset_id) REFERENCES lotlink_v4.dataset_versions (id)
);

CREATE INDEX ix_v4_campaign_version ON lotlink_v4.external_campaigns (campaign_no, dataset_id);

CREATE TABLE lotlink_v4.pipeline_runs (
	id SERIAL NOT NULL, 
	path TEXT NOT NULL, 
	sha256 VARCHAR(64), 
	dataset_id INTEGER, 
	model_id INTEGER, 
	started_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	detail TEXT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(dataset_id) REFERENCES lotlink_v4.dataset_versions (id), 
	FOREIGN KEY(model_id) REFERENCES lotlink_v4.model_versions (id), 
	CHECK (status IN ('PUBLISHED','SKIPPED','FAILED'))
);

CREATE TABLE lotlink_v4.defect_predictions (
	id SERIAL NOT NULL, 
	campaign_id INTEGER NOT NULL, 
	model_id INTEGER NOT NULL, 
	category VARCHAR(60) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(campaign_id) REFERENCES lotlink_v4.external_campaigns (id), 
	UNIQUE (campaign_id, model_id), 
	FOREIGN KEY(model_id) REFERENCES lotlink_v4.model_versions (id)
);

CREATE TABLE lotlink_v4.external_applicability (
	id SERIAL NOT NULL, 
	campaign_id INTEGER NOT NULL, 
	make_key VARCHAR(80) NOT NULL, 
	model_key VARCHAR(100) NOT NULL, 
	model_year INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (campaign_id, make_key, model_key, model_year), 
	FOREIGN KEY(campaign_id) REFERENCES lotlink_v4.external_campaigns (id)
);

CREATE INDEX ix_v4_applicability_ymm ON lotlink_v4.external_applicability (make_key, model_key, model_year);

CREATE TABLE lotlink_v4.workflow_requests (
	id SERIAL NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	vehicle_id INTEGER NOT NULL, 
	customer_id INTEGER, 
	service_order_id INTEGER, 
	inventory_id INTEGER, 
	trade_vehicle_id INTEGER, 
	sale_id INTEGER, 
	dealership_id INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	state VARCHAR(20) NOT NULL, 
	route TEXT NOT NULL, 
	request_note TEXT NOT NULL, 
	appraisal NUMERIC(12, 2), 
	sale_price NUMERIC(12, 2), 
	credit NUMERIC(12, 2), 
	model_id INTEGER, 
	PRIMARY KEY (id), 
	UNIQUE (service_order_id), 
	UNIQUE (sale_id), 
	FOREIGN KEY(model_id) REFERENCES lotlink_v4.model_versions (id), 
	FOREIGN KEY(service_order_id) REFERENCES lotlink.service_orders (service_order_id), 
	FOREIGN KEY(sale_id) REFERENCES lotlink.sales (sale_id), 
	FOREIGN KEY(vehicle_id) REFERENCES lotlink.vehicles (vehicle_id), 
	CHECK (state IN ('PENDING','REVIEWED','DEFERRED','COMPLETED')), 
	FOREIGN KEY(inventory_id) REFERENCES lotlink.inventory_records (inventory_id), 
	CHECK ((kind='SERVICE' AND service_order_id IS NOT NULL AND inventory_id IS NULL AND trade_vehicle_id IS NULL) OR (kind='SAFETY' AND service_order_id IS NULL AND inventory_id IS NULL AND trade_vehicle_id IS NULL) OR (kind='TRADE_IN' AND service_order_id IS NULL AND inventory_id IS NOT NULL AND trade_vehicle_id IS NOT NULL AND customer_id IS NOT NULL AND appraisal IS NOT NULL AND sale_price IS NOT NULL AND credit IS NOT NULL)), 
	CHECK (kind IN ('SERVICE','SAFETY','TRADE_IN')), 
	CHECK (credit IS NULL OR (credit >= 0 AND credit <= appraisal AND credit <= sale_price)), 
	FOREIGN KEY(dealership_id) REFERENCES lotlink.dealerships (dealership_id), 
	FOREIGN KEY(customer_id) REFERENCES lotlink.customers (customer_id), 
	FOREIGN KEY(trade_vehicle_id) REFERENCES lotlink.vehicles (vehicle_id)
);

CREATE INDEX ix_v4_workflow_state_kind ON lotlink_v4.workflow_requests (state, kind);

CREATE TABLE lotlink_v4.decision_feedback (
	id SERIAL NOT NULL, 
	request_id INTEGER NOT NULL, 
	usefulness_score INTEGER NOT NULL, 
	suitability VARCHAR(10) NOT NULL, 
	influenced BOOLEAN NOT NULL, 
	notes TEXT NOT NULL, 
	rated_by VARCHAR(80) NOT NULL, 
	rated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	outcome VARCHAR(16), 
	outcome_basis TEXT, 
	assessed_by VARCHAR(80), 
	assessed_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (request_id), 
	CHECK (length(trim(rated_by)) > 0), 
	CHECK ((outcome IS NULL AND outcome_basis IS NULL AND assessed_by IS NULL AND assessed_at IS NULL)
    OR (outcome IS NOT NULL AND outcome IN ('SUPPORTED','UNSUPPORTED')
    AND assessed_at IS NOT NULL AND assessed_at >= rated_at
    AND assessed_by IS NOT NULL AND length(trim(assessed_by)) > 0
    AND outcome_basis IS NOT NULL AND length(trim(outcome_basis)) > 0)), 
	CHECK (suitability IN ('YES','PARTLY','NO')), 
	FOREIGN KEY(request_id) REFERENCES lotlink_v4.workflow_requests (id), 
	CHECK (usefulness_score BETWEEN 1 AND 5)
);

CREATE TABLE lotlink_v4.note_suggestions (
	id SERIAL NOT NULL, 
	request_id INTEGER NOT NULL, 
	prior_service_id INTEGER NOT NULL, 
	prior_document_id INTEGER NOT NULL, 
	similarity NUMERIC(9, 6) NOT NULL, 
	model_hash VARCHAR(64) NOT NULL, 
	review_status VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (review_status IN ('PENDING','REVIEWED_RELEVANT','REVIEWED_IRRELEVANT')), 
	FOREIGN KEY(request_id) REFERENCES lotlink_v4.workflow_requests (id), 
	UNIQUE (request_id, prior_document_id), 
	CHECK (similarity BETWEEN 0 AND 1), 
	FOREIGN KEY(prior_service_id) REFERENCES lotlink.service_orders (service_order_id), 
	FOREIGN KEY(prior_document_id) REFERENCES lotlink.documents (document_id)
);

CREATE TABLE lotlink_v4.review_evidence (
	id SERIAL NOT NULL, 
	request_id INTEGER NOT NULL, 
	campaign_id INTEGER NOT NULL, 
	prediction_id INTEGER NOT NULL, 
	screened_vehicle_id INTEGER NOT NULL, 
	route_category VARCHAR(60) NOT NULL, 
	route_basis VARCHAR(30) NOT NULL, 
	reviewed_category VARCHAR(60), 
	review_note TEXT, 
	PRIMARY KEY (id), 
	UNIQUE (request_id, campaign_id, screened_vehicle_id), 
	FOREIGN KEY(request_id) REFERENCES lotlink_v4.workflow_requests (id), 
	FOREIGN KEY(prediction_id) REFERENCES lotlink_v4.defect_predictions (id), 
	CHECK (route_basis IN ('AUTHORITATIVE_LABEL','ML_TEXT_ONLY','AMBIGUOUS_SOURCE_LABEL')), 
	FOREIGN KEY(campaign_id) REFERENCES lotlink_v4.external_campaigns (id), 
	FOREIGN KEY(screened_vehicle_id) REFERENCES lotlink.vehicles (vehicle_id)
);

CREATE TABLE lotlink_v4.workflow_events (
	id SERIAL NOT NULL, 
	request_id INTEGER NOT NULL, 
	actor VARCHAR(80) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	from_state VARCHAR(20), 
	to_state VARCHAR(20) NOT NULL, 
	at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	detail TEXT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(request_id) REFERENCES lotlink_v4.workflow_requests (id), 
	CHECK (role IN ('ADVISOR','SALES','TECHNICIAN','MANAGER'))
);

CREATE INDEX ix_v4_events_request ON lotlink_v4.workflow_events (request_id, id);

CREATE INDEX ix_v4_manager_date ON lotlink_v4.workflow_events (role, at, request_id);

CREATE TABLE lotlink_v4.corrective_actions (
	id SERIAL NOT NULL, 
	request_id INTEGER NOT NULL, 
	category VARCHAR(20) NOT NULL, 
	owner VARCHAR(80) NOT NULL, 
	plan TEXT NOT NULL, 
	opened_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	resolution TEXT, 
	closed_by VARCHAR(80), 
	closed_at TIMESTAMP WITHOUT TIME ZONE, 
	impact VARCHAR(20), 
	basis TEXT, 
	checked_by VARCHAR(80), 
	checked_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (request_id), 
	FOREIGN KEY(request_id) REFERENCES lotlink_v4.decision_feedback (request_id), 
	CHECK ((closed_at IS NULL AND resolution IS NULL AND closed_by IS NULL) OR
        (closed_at>=opened_at AND closed_at IS NOT NULL AND resolution IS NOT NULL AND length(trim(resolution))>0
         AND closed_by IS NOT NULL AND length(trim(closed_by))>0)), 
	CHECK ((impact IS NULL AND basis IS NULL AND checked_by IS NULL AND checked_at IS NULL) OR
        (closed_at IS NOT NULL AND checked_at IS NOT NULL AND checked_at>=closed_at AND impact IS NOT NULL
         AND impact IN ('IMPROVED','UNCHANGED','WORSE','UNCLEAR') AND basis IS NOT NULL AND length(trim(basis))>0
         AND checked_by IS NOT NULL AND length(trim(checked_by))>0)), 
	CHECK (category IN ('MODEL','DATA','WORKFLOW') AND length(trim(owner))>0 AND length(trim(plan))>0)
);

CREATE TABLE lotlink_v4.decision_ratings (
	id SERIAL NOT NULL, 
	request_id INTEGER NOT NULL, 
	score INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (request_id), 
	CHECK (score BETWEEN 1 AND 5), 
	FOREIGN KEY(request_id) REFERENCES lotlink_v4.decision_feedback (request_id)
);
