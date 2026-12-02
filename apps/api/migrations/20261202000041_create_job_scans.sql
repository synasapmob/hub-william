-- Scans of the job sources, one row each. A scan is one pass of the crawler over every source.
-- Two things ask for one: the hour (the crawler claims the current hour once, `slot`) and the
-- owner's "Scan" button (`manual`, `requested_by` is the owner's username). The crawler runs
-- every 5 minutes and claims a scan only when one is due and none is already running, so a click
-- shortly before the hour never makes two scans run at once.
--
-- `started_at` is NULL while a manual scan waits for the crawler; `finished_at` is NULL while it
-- waits or runs. A scan that never finished (the crawler died) and a request nobody picked up
-- are told apart from live ones by their age, in the API, and closed the next time the crawler asks.
CREATE TABLE job_scans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    kind VARCHAR(8) NOT NULL CHECK (kind IN ('manual', 'hourly')),
    requested_by VARCHAR(32),
    requested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    -- The hour an hourly scan belongs to, so that one hour is claimed once.
    slot TIMESTAMPTZ,
    -- How it ended: ok, failed, abandoned (the crawler never finished it) or expired (nobody picked it up).
    outcome VARCHAR(16) NOT NULL DEFAULT '' CHECK (outcome ~ '^[a-z]*$'),
    CHECK ((kind = 'hourly') = (slot IS NOT NULL))
);

CREATE UNIQUE INDEX job_scans_hourly_slot_idx ON job_scans (slot) WHERE kind = 'hourly';
CREATE INDEX job_scans_open_idx ON job_scans (requested_at DESC) WHERE finished_at IS NULL;
CREATE INDEX job_scans_manual_idx ON job_scans (requested_at DESC) WHERE kind = 'manual';
