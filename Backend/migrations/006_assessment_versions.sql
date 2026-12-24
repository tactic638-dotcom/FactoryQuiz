CREATE TABLE IF NOT EXISTS assessment_versions (
    assessment_id uuid NOT NULL,
    kind varchar(4) NOT NULL,
    number integer NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    snapshot jsonb NOT NULL,
    PRIMARY KEY (assessment_id, kind, number)
);
ALTER TABLE assessment_results ADD COLUMN IF NOT EXISTS version_number integer;
