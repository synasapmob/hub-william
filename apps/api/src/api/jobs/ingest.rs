//! What the crawler sends: the jobs a run read, source by source, and how each source
//! went. Every `/internal/jobs/*` route is the crawler's alone, as `/internal/telegram/*`
//! is the bot's: whatever is wrong with the key the answer is the same `403`.

use std::collections::HashSet;

use axum::{Json, extract::State, http::HeaderMap};
use chrono::{Days, NaiveDate, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{Postgres, Transaction};

use crate::{
    api::access::{Permission, identify},
    core::{ApiError, AppState},
};

use super::{clean, database_error};

/// The most a request may carry: a full run of every source is a few thousand jobs.
pub(super) const MAX_BODY_BYTES: usize = 8 * 1024 * 1024;
const MAX_RUNS: usize = 20;
const MAX_JOBS: usize = 10_000;
const MAX_URL_CHARS: usize = 2048;
/// A group is at most this long, so it is always a value the location filter accepts.
pub(super) const MAX_PLACE_CHARS: usize = 80;
/// A job is in at most this many groups.
const MAX_PLACES: usize = 12;

#[derive(Debug, Deserialize)]
pub(crate) struct IngestRequest {
    runs: Vec<IngestRun>,
}

/// One source's run: how it went and the jobs it read, which are none when it was blocked.
#[derive(Debug, Deserialize)]
struct IngestRun {
    source: String,
    status: String,
    #[serde(default)]
    message: String,
    #[serde(default)]
    pages: i64,
    #[serde(default)]
    jobs: Vec<IngestJob>,
}

#[derive(Debug, Default, Deserialize)]
struct IngestJob {
    #[serde(default)]
    title: String,
    #[serde(default)]
    url: String,
    #[serde(default)]
    company: String,
    /// The place as the page shows it (`HN`, `Austin or Chicago, United States`).
    #[serde(default)]
    location: String,
    /// The groups of that place the crawler worked out: `United States`, `HN`, `Europe`, `Other`...
    #[serde(default)]
    places: Vec<String>,
    #[serde(default)]
    work_model: String,
    #[serde(default)]
    salary: String,
    #[serde(default)]
    salary_level: String,
    salary_amount: Option<f64>,
    #[serde(default)]
    experience: String,
    experience_years: Option<f64>,
    #[serde(default)]
    role: String,
    posted_on: Option<NaiveDate>,
}

#[derive(Debug, PartialEq, Serialize)]
pub(crate) struct IngestSummary {
    pub sources: usize,
    /// Jobs added or updated.
    pub written: usize,
    /// Jobs left out: no title, no `https` address, or the same job twice in one run.
    pub skipped: usize,
}

#[derive(Debug, PartialEq)]
pub(super) struct NormalizedRun {
    pub source: String,
    pub status: String,
    pub message: String,
    pub pages: i32,
    pub jobs: Vec<NormalizedJob>,
}

#[derive(Debug, PartialEq)]
pub(super) struct NormalizedJob {
    pub url: String,
    pub title: String,
    pub role: String,
    pub company: String,
    pub location: String,
    /// The location groups, for the location filter.
    pub places: Vec<String>,
    pub work_model: String,
    pub salary: String,
    pub salary_level: String,
    pub salary_amount: Option<f64>,
    pub experience: String,
    pub experience_years: Option<f64>,
    pub posted_on: Option<NaiveDate>,
}

/// Every `/internal/jobs/*` route is the crawler's alone.
fn authorize_crawler(state: &AppState, headers: &HeaderMap) -> Result<(), ApiError> {
    identify(&state.config, headers)
        .ok_or(ApiError::Forbidden)?
        .require(Permission::JobsWrite)
}

/// Store what a run read. A job already known is updated and counted as seen now, so the
/// list keeps it; a source that was blocked sends no jobs and only its status.
pub(crate) async fn ingest_jobs(
    State(state): State<AppState>,
    headers: HeaderMap,
    Json(request): Json<IngestRequest>,
) -> Result<Json<IngestSummary>, ApiError> {
    authorize_crawler(&state, &headers)?;
    let (runs, skipped) = normalize(request, Utc::now().date_naive())?;

    let mut database = state.pool.begin().await.map_err(database_error)?;
    let mut written = 0;
    for run in &runs {
        store_run(&mut database, run)
            .await
            .map_err(database_error)?;
        written += run.jobs.len();
    }
    database.commit().await.map_err(database_error)?;

    Ok(Json(IngestSummary {
        sources: runs.len(),
        written,
        skipped,
    }))
}

/// The request made safe to store, and how many jobs it could not use. A request that is
/// itself wrong (no runs, too many, a source named twice) is refused whole, because the
/// crawler cannot fix a half-stored run.
pub(super) fn normalize(
    request: IngestRequest,
    today: NaiveDate,
) -> Result<(Vec<NormalizedRun>, usize), ApiError> {
    if request.runs.is_empty() || request.runs.len() > MAX_RUNS {
        return Err(ApiError::Validation(
            "A request carries between 1 and 20 runs.",
        ));
    }
    if request.runs.iter().map(|run| run.jobs.len()).sum::<usize>() > MAX_JOBS {
        return Err(ApiError::Validation(
            "A request carries at most 10000 jobs.",
        ));
    }

    let mut sources = HashSet::new();
    let mut skipped = 0;
    let mut runs = Vec::with_capacity(request.runs.len());
    for run in request.runs {
        if !is_word(&run.source, 32, |character| {
            character.is_ascii_lowercase() || character.is_ascii_digit()
        }) {
            return Err(ApiError::Validation(
                "A source is 1 to 32 lowercase letters and digits.",
            ));
        }
        if !is_word(&run.status, 16, |character| {
            character.is_ascii_lowercase() || character == '_'
        }) {
            return Err(ApiError::Validation(
                "A status is 1 to 16 lowercase letters and underscores.",
            ));
        }
        if !sources.insert(run.source.clone()) {
            return Err(ApiError::Validation("A source appears once per request."));
        }

        let mut seen = HashSet::new();
        let mut jobs = Vec::with_capacity(run.jobs.len());
        for job in run.jobs {
            match normalize_job(job, today) {
                Some(job) if seen.insert((job.url.clone(), job.title.clone())) => jobs.push(job),
                _ => skipped += 1,
            }
        }

        runs.push(NormalizedRun {
            source: run.source,
            status: run.status,
            message: clean(&run.message, 500),
            pages: run.pages.clamp(0, 100_000) as i32,
            jobs,
        });
    }

    Ok((runs, skipped))
}

fn normalize_job(job: IngestJob, today: NaiveDate) -> Option<NormalizedJob> {
    let title = clean(&job.title, 300);
    let url = job.url.trim().to_owned();
    if title.is_empty() || !is_https_address(&url) {
        return None;
    }

    Some(NormalizedJob {
        url,
        title,
        role: clean(&job.role, 64),
        company: clean(&job.company, 200),
        location: clean(&job.location, 120),
        places: normalize_places(job.places),
        work_model: clean(&job.work_model, 32),
        salary: clean(&job.salary, 120),
        salary_level: clean(&job.salary_level, 32),
        salary_amount: job.salary_amount,
        experience: clean(&job.experience, 32),
        experience_years: job.experience_years,
        posted_on: job.posted_on.filter(|day| plausible_day(*day, today)),
    })
}

/// The groups a job is in, cleaned, each once, none empty. The crawler groups the places, because it knows the sites;
/// the API only keeps what it is sent.
fn normalize_places(places: Vec<String>) -> Vec<String> {
    let mut kept: Vec<String> = Vec::new();
    for place in places {
        let place = clean(&place, MAX_PLACE_CHARS);
        if !place.is_empty() && !kept.contains(&place) {
            kept.push(place);
        }
    }
    kept.truncate(MAX_PLACES);

    kept
}

/// A posting date a site could have written: after the year 2000 and not past tomorrow,
/// so a mistake in one page cannot put a job at the top of every list for ever.
fn plausible_day(day: NaiveDate, today: NaiveDate) -> bool {
    NaiveDate::from_ymd_opt(2000, 1, 1).is_some_and(|earliest| day >= earliest)
        && today
            .checked_add_days(Days::new(1))
            .is_some_and(|latest| day <= latest)
}

fn is_https_address(url: &str) -> bool {
    url.len() > "https://".len()
        && url.len() <= MAX_URL_CHARS
        && url.starts_with("https://")
        && !url
            .chars()
            .any(|character| character.is_whitespace() || character.is_control())
}

fn is_word(text: &str, limit: usize, allowed: impl Fn(char) -> bool) -> bool {
    !text.is_empty() && text.len() <= limit && text.chars().all(allowed)
}

async fn store_run(
    database: &mut Transaction<'_, Postgres>,
    run: &NormalizedRun,
) -> Result<(), sqlx::Error> {
    if !run.jobs.is_empty() {
        let text = |read: fn(&NormalizedJob) -> &str| -> Vec<String> {
            run.jobs.iter().map(|job| read(job).to_owned()).collect()
        };
        sqlx::query(
            "INSERT INTO job_listings \
                 (url, title, source, role, company, location, work_model, salary, salary_level, \
                  salary_amount, experience, experience_years, posted_on, places) \
             SELECT t.url, t.title, t.source, t.role, t.company, t.location, t.work_model, t.salary, \
                 t.salary_level, t.salary_amount, t.experience, t.experience_years, t.posted_on, \
                 string_to_array(t.places, chr(31)) \
             FROM UNNEST($1::text[], $2::text[], $3::text[], $4::text[], $5::text[], \
                 $6::text[], $7::text[], $8::text[], $9::text[], $10::float8[], $11::text[], \
                 $12::float8[], $13::date[], $14::text[]) \
                 AS t(url, title, source, role, company, location, work_model, salary, salary_level, \
                      salary_amount, experience, experience_years, posted_on, places) \
             ON CONFLICT (url, title) DO UPDATE SET \
                 source = EXCLUDED.source, role = EXCLUDED.role, company = EXCLUDED.company, \
                 location = EXCLUDED.location, work_model = EXCLUDED.work_model, \
                 salary = EXCLUDED.salary, salary_level = EXCLUDED.salary_level, \
                 salary_amount = EXCLUDED.salary_amount, experience = EXCLUDED.experience, \
                 experience_years = EXCLUDED.experience_years, \
                 posted_on = COALESCE(EXCLUDED.posted_on, job_listings.posted_on), \
                 places = EXCLUDED.places, \
                 last_seen_at = NOW()",
        )
        .bind(text(|job| &job.url))
        .bind(text(|job| &job.title))
        .bind(vec![run.source.clone(); run.jobs.len()])
        .bind(text(|job| &job.role))
        .bind(text(|job| &job.company))
        .bind(text(|job| &job.location))
        .bind(text(|job| &job.work_model))
        .bind(text(|job| &job.salary))
        .bind(text(|job| &job.salary_level))
        .bind(
            run.jobs
                .iter()
                .map(|job| job.salary_amount)
                .collect::<Vec<_>>(),
        )
        .bind(text(|job| &job.experience))
        .bind(
            run.jobs
                .iter()
                .map(|job| job.experience_years)
                .collect::<Vec<_>>(),
        )
        .bind(run.jobs.iter().map(|job| job.posted_on).collect::<Vec<_>>())
        // Places go as one text each, joined by the unit separator that no place holds, and are
        // split back into an array by the statement: an array of arrays cannot be unnested row by row.
        .bind(
            run.jobs
                .iter()
                .map(|job| job.places.join("\u{1f}"))
                .collect::<Vec<_>>(),
        )
        .execute(&mut **database)
        .await?;
    }

    sqlx::query(
        "INSERT INTO job_source_runs (source, status, message, pages, jobs, ran_at, last_ok_at) \
         VALUES ($1, $2, $3, $4, $5, NOW(), CASE WHEN $2 = 'ok' THEN NOW() END) \
         ON CONFLICT (source) DO UPDATE SET \
             status = EXCLUDED.status, message = EXCLUDED.message, pages = EXCLUDED.pages, \
             jobs = EXCLUDED.jobs, ran_at = EXCLUDED.ran_at, \
             last_ok_at = COALESCE(EXCLUDED.last_ok_at, job_source_runs.last_ok_at)",
    )
    .bind(&run.source)
    .bind(&run.status)
    .bind(&run.message)
    .bind(run.pages)
    .bind(i32::try_from(run.jobs.len()).unwrap_or(i32::MAX))
    .execute(&mut **database)
    .await?;

    Ok(())
}
