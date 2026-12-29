//! ChatGPT (Codex) gateway endpoints.

use axum::{
    body::Bytes,
    extract::{OriginalUri, Query, State},
    http::{HeaderMap, Method},
    response::Response,
};
use serde::Deserialize;

use crate::{
    api::gateway::{
        OPENAI_RESPONSES_URL,
        keys::authorize_gateway_key,
        models::{codex_models, subscriber_models},
        proxy::{proxy_request, strip_unsupported_codex_fields},
    },
    core::{ApiError, AppState},
    utils::provider_catalogue::AgentProvider,
};

pub async fn openai_responses(
    State(state): State<AppState>,
    OriginalUri(uri): OriginalUri,
    headers: HeaderMap,
    body: Bytes,
) -> Result<Response, ApiError> {
    let body = strip_unsupported_codex_fields(body);
    proxy_request(
        &state,
        AgentProvider::Chatgpt,
        OPENAI_RESPONSES_URL,
        Method::POST,
        &uri,
        &headers,
        body,
    )
    .await
}

#[derive(Deserialize)]
pub struct ModelsQuery {
    /// Only the Codex CLI sends this, with its own version.
    pub(crate) client_version: Option<String>,
}

/// Answers the Codex CLI in its own catalogue format and every other client in
/// OpenAI's public one.
pub async fn openai_models(
    State(state): State<AppState>,
    Query(query): Query<ModelsQuery>,
    headers: HeaderMap,
) -> Result<Response, ApiError> {
    let authorized = authorize_gateway_key(&state, &headers).await?;
    if let Some(client_version) = query.client_version {
        return codex_models(&state, authorized.into(), &client_version).await;
    }
    subscriber_models(&state, authorized.into(), AgentProvider::Chatgpt).await
}
