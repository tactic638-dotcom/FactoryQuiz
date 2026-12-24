CREATE TABLE IF NOT EXISTS assessment_results (
    attempt_id UUID PRIMARY KEY REFERENCES assessment_attempts(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    kind VARCHAR(4) NOT NULL,
    submitted_at TIMESTAMPTZ NOT NULL,
    answers JSONB NOT NULL
);
