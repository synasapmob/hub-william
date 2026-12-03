//! The IT jobs the crawler collects, and the list the Extensions page shows.
//!
//! Three sides. The crawler, a caller with the key named `crawler` in `SHOP_KEYS`, sends
//! what a run read to `POST /internal/jobs/ingest` ([`ingest`]); that route is private like the
//! bot's and is not part of the published API. Anyone may read `GET /jobs` and
//! `GET /jobs/filters`, as anyone may browse the Tools page: they list public job posts,
//! each with a link to the original and nothing of its description. The owner (the account
//! named in [`import`], signed in) may also import a file of jobs they collected on their own
//! computer with `POST /jobs/import`.

use axum::{
    Json,
    extract::{Query, State},
};
use chrono::{DateTime, NaiveDate, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{FromRow, Postgres, QueryBuilder};
use utoipa::{IntoParams, ToSchema};
use uuid::Uuid;

use crate::core::{ApiError, AppState};

mod import;
mod ingest;
mod routes;
pub(crate) use import::import_jobs;
pub(crate) use ingest::ingest_jobs;
pub(crate) use routes::{JobsApi, routes};

#[cfg(test)]
mod tests;

#[cfg(all(test, feature = "database-tests"))]
mod database_tests;

/// A job is listed while a run has read it within this many hours. The crawler runs
/// every hour, so a job that its site took down drops out after two days, and a source
/// that is blocked for a while keeps showing what it had.
const LISTED_FOR_HOURS: i32 = 48;
/// What `days` means when it is left out: jobs posted in the last month, as the tool's
/// own `--date` does. `days=0` asks for every date.
const DEFAULT_DAYS: i64 = 30;
const MAX_DAYS: i64 = 365;
const DEFAULT_PAGE_SIZE: i64 = 50;
const MAX_PAGE_SIZE: i64 = 100;
/// A filter takes at most this many values, each at most this long.
const MAX_FILTER_VALUES: usize = 20;
const MAX_FILTER_VALUE_CHARS: usize = 100;
const MAX_SEARCH_CHARS: usize = 100;
/// Places in the filter list: the most common ones, because a text field written by a
/// site has no end.
const MAX_FILTER_LOCATIONS: i64 = 40;

#[derive(Debug, Clone, Serialize, ToSchema, FromRow)]
pub struct JobListing {
    pub id: Uuid,
    /// The crawler's name for the site: `careerviet`, `jobfound`, `worldquant` and so on.
    pub source: String,
    /// The group the title falls in (`Frontend`, `Backend`, `Fullstack`, ...), empty when none.
    pub role: String,
    pub title: String,
    pub company: String,
    /// The place as the sheet shows it: `HN`, `HCM`, `DA NANG`, or what the site wrote.
    pub location: String,
    /// `Remote` or `Hybrid` when the site says so, else empty.
    pub work_model: String,
    /// The salary as the site wrote it, empty when it shows none.
    pub salary: String,
    /// The band the filter offers, such as `10 - 20 triệu` or `Cạnh tranh`.
    pub salary_level: String,
    /// `4-5 years`, `5+ years` or `Entry-level`, empty when none.
    pub experience: String,
    /// The job's page on its own site.
    pub url: String,
    /// The day the job was posted, when the site gives it.
    pub posted_on: Option<NaiveDate>,
    pub first_seen_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, ToSchema)]
pub struct JobList {
    pub items: Vec<JobListing>,
    /// How many jobs match, over every page.
    pub total: i64,
    pub page: i64,
    pub page_size: i64,
}

#[derive(Debug, Serialize, ToSchema, FromRow)]
pub struct FilterValue {
    pub value: String,
    pub count: i64,
}

#[derive(Debug, Serialize, ToSchema, FromRow)]
pub struct JobSourceStatus {
    pub source: String,
    /// How the latest run went: `ok`, `blocked`, `challenge`, `empty`, `crashed`, `error`,
    /// `unreadable` or `not_found`.
    pub status: String,
    pub message: String,
    /// Jobs of this source that are listed now.
    pub jobs: i64,
    pub ran_at: DateTime<Utc>,
    /// When a run last read the source without a problem.
    pub last_ok_at: Option<DateTime<Utc>>,
}

/// What the filters can offer, counted over the jobs that are listed.
#[derive(Debug, Serialize, ToSchema)]
pub struct JobFilters {
    pub sources: Vec<JobSourceStatus>,
    pub roles: Vec<FilterValue>,
    pub locations: Vec<FilterValue>,
    pub work_models: Vec<FilterValue>,
    pub salary_levels: Vec<FilterValue>,
    /// When a run last wrote anything.
    pub updated_at: Option<DateTime<Utc>>,
}

/// The query string of `GET /jobs`. A list is written `HN|HCM`, because a place may
/// itself hold a comma (`Bethesda, MD`).
#[derive(Debug, Default, Deserialize, ToSchema, IntoParams)]
#[into_params(parameter_in = Query)]
pub struct JobListQuery {
    /// Words to find in the title or the company.
    pub q: Option<String>,
    /// Sources, as `careerviet|jobfound`.
    pub source: Option<String>,
    /// Role groups, as `Frontend|Backend`.
    pub role: Option<String>,
    /// Places as the list shows them, as `HN|HCM`.
    pub location: Option<String>,
    /// `Remote` and `Hybrid`.
    pub work_model: Option<String>,
    /// Salary bands as the filter list gives them.
    pub salary_level: Option<String>,
    /// Posted in the last this many days; 30 when left out, 0 for every date. A job
    /// that shows no date is always kept.
    pub days: Option<i64>,
    /// `posted` (the default), `salary`, `experience`, `company` or `title`.
    pub sort: Option<String>,
    /// `asc` or `desc`; newest, highest and most senior first when left out, and A to Z
    /// for a name.
    pub order: Option<String>,
    /// From 1.
    pub page: Option<i64>,
    /// At most 100; 50 when left out.
    pub page_size: Option<i64>,
}

/// The query string of `GET /jobs/filters`.
#[derive(Debug, Default, Deserialize, ToSchema, IntoParams)]
#[into_params(parameter_in = Query)]
pub struct JobFiltersQuery {
    /// Count the roles, places, work models and salary bands among the jobs of these sources only, as
    /// `topicus|axon`; every source when left out. The `sources` list is never narrowed, so that another
    /// source can still be picked.
    pub source: Option<String>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum JobSort {
    Posted,
    Salary,
    Experience,
    Company,
    Title,
}

impl JobSort {
    fn parse(text: &str) -> Option<Self> {
        match text {
            "posted" => Some(Self::Posted),
            "salary" => Some(Self::Salary),
            "experience" => Some(Self::Experience),
            "company" => Some(Self::Company),
            "title" => Some(Self::Title),
            _ => None,
        }
    }

    /// The SQL for the column. Only these literals reach the query, never the caller's text.
    const fn column(self) -> &'static str {
        match self {
            Self::Posted => "posted_on",
            Self::Salary => "salary_amount",
            Self::Experience => "experience_years",
            Self::Company => "lower(company)",
            Self::Title => "lower(title)",
        }
    }

    /// A name reads A to Z unless asked otherwise; a date, an amount or a number of
    /// years reads from the greatest.
    const fn descending_by_default(self) -> bool {
        !matches!(self, Self::Company | Self::Title)
    }
}

#[derive(Debug, PartialEq)]
struct JobFilter {
    text: Option<String>,
    sources: Vec<String>,
    roles: Vec<String>,
    locations: Vec<String>,
    work_models: Vec<String>,
    salary_levels: Vec<String>,
    /// `None` is every date.
    days: Option<i64>,
    sort: JobSort,
    descending: bool,
    page: i64,
    page_size: i64,
}

impl JobFilter {
    fn from_query(query: JobListQuery) -> Result<Self, ApiError> {
        let sort = match query.sort.as_deref().map(str::trim) {
            None | Some("") => JobSort::Posted,
            Some(text) => JobSort::parse(text).ok_or(ApiError::Validation(
                "sort must be posted, salary, experience, company or title.",
            ))?,
        };
        let descending = match query.order.as_deref().map(str::trim) {
            None | Some("") => sort.descending_by_default(),
            Some("desc") => true,
            Some("asc") => false,
            Some(_) => return Err(ApiError::Validation("order must be asc or desc.")),
        };
        let days = match query.days {
            None => Some(DEFAULT_DAYS),
            Some(days) if days <= 0 => None,
            Some(days) => Some(days.min(MAX_DAYS)),
        };

        Ok(Self {
            text: query
                .q
                .map(|text| clean(&text, MAX_SEARCH_CHARS))
                .filter(|text| !text.is_empty()),
            sources: values(query.source)?,
            roles: values(query.role)?,
            locations: values(query.location)?,
            work_models: values(query.work_model)?,
            salary_levels: values(query.salary_level)?,
            days,
            sort,
            descending,
            page: query.page.unwrap_or(1).max(1),
            page_size: query
                .page_size
                .unwrap_or(DEFAULT_PAGE_SIZE)
                .clamp(1, MAX_PAGE_SIZE),
        })
    }

    /// The `WHERE` of a list and of its count, which must agree.
    fn push_conditions(&self, query: &mut QueryBuilder<'_, Postgres>) {
        query
            .push("last_seen_at >= NOW() - (")
            .push_bind(LISTED_FOR_HOURS)
            .push("::int * INTERVAL '1 hour')");

        if let Some(days) = self.days {
            query
                .push(" AND (posted_on IS NULL OR posted_on >= CURRENT_DATE - ")
                .push_bind(days as i32)
                .push("::int)");
        }
        if let Some(text) = &self.text {
            let pattern = format!("%{}%", escape_like(text));
            query
                .push(" AND (title ILIKE ")
                .push_bind(pattern.clone())
                .push(" OR company ILIKE ")
                .push_bind(pattern)
                .push(")");
        }
        if !self.locations.is_empty() {
            query
                .push(" AND places && ")
                .push_bind(self.locations.clone())
                .push("::text[]");
        }
        for (column, wanted) in [
            ("source", &self.sources),
            ("role", &self.roles),
            ("work_model", &self.work_models),
            ("salary_level", &self.salary_levels),
        ] {
            if !wanted.is_empty() {
                query
                    .push(" AND ")
                    .push(column)
                    .push(" = ANY(")
                    .push_bind(wanted.clone())
                    .push(")");
            }
        }
    }
}

/// Text from a caller, in single spaces and no longer than `limit` characters.
pub(super) fn clean(value: &str, limit: usize) -> String {
    value
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
        .chars()
        .take(limit)
        .collect()
}

/// A `|` separated list: each value cleaned, none repeated, none empty. A value that is too long
/// is refused and not cut, because a cut value matches nothing and says nothing about it.
fn values(raw: Option<String>) -> Result<Vec<String>, ApiError> {
    let mut found: Vec<String> = Vec::new();
    for part in raw.unwrap_or_default().split('|') {
        let value = clean(part, usize::MAX);
        if value.chars().count() > MAX_FILTER_VALUE_CHARS {
            return Err(ApiError::Validation(
                "A filter value is at most 100 characters.",
            ));
        }
        if !value.is_empty() && !found.contains(&value) {
            found.push(value);
        }
    }
    if found.len() > MAX_FILTER_VALUES {
        return Err(ApiError::Validation("A filter takes at most 20 values."));
    }

    Ok(found)
}

/// `%` and `_` in a search are the person's own characters, not wildcards.
fn escape_like(text: &str) -> String {
    let mut escaped = String::with_capacity(text.len());
    for character in text.chars() {
        if matches!(character, '\\' | '%' | '_') {
            escaped.push('\\');
        }
        escaped.push(character);
    }

    escaped
}

fn database_error(error: sqlx::Error) -> ApiError {
    crate::utils::database_error("jobs", error)
}

const LISTING_COLUMNS: &str = "id, source, role, title, company, location, work_model, salary, \
     salary_level, experience, url, posted_on, first_seen_at";

#[utoipa::path(
    get,
    path = "/jobs",
    params(JobListQuery),
    responses(
        (status = 200, description = "One page of the jobs a recent run has read, newest first unless asked otherwise", body = JobList),
        (status = 422, description = "A `sort` or `order` that is not one of the listed words, or a filter with more than 20 values or a value longer than 100 characters", body = crate::core::ErrorResponse),
        (status = 429, description = "Too many requests; `Retry-After` says when to try again", body = crate::core::ErrorResponse)
    ),
    tag = "jobs"
)]
/// List the jobs
///
/// Filters combine: a job must match every filter that is given, and any one of the
/// values inside a filter. Jobs that no run has read for two days are left out.
pub(crate) async fn list_jobs(
    State(state): State<AppState>,
    Query(query): Query<JobListQuery>,
) -> Result<Json<JobList>, ApiError> {
    let filter = JobFilter::from_query(query)?;

    let mut count = QueryBuilder::<Postgres>::new("SELECT COUNT(*) FROM job_listings WHERE ");
    filter.push_conditions(&mut count);
    let total: i64 = count
        .build_query_scalar()
        .fetch_one(&state.pool)
        .await
        .map_err(database_error)?;

    let mut list =
        QueryBuilder::<Postgres>::new(format!("SELECT {LISTING_COLUMNS} FROM job_listings WHERE "));
    filter.push_conditions(&mut list);
    // A job with nothing to sort by goes last whichever way the column runs, then the
    // newest find, then the id, so a job never moves between two pages of one list.
    list.push(" ORDER BY ")
        .push(filter.sort.column())
        .push(if filter.descending { " DESC" } else { " ASC" })
        .push(" NULLS LAST, first_seen_at DESC, id LIMIT ")
        .push_bind(filter.page_size)
        .push(" OFFSET ")
        .push_bind((filter.page - 1).saturating_mul(filter.page_size));
    let items = list
        .build_query_as::<JobListing>()
        .fetch_all(&state.pool)
        .await
        .map_err(database_error)?;

    Ok(Json(JobList {
        items,
        total,
        page: filter.page,
        page_size: filter.page_size,
    }))
}

#[utoipa::path(
    get,
    path = "/jobs/filters",
    params(JobFiltersQuery),
    responses(
        (status = 200, description = "What each filter can offer, with how many jobs each value has, and how the latest run of every source went", body = JobFilters),
        (status = 422, description = "A `source` with more than 20 values or a value longer than 100 characters", body = crate::core::ErrorResponse),
        (status = 429, description = "Too many requests; `Retry-After` says when to try again", body = crate::core::ErrorResponse)
    ),
    tag = "jobs"
)]
/// List what the jobs can be filtered by
///
/// With `source`, the values and counts are those of the jobs of the sources named, so a page that
/// has picked a source offers only what that source has. `sources` is always the whole list.
pub(crate) async fn list_job_filters(
    State(state): State<AppState>,
    Query(query): Query<JobFiltersQuery>,
) -> Result<Json<JobFilters>, ApiError> {
    let picked = values(query.source)?;
    let sources = sqlx::query_as::<_, JobSourceStatus>(
        "SELECT run.source, run.status, run.message, COALESCE(listed.jobs, 0) AS jobs, \
                run.ran_at, run.last_ok_at \
         FROM job_source_runs run \
         LEFT JOIN ( \
             SELECT source, COUNT(*) AS jobs FROM job_listings \
             WHERE last_seen_at >= NOW() - ($1::int * INTERVAL '1 hour') GROUP BY source \
         ) listed ON listed.source = run.source \
         ORDER BY run.source",
    )
    .bind(LISTED_FOR_HOURS)
    .fetch_all(&state.pool)
    .await
    .map_err(database_error)?;

    let updated_at =
        sqlx::query_scalar::<_, Option<DateTime<Utc>>>("SELECT MAX(ran_at) FROM job_source_runs")
            .fetch_one(&state.pool)
            .await
            .map_err(database_error)?;

    Ok(Json(JobFilters {
        sources,
        roles: counted(&state, "role", &picked).await?,
        locations: counted_places(&state, &picked).await?,
        work_models: counted(&state, "work_model", &picked).await?,
        salary_levels: counted(&state, "salary_level", &picked).await?,
        updated_at,
    }))
}

/// The location groups of the listed jobs (United States, HN, Europe, ...), most common first: a job in two groups
/// counts in each. Only the jobs of `sources` when any are named.
async fn counted_places(
    state: &AppState,
    sources: &[String],
) -> Result<Vec<FilterValue>, ApiError> {
    let mut query = QueryBuilder::<Postgres>::new(
        "SELECT place AS value, COUNT(*) AS count \
         FROM job_listings, unnest(places) AS place \
         WHERE last_seen_at >= NOW() - (",
    );
    query
        .push_bind(LISTED_FOR_HOURS)
        .push("::int * INTERVAL '1 hour')");
    push_sources(&mut query, sources);
    query
        .push(" GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT ")
        .push_bind(MAX_FILTER_LOCATIONS);

    query
        .build_query_as::<FilterValue>()
        .fetch_all(&state.pool)
        .await
        .map_err(database_error)
}

/// The values of one column among the listed jobs, most common first. The column is
/// one of this file's literals, never a caller's word. Only the jobs of `sources` when any are named.
async fn counted(
    state: &AppState,
    column: &'static str,
    sources: &[String],
) -> Result<Vec<FilterValue>, ApiError> {
    let mut query = QueryBuilder::<Postgres>::new(format!(
        "SELECT {column} AS value, COUNT(*) AS count FROM job_listings \
         WHERE {column} <> '' AND last_seen_at >= NOW() - ("
    ));
    query
        .push_bind(LISTED_FOR_HOURS)
        .push("::int * INTERVAL '1 hour')");
    push_sources(&mut query, sources);
    query.push(" GROUP BY 1 ORDER BY 2 DESC, 1");

    query
        .build_query_as::<FilterValue>()
        .fetch_all(&state.pool)
        .await
        .map_err(database_error)
}

/// `AND source = ANY(...)` for the sources named, nothing for none.
fn push_sources(query: &mut QueryBuilder<'_, Postgres>, sources: &[String]) {
    if !sources.is_empty() {
        query
            .push(" AND source = ANY(")
            .push_bind(sources.to_vec())
            .push(")");
    }
}
