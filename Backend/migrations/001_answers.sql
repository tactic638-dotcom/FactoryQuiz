BEGIN;

CREATE TABLE IF NOT EXISTS answers (
    attempt_id uuid PRIMARY KEY REFERENCES assessment_attempts(id) ON DELETE CASCADE
);

LOCK TABLE assessment_attempts, attempt_answers IN SHARE ROW EXCLUSIVE MODE;

INSERT INTO answers (attempt_id)
SELECT id FROM assessment_attempts WHERE submitted_at IS NOT NULL
UNION
SELECT attempt_id FROM attempt_answers
ON CONFLICT (attempt_id) DO NOTHING;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'fk_attempt_answers_answers' AND conrelid = 'attempt_answers'::regclass
    ) THEN
        ALTER TABLE attempt_answers
        ADD CONSTRAINT fk_attempt_answers_answers FOREIGN KEY (attempt_id)
        REFERENCES answers(attempt_id) ON DELETE CASCADE;
    END IF;
END $$;

COMMIT;
