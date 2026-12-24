ALTER TABLE assessment_versions ADD COLUMN IF NOT EXISTS event_type varchar(32) NOT NULL DEFAULT 'legacy_snapshot';
ALTER TABLE assessment_versions ADD COLUMN IF NOT EXISTS actor_id uuid;
ALTER TABLE assessment_versions ADD COLUMN IF NOT EXISTS restored_from integer;
