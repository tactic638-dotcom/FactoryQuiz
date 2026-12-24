ALTER TABLE questions ADD COLUMN IF NOT EXISTS archived boolean NOT NULL DEFAULT false;
ALTER TABLE poll_questions ADD COLUMN IF NOT EXISTS archived boolean NOT NULL DEFAULT false;
