//! Scans of the job sources: the owner's "Scan" button and the crawler's side of it.
//!
//! A scan is one pass of the crawler over every source. The hour asks for one on its own
//! (the crawler claims the current hour once) and the owner asks for one with the button.
//! The two do not depend on each other: a click never moves the hourly scan, and the hourly
//! scan still comes at its hour. They are never run at the same time, though: the crawler
//! asks [`claim_scan`] every few minutes and is told to scan only when one is due and none
//! is running, so a click a minute before the hour waits for the scan in progress and does
//! not make a second browser open on the same sites.
//!
//! The crawler, not the API, runs the scan (the API has no browser), so a click is only a
//! request that the crawler finds the next time it asks.

use axum::{
    Json,
    extract::{Path, State},
    http::{HeaderMap, StatusCode},
};
use axum_extra::extract::CookieJar;
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{FromRow, PgConnection};
use utoipa::ToSchema;
use uuid::Uuid;

use crate::{
    api::{
        access::{Permission, identify},
        auth::authenticated_username,
    },
    core::{ApiError, AppState},
};

use super::database_error;

/// The one account that may import jobs and start a scan. The API checks it on every call,
/// so hiding a button in the page is only a courtesy.
pub(super) const OWNER_USERNAME: &str = "synasapmob";

/// A request nobody picked up within this long is dropped: the crawler asks every few
/// minutes, so it is not coming.
const REQUEST_EXPIRES_MINUTES: i32 = 30;
/// A scan that was started and has not finished within this long is given up: the crawler
/// stopped, and the next scan must not wait for it for ever.
const SCAN_ABANDONED_MINUTES: i32 = 90;
/// The least time between two requests of the button.
const COOLDOWN_MINUTES: i32 = 10;
/// Held while the scans are read and changed, so that two calls cannot both start one.
const SCANS_LOCK: i64 = 0x4a4f_4253;

/// The scans that are still waiting or running, as opposed to the ones nobody will finish.
fn live() -> String {
    format!(
        "finished_at IS NULL AND ( \
            (started_at IS NULL AND requested_at > NOW() - INTERVAL '{REQUEST_EXPIRES_MINUTES} minutes') \
            OR (started_at IS NOT NULL AND started_at > NOW() - INTERVAL '{SCAN_ABANDONED_MINUTES} minutes'))"
    )
}

/// Only the owner: not signed in is `401`, anyone else `403`.
pub(super) async fn require_owner(state: &AppState, jar: &CookieJar) -> Result<(), ApiError> {
    if authenticated_username(state, jar).await? == OWNER_USERNAME {
        Ok(())
    } else {
        Err(ApiError::Forbidden)
    }
}

/// Every `/internal/jobs/*` route is the crawler's alone.
fn authorize_crawler(state: &AppState, headers: &HeaderMap) -> Result<(), ApiError> {
    identify(&state.config, headers)
        .ok_or(ApiError::Forbidden)?
        .require(Permission::JobsWrite)
}

#[derive(Debug, PartialEq, Serialize, ToSchema)]
pub struct JobScanStatus {
    /// `idle`, `requested` (waiting for the crawler, which looks every few minutes) or `running`.
    pub state: String,
    /// What asked for the scan that is waiting or running: `manual` (the button) or `hourly`.
    pub kind: Option<String>,
    pub requested_at: Option<DateTime<Utc>>,
    pub started_at: Option<DateTime<Utc>>,
    /// When the last scan that worked ended.
    pub last_finished_at: Option<DateTime<Utc>>,
    /// When the button may be pressed again, while it may not be.
    pub next_manual_at: Option<DateTime<Utc>>,
}

#[derive(FromRow)]
struct LiveScan {
    kind: String,
    requested_at: DateTime<Utc>,
    started_at: Option<DateTime<Utc>>,
}

async fn read_status(connection: &mut PgConnection) -> Result<JobScanStatus, sqlx::Error> {
    let scan = sqlx::query_as::<_, LiveScan>(&format!(
        "SELECT kind, requested_at, started_at FROM job_scans WHERE {} \
         ORDER BY started_at IS NOT NULL DESC, requested_at DESC LIMIT 1",
        live()
    ))
    .fetch_optional(&mut *connection)
    .await?;
    let last_finished_at = sqlx::query_scalar::<_, Option<DateTime<Utc>>>(
        "SELECT MAX(finished_at) FROM job_scans WHERE outcome = 'ok'",
    )
    .fetch_one(&mut *connection)
    .await?;
    let next_manual_at = sqlx::query_scalar::<_, DateTime<Utc>>(&format!(
        "SELECT requested_at + INTERVAL '{COOLDOWN_MINUTES} minutes' FROM job_scans \
         WHERE kind = 'manual' AND requested_at > NOW() - INTERVAL '{COOLDOWN_MINUTES} minutes' \
         ORDER BY requested_at DESC LIMIT 1"
    ))
    .fetch_optional(&mut *connection)
    .await?;

    Ok(match scan {
        Some(scan) => JobScanStatus {
            state: if scan.started_at.is_some() {
                "running"
            } else {
                "requested"
            }
            .to_owned(),
            kind: Some(scan.kind),
            requested_at: Some(scan.requested_at),
            started_at: scan.started_at,
            last_finished_at,
            next_manual_at,
        },
        None => JobScanStatus {
            state: "idle".to_owned(),
            kind: None,
            requested_at: None,
            started_at: None,
            last_finished_at,
            next_manual_at,
        },
    })
}

async fn lock_scans(connection: &mut PgConnection) -> Result<(), sqlx::Error> {
    sqlx::query("SELECT pg_advisory_xact_lock($1)")
        .bind(SCANS_LOCK)
        .execute(connection)
        .await?;

    Ok(())
}

#[utoipa::path(
    get,
    path = "/jobs/scan",
    responses(
        (status = 200, description = "Whether a scan is waiting or running, and when the last one ended", body = JobScanStatus),
        (status = 401, description = "Not signed in", body = crate::core::ErrorResponse),
        (status = 403, description = "Signed in, but not the owner", body = crate::core::ErrorResponse)
    ),
    tag = "jobs"
)]
/// Say whether a scan is waiting or running (the owner only)
pub(crate) async fn get_scan(
    State(state): State<AppState>,
    jar: CookieJar,
) -> Result<Json<JobScanStatus>, ApiError> {
    require_owner(&state, &jar).await?;
    let mut connection = state.pool.acquire().await.map_err(database_error)?;

    Ok(Json(
        read_status(&mut connection).await.map_err(database_error)?,
    ))
}

#[utoipa::path(
    post,
    path = "/jobs/scan",
    responses(
        (status = 202, description = "The scan is requested; the crawler starts it the next time it looks", body = JobScanStatus),
        (status = 401, description = "Not signed in", body = crate::core::ErrorResponse),
        (status = 403, description = "Signed in, but not the owner", body = crate::core::ErrorResponse),
        (status = 409, description = "A scan is already waiting or running", body = crate::core::ErrorResponse),
        (status = 429, description = "The button was pressed a moment ago; `Retry-After` says when to try again", body = crate::core::ErrorResponse)
    ),
    tag = "jobs"
)]
/// Ask for a scan of every source now (the owner only)
pub(crate) async fn request_scan(
    State(state): State<AppState>,
    jar: CookieJar,
) -> Result<(StatusCode, Json<JobScanStatus>), ApiError> {
    require_owner(&state, &jar).await?;
    let mut database = state.pool.begin().await.map_err(database_error)?;
    lock_scans(&mut database).await.map_err(database_error)?;

    let status = read_status(&mut database).await.map_err(database_error)?;
    if status.state != "idle" {
        return Err(ApiError::Exists("A scan is already waiting or running."));
    }
    if let Some(next) = status.next_manual_at {
        let wait = (next - Utc::now()).to_std().unwrap_or_default();
        return Err(ApiError::too_many_requests(wait));
    }

    sqlx::query("INSERT INTO job_scans (kind, requested_by) VALUES ('manual', $1)")
        .bind(OWNER_USERNAME)
        .execute(&mut *database)
        .await
        .map_err(database_error)?;
    let status = read_status(&mut database).await.map_err(database_error)?;
    database.commit().await.map_err(database_error)?;

    Ok((StatusCode::ACCEPTED, Json(status)))
}

/// The answer to the crawler's question "is a scan due?".
#[derive(Debug, PartialEq, Serialize)]
pub(crate) struct ScanClaim {
    /// The scan to run now, or nothing.
    scan: Option<ClaimedScan>,
    /// Why there is none: `running` (another scan is in progress) or `nothing_due`.
    reason: &'static str,
}

#[derive(Debug, PartialEq, Serialize)]
struct ClaimedScan {
    id: Uuid,
    /// `manual` (the button) or `hourly`.
    kind: String,
}

/// The crawler asks this every few minutes. A waiting request of the button is claimed
/// first; otherwise the current hour is claimed, once; and while a scan is running nothing
/// is, so the scans never overlap. A scan the crawler never finished and a request nobody
/// picked up are closed here.
pub(crate) async fn claim_scan(
    State(state): State<AppState>,
    headers: HeaderMap,
) -> Result<Json<ScanClaim>, ApiError> {
    authorize_crawler(&state, &headers)?;
    let mut database = state.pool.begin().await.map_err(database_error)?;
    lock_scans(&mut database).await.map_err(database_error)?;

    sqlx::query(&format!(
        "UPDATE job_scans SET finished_at = NOW(), \
             outcome = CASE WHEN started_at IS NULL THEN 'expired' ELSE 'abandoned' END \
         WHERE finished_at IS NULL AND NOT ({})",
        live()
    ))
    .execute(&mut *database)
    .await
    .map_err(database_error)?;

    let running = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS (SELECT 1 FROM job_scans WHERE finished_at IS NULL AND started_at IS NOT NULL)",
    )
    .fetch_one(&mut *database)
    .await
    .map_err(database_error)?;
    let claim = if running {
        ScanClaim {
            scan: None,
            reason: "running",
        }
    } else {
        let manual = sqlx::query_as::<_, (Uuid,)>(
            "UPDATE job_scans SET started_at = NOW() \
             WHERE id = (SELECT id FROM job_scans WHERE finished_at IS NULL AND started_at IS NULL \
                         ORDER BY requested_at LIMIT 1) \
             RETURNING id",
        )
        .fetch_optional(&mut *database)
        .await
        .map_err(database_error)?;
        let claimed = match manual {
            Some((id,)) => Some(ClaimedScan {
                id,
                kind: "manual".to_owned(),
            }),
            None => sqlx::query_as::<_, (Uuid,)>(
                "INSERT INTO job_scans (kind, slot, started_at) \
                 VALUES ('hourly', date_trunc('hour', NOW()), NOW()) \
                 ON CONFLICT (slot) WHERE kind = 'hourly' DO NOTHING RETURNING id",
            )
            .fetch_optional(&mut *database)
            .await
            .map_err(database_error)?
            .map(|(id,)| ClaimedScan {
                id,
                kind: "hourly".to_owned(),
            }),
        };

        ScanClaim {
            reason: if claimed.is_some() { "" } else { "nothing_due" },
            scan: claimed,
        }
    };
    // One commit for every branch: closing the scans nobody will finish must stick even
    // when the answer is "running".
    database.commit().await.map_err(database_error)?;

    Ok(Json(claim))
}

#[derive(Debug, Deserialize)]
pub(crate) struct FinishRequest {
    /// `ok` when the run reached the API, `failed` when it could not.
    outcome: String,
}

/// The crawler says a scan it claimed is over. Saying so twice is not an error.
pub(crate) async fn finish_scan(
    State(state): State<AppState>,
    headers: HeaderMap,
    Path(id): Path<Uuid>,
    Json(request): Json<FinishRequest>,
) -> Result<StatusCode, ApiError> {
    authorize_crawler(&state, &headers)?;
    if !matches!(request.outcome.as_str(), "ok" | "failed") {
        return Err(ApiError::Validation("An outcome is ok or failed."));
    }

    let finished = sqlx::query(
        "UPDATE job_scans SET finished_at = NOW(), outcome = $2 WHERE id = $1 AND finished_at IS NULL",
    )
    .bind(id)
    .bind(&request.outcome)
    .execute(&state.pool)
    .await
    .map_err(database_error)?
    .rows_affected();
    if finished == 0 {
        let known =
            sqlx::query_scalar::<_, bool>("SELECT EXISTS (SELECT 1 FROM job_scans WHERE id = $1)")
                .bind(id)
                .fetch_one(&state.pool)
                .await
                .map_err(database_error)?;
        if !known {
            return Err(ApiError::NotFound);
        }
    }

    Ok(StatusCode::NO_CONTENT)
}
