-- The IT jobs the crawler collects (contributors/synasapmob/tools/job-crawler). A run sends
-- the jobs it can read every hour, so a job is told apart by its address and title (Topicus
-- points every job at one page, so the address alone is not enough) and a repeat updates
-- the row instead of adding one. `last_seen_at` says when a run last read the job: the API
-- lists a job only while a recent run has seen it, so a job that was taken down fades from
-- the list without anyone deleting it. Only what a list shows is kept, never a description.
CREATE TABLE job_listings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    url TEXT NOT NULL CHECK (url ~ '^https://' AND char_length(url) <= 2048),
    title VARCHAR(300) NOT NULL CHECK (title <> ''),
    source VARCHAR(32) NOT NULL CHECK (source ~ '^[a-z0-9]+$'),
    role VARCHAR(64) NOT NULL DEFAULT '',
    company VARCHAR(200) NOT NULL DEFAULT '',
    location VARCHAR(120) NOT NULL DEFAULT '',
    -- The places `location` names, one by one ("A or B, Country" is A, B and Country), for
    -- the location filter: a person picks a place, not a sentence.
    places TEXT[] NOT NULL DEFAULT '{}',
    work_model VARCHAR(32) NOT NULL DEFAULT '',
    salary VARCHAR(120) NOT NULL DEFAULT '',
    -- The band the sheet's filter shows ("10 - 20 triệu", "Cạnh tranh") and the number that
    -- sorts it, in millions of dong a month; words such as "negotiable" are negative so
    -- they sort apart from the amounts. NULL when the job shows no salary.
    salary_level VARCHAR(32) NOT NULL DEFAULT '',
    salary_amount DOUBLE PRECISION,
    experience VARCHAR(32) NOT NULL DEFAULT '',
    experience_years DOUBLE PRECISION,
    posted_on DATE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (url, title)
);

CREATE INDEX job_listings_last_seen_idx ON job_listings (last_seen_at DESC);
CREATE INDEX job_listings_source_idx ON job_listings (source);
CREATE INDEX job_listings_places_idx ON job_listings USING GIN (places);
CREATE INDEX job_listings_posted_idx ON job_listings (posted_on DESC NULLS LAST);

-- How the latest run of each source went, so the page can say a site was blocked and when
-- it was last read in full. `status` is the crawler's own word: ok, blocked, challenge,
-- empty, crashed, error, unreadable or not_found.
CREATE TABLE job_source_runs (
    source VARCHAR(32) PRIMARY KEY CHECK (source ~ '^[a-z0-9]+$'),
    status VARCHAR(16) NOT NULL CHECK (status ~ '^[a-z_]+$'),
    message VARCHAR(500) NOT NULL DEFAULT '',
    pages INTEGER NOT NULL DEFAULT 0,
    jobs INTEGER NOT NULL DEFAULT 0,
    ran_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_ok_at TIMESTAMPTZ
);
