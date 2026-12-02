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

use super::{import, import_jobs, ingest, ingest_jobs, list_job_filters, list_jobs};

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
        // The owner's Import button. It checks the session and the username itself, and takes a few
        // requests a minute per account: a request of an import is a piece of a file.
        .route(
            "/jobs/import",
            post(import_jobs)
                .layer(DefaultBodyLimit::max(ingest::MAX_BODY_BYTES))
                .layer(from_fn_with_state(
                    UserLimit::new(state, Limit::JobsImport),
                    limit_by_user,
                )),
        )
        // The crawler's own route: not in the published API, and the edge does not pass
        // `/api/internal` on, so only the private network reaches it.
        .route(
            "/internal/jobs/ingest",
            post(ingest_jobs).layer(DefaultBodyLimit::max(ingest::MAX_BODY_BYTES)),
        )
}

#[derive(OpenApi)]
#[openapi(
    paths(super::list_jobs, super::list_job_filters, import::import_jobs),
    components(schemas(
        super::JobList,
        super::JobListing,
        super::JobFilters,
        super::JobSourceStatus,
        super::FilterValue,
        import::ImportRequest,
        import::ImportJob,
        import::JobImportSummary
    )),
    tags((name = "jobs", description = "IT jobs collected by the crawler: the list is read-only and open to everyone; importing a file is the owner's"))
)]
pub(crate) struct JobsApi;
