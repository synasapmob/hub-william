use axum::{
    Router,
    extract::DefaultBodyLimit,
    middleware::from_fn_with_state,
    routing::{get, post},
};
use utoipa::OpenApi;

use crate::{
    api::limits::{Limit, ip_limit},
    core::{AppState, rate_limit::limit_by_ip},
};

use super::{ingest, ingest_jobs, list_job_filters, list_jobs};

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
        // The crawler's own route: not in the published API, and the edge does not pass
        // `/api/internal` on, so only the private network reaches it.
        .route(
            "/internal/jobs/ingest",
            post(ingest_jobs).layer(DefaultBodyLimit::max(ingest::MAX_BODY_BYTES)),
        )
}

#[derive(OpenApi)]
#[openapi(
    paths(super::list_jobs, super::list_job_filters),
    components(schemas(
        super::JobList,
        super::JobListing,
        super::JobFilters,
        super::JobSourceStatus,
        super::FilterValue
    )),
    tags((name = "jobs", description = "IT jobs collected by the crawler, read-only, open to everyone"))
)]
pub(crate) struct JobsApi;
