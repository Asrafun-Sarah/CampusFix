-- Student identity review workflow.
-- Existing users remain verified; only public registrations are explicitly pending.
-- No existing user or report records are deleted or deactivated.

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS verification_status VARCHAR(20)
    NOT NULL DEFAULT 'verified';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'users_verification_status_check'
          AND conrelid = 'users'::regclass
    ) THEN
        ALTER TABLE users
            ADD CONSTRAINT users_verification_status_check
            CHECK (verification_status IN ('pending', 'verified', 'rejected'));
    END IF;
END
$$;

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS reviewed_by BIGINT
    REFERENCES users(id) ON DELETE SET NULL;

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS verification_note TEXT;

CREATE INDEX IF NOT EXISTS idx_users_verification_status
    ON users (verification_status, created_at)
    WHERE verification_status = 'pending';
