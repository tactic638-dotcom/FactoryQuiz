CREATE TABLE IF NOT EXISTS adaptation_profiles (
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    topic varchar(160) NOT NULL,
    level integer NOT NULL,
    generation integer NOT NULL,
    answers jsonb NOT NULL,
    PRIMARY KEY (user_id, topic)
);
