use axum::{
    Router,
    extract::DefaultBodyLimit,
    middleware::from_fn_with_state,
    routing::{get, post},
};
use utoipa::OpenApi;

use crate::{
    api::limits::{Limit, UserLimit, ip_limit, limit_by_user},
    core::{AppState, rate_limit::limit_by_ip},
};

use super::{
    claim_scan, finish_scan, get_scan, import, import_jobs, ingest, ingest_jobs, list_job_filters,
    list_jobs, request_scan, scans,
};

pub(crate) fn routes(state: &AppState) -> Router<AppState> {
    // One bucket per IP for both reads: a page load asks for the list and the filters.
    let limit = ip_limit(state, Limit::JobsRead);

    Router::new()
        .route(
            "/jobs",
            get(list_jobs).layer(from_fn_with_state(limit.clone(), limit_by_ip)),
        )
        .route(
            "/jobs/filters",
            get(list_job_filters).layer(from_fn_with_state(limit, limit_by_ip)),
        )
        // The owner's two buttons. Each checks the session and the username itself. The status is
        // asked every few seconds while a scan waits, so only the press that asks for one is
        // limited, a few a minute per account.
        .route(
            "/jobs/scan",
            get(get_scan).merge(post(request_scan).layer(from_fn_with_state(
                UserLimit::new(state, Limit::JobsScan),
                limit_by_user,
            ))),
        )
        // Its own budget, not shared with Scan: a request of an import is a piece of a file.
        .route(
            "/jobs/import",
            post(import_jobs)
                .layer(DefaultBodyLimit::max(ingest::MAX_BODY_BYTES))
                .layer(from_fn_with_state(
                    UserLimit::new(state, Limit::JobsImport),
                    limit_by_user,
                )),
        )
        // The crawler's own routes: not in the published API, and the edge does not pass
        // `/api/internal` on, so only the private network reaches them.
        .route(
            "/internal/jobs/ingest",
            post(ingest_jobs).layer(DefaultBodyLimit::max(ingest::MAX_BODY_BYTES)),
        )
        .route("/internal/jobs/scans/claim", post(claim_scan))
        .route("/internal/jobs/scans/{id}/finish", post(finish_scan))
}

#[derive(OpenApi)]
#[openapi(
    paths(
        super::list_jobs,
        super::list_job_filters,
        scans::get_scan,
        scans::request_scan,
        import::import_jobs
    ),
    components(schemas(
        super::JobList,
        super::JobListing,
        super::JobFilters,
        super::JobSourceStatus,
        super::FilterValue,
        scans::JobScanStatus,
        import::ImportRequest,
        import::ImportJob,
        import::JobImportSummary
    )),
    tags((name = "jobs", description = "IT jobs collected by the crawler: the list is read-only and open to everyone; importing a file and asking for a scan are the owner's"))
)]
pub(crate) struct JobsApi;
