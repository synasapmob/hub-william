//! The owner's "Import" button: jobs the owner collected on their own computer with the job
//! crawler tool (the `jobs.csv` or `jobs.json` of a run) go into the same table the hourly
//! crawler fills, so that the sources a server cannot read (ITviec, TopCV, Indeed, Startup.jobs, JobStreet)
//! reach the page too.
//!
//! A job is told apart by its address and title, as for the crawler, so importing a file twice,
//! or a job the crawler read as well, is one row that is refreshed and not a second row. A file
//! can hold less than a run (a spreadsheet has no salary number and no salary band), so an
//! import fills what the file has and keeps what the row already had.

use std::collections::{BTreeMap, HashSet};

use axum::{Json, extract::State};
use axum_extra::extract::CookieJar;
use chrono::{NaiveDate, Utc};
use serde::{Deserialize, Serialize};
use utoipa::ToSchema;

use crate::{
    api::auth::authenticated_username,
    core::{ApiError, AppState},
};

use super::{
    database_error,
    ingest::{IngestJob, MAX_JOBS, NormalizedJob, is_word, normalize_job, store_jobs},
};

/// The one account that may import jobs. The API checks it on every call, so hiding the button
/// in the page is only a courtesy.
const OWNER_USERNAME: &str = "synasapmob";

/// Only the owner: not signed in is `401`, anyone else `403`.
async fn require_owner(state: &AppState, jar: &CookieJar) -> Result<(), ApiError> {
    if authenticated_username(state, jar).await? == OWNER_USERNAME {
        Ok(())
    } else {
        Err(ApiError::Forbidden)
    }
}

#[derive(Debug, Deserialize, ToSchema)]
pub struct ImportRequest {
    /// Between 1 and 10000 jobs.
    jobs: Vec<ImportJob>,
}

/// A job as the tool's `jobs.json` holds it, or as a row of its `jobs.csv` can be made into one.
/// Only `source`, `title` and `url` are needed.
#[derive(Debug, Default, Deserialize, ToSchema)]
pub struct ImportJob {
    /// The crawler's name for the site: `itviec`, `careerviet`, `employmenthero` and so on.
    #[serde(default)]
    source: String,
    #[serde(default)]
    title: String,
    /// The job's page on its own site; it must be `https`.
    #[serde(default)]
    url: String,
    #[serde(default)]
    company: String,
    /// The place as the file shows it.
    #[serde(default)]
    location: String,
    /// The location groups of that place (`United States`, `HN`, `Europe`, ...).
    #[serde(default)]
    places: Vec<String>,
    #[serde(default)]
    role: String,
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
    posted_on: Option<NaiveDate>,
}

impl ImportJob {
    fn into_parts(self) -> (String, IngestJob) {
        (
            self.source,
            IngestJob {
                title: self.title,
                url: self.url,
                company: self.company,
                location: self.location,
                places: self.places,
                work_model: self.work_model,
                salary: self.salary,
                salary_level: self.salary_level,
                salary_amount: self.salary_amount,
                experience: self.experience,
                experience_years: self.experience_years,
                role: self.role,
                posted_on: self.posted_on,
            },
        )
    }
}

#[derive(Debug, PartialEq, Serialize, ToSchema)]
pub struct JobImportSummary {
    /// Jobs that were not listed and are now.
    pub added: usize,
    /// Jobs that were already listed (same address and title) and were refreshed, so that
    /// importing a file again does not add them twice.
    pub updated: usize,
    /// Rows left out: no title, no `https` address, no source, or the same job twice in the file.
    pub skipped: usize,
}

/// The jobs of a request made safe to store, by source, and how many rows could not be used.
pub(super) fn normalize_import(
    request: ImportRequest,
    today: NaiveDate,
) -> Result<(BTreeMap<String, Vec<NormalizedJob>>, usize), ApiError> {
    if request.jobs.is_empty() || request.jobs.len() > MAX_JOBS {
        return Err(ApiError::Validation(
            "An import carries between 1 and 10000 jobs.",
        ));
    }

    let mut skipped = 0;
    let mut seen = HashSet::new();
    let mut sources: BTreeMap<String, Vec<NormalizedJob>> = BTreeMap::new();
    for row in request.jobs {
        let (source, job) = row.into_parts();
        let source_is_a_word = is_word(&source, 32, |character| {
            character.is_ascii_lowercase() || character.is_ascii_digit()
        });
        match normalize_job(job, today) {
            Some(job) if source_is_a_word && seen.insert((job.url.clone(), job.title.clone())) => {
                sources.entry(source).or_default().push(job);
            }
            _ => skipped += 1,
        }
    }

    Ok((sources, skipped))
}

#[utoipa::path(
    post,
    path = "/jobs/import",
    request_body = ImportRequest,
    responses(
        (status = 200, description = "How many jobs were added, refreshed and left out", body = JobImportSummary),
        (status = 401, description = "Not signed in", body = crate::core::ErrorResponse),
        (status = 403, description = "Signed in, but not the owner", body = crate::core::ErrorResponse),
        (status = 422, description = "Nothing to import, or more than 10000 jobs", body = crate::core::ErrorResponse)
    ),
    tag = "jobs"
)]
/// Add the jobs of a file the owner collected on their own computer
pub(crate) async fn import_jobs(
    State(state): State<AppState>,
    jar: CookieJar,
    Json(request): Json<ImportRequest>,
) -> Result<Json<JobImportSummary>, ApiError> {
    require_owner(&state, &jar).await?;
    let (sources, skipped) = normalize_import(request, Utc::now().date_naive())?;

    let mut database = state.pool.begin().await.map_err(database_error)?;
    let (mut added, mut updated) = (0, 0);
    for (source, jobs) in &sources {
        let stored = store_jobs(&mut database, source, jobs, true)
            .await
            .map_err(database_error)?;
        added += stored.added;
        updated += stored.updated;

        // A source the crawler has not run yet has no row of its own, and the page lists a
        // source by that row. A source that has one keeps how its last run went.
        sqlx::query(
            "INSERT INTO job_source_runs (source, status, message) \
             VALUES ($1, 'imported', 'imported from a file') ON CONFLICT (source) DO NOTHING",
        )
        .bind(source)
        .execute(&mut *database)
        .await
        .map_err(database_error)?;
    }
    database.commit().await.map_err(database_error)?;

    Ok(Json(JobImportSummary {
        added,
        updated,
        skipped,
    }))
}
