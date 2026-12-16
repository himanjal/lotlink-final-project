-- Additive upgrade for an existing Part IV PostgreSQL database. Back up before migration.
BEGIN;
CREATE TABLE IF NOT EXISTS lotlink_v4.decision_feedback (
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
	CHECK (suitability IN ('YES','PARTLY','NO')), 
	FOREIGN KEY(request_id) REFERENCES lotlink_v4.workflow_requests (id), 
	CHECK (length(trim(rated_by)) > 0), 
	CHECK (usefulness_score BETWEEN 1 AND 5), 
	CHECK ((outcome IS NULL AND outcome_basis IS NULL AND assessed_by IS NULL AND assessed_at IS NULL)
    OR (outcome IS NOT NULL AND outcome IN ('SUPPORTED','UNSUPPORTED')
    AND assessed_at IS NOT NULL AND assessed_at >= rated_at
    AND assessed_by IS NOT NULL AND length(trim(assessed_by)) > 0
    AND outcome_basis IS NOT NULL AND length(trim(outcome_basis)) > 0))
);
CREATE INDEX IF NOT EXISTS ix_v4_manager_date ON lotlink_v4.workflow_events (role, at, request_id);
COMMIT;
