//! The key-authenticated ChatGPT and Claude model lists against a real
//! database. The upstream is a local fake that answers only for the connected
//! account's own token and lists fewer models than the current catalogue, so a
//! model the subscription lacks must not reach key clients. The Codex CLI is the
//! exception to the format: it gets ChatGPT's own answer, asked as its version.

use std::{
    sync::{Arc, Mutex},
    time::Instant,
};

use aes_gcm::{
    Aes256Gcm, Nonce,
    aead::{Aead, KeyInit},
};
use axum::{
    Json, Router,
    body::{Bytes, to_bytes},
    extract::{Query, State},
    http::{HeaderMap, HeaderValue, Method, StatusCode, header},
    response::Response,
    routing::{get, post},
};
use rand::RngCore;
use serde_json::{Value, json};
use sqlx::PgPool;
use tokio::{net::TcpListener, task::JoinHandle};
use uuid::Uuid;

use crate::{
    api::gateway::{
        catalogue::{CLAUDE_DOCS_CACHE, default_claude_model_catalogue},
        keys::hash_gateway_key,
        providers::{
            claude::claude_models,
            openai::{ModelsQuery, openai_models},
        },
        proxy::{GatewayUpstream, proxy_request_for_user},
        selection::GatewaySelection,
    },
    core::{AppConfig, AppState},
    utils::provider_catalogue::AgentProvider,
};

const GATEWAY_KEY: &str = "hw_live_subscriber_models_test_key_0123456789";

#[derive(Clone)]
struct FakeUpstream {
    /// Bearer tokens that reached a model list, in arrival order.
    tokens: Arc<Mutex<Vec<String>>>,
    claude_status: Arc<Mutex<StatusCode>>,
    /// The `client_version` of each ChatGPT model list.
    codex_versions: Arc<Mutex<Vec<String>>>,
    /// Every `originator` and `user-agent` value ChatGPT was sent, per request.
    introductions: Arc<Mutex<Vec<Vec<String>>>>,
}

impl FakeUpstream {
    fn record_introduction(&self, headers: &HeaderMap) {
        let values = ["originator", "user-agent"]
            .iter()
            .flat_map(|name| headers.get_all(*name))
            .map(|value| value.to_str().unwrap().to_owned())
            .collect();
        self.introductions.lock().unwrap().push(values);
    }
}

fn bearer(headers: &HeaderMap) -> String {
    headers
        .get(header::AUTHORIZATION)
        .and_then(|value| value.to_str().ok())
        .unwrap_or_default()
        .to_owned()
}

async fn chatgpt_models(
    State(fake): State<FakeUpstream>,
    Query(query): Query<ModelsQuery>,
    headers: HeaderMap,
) -> (StatusCode, [(&'static str, &'static str); 1], Json<Value>) {
    let etag = [("etag", "W/\"catalogue-1\"")];
    let token = bearer(&headers);
    fake.tokens.lock().unwrap().push(token.clone());
    fake.record_introduction(&headers);
    fake.codex_versions
        .lock()
        .unwrap()
        .push(query.client_version.unwrap_or_default());
    if token != "Bearer chatgpt-token" {
        return (StatusCode::UNAUTHORIZED, etag, Json(json!({})));
    }
    (
        StatusCode::OK,
        etag,
        Json(json!({ "models": [
            { "slug": "gpt-6.3-astra", "visibility": "list" },
            { "slug": "gpt-6-sol", "visibility": "list" },
            { "slug": "gpt-5.6-luna", "visibility": "list" },
            { "slug": "gpt-6-luna", "visibility": "hide" },
            { "slug": "retired-model", "visibility": "list" }
        ] })),
    )
}

async fn chatgpt_responses(State(fake): State<FakeUpstream>, headers: HeaderMap) -> Json<Value> {
    fake.record_introduction(&headers);
    Json(json!({}))
}

async fn openai_model_docs() -> &'static str {
    r#"
## Flagship models
- [GPT-6.3 Astra](/api/docs/models/gpt-6.3-astra.md): Current flagship
- [GPT-6.2 Sol](/api/docs/models/gpt-6.2-sol.md): Everyday model

## More models
- [GPT-5.6 Luna](/api/docs/models/gpt-5.6-luna.md): Previous generation
"#
}

async fn claude_models_upstream(
    State(fake): State<FakeUpstream>,
    headers: HeaderMap,
) -> (StatusCode, Json<Value>) {
    let token = bearer(&headers);
    fake.tokens.lock().unwrap().push(token.clone());
    let status = *fake.claude_status.lock().unwrap();
    if token != "Bearer claude-token" || status != StatusCode::OK {
        return (status, Json(json!({ "error": { "message": "no access" } })));
    }
    (
        StatusCode::OK,
        Json(json!({ "data": [
            { "id": "claude-sonnet-5-5", "display_name": "Claude Sonnet 5.5" },
            { "id": "claude-retired-3" }
        ] })),
    )
}

struct Harness {
    state: AppState,
    fake: FakeUpstream,
    server: JoinHandle<()>,
}

impl Drop for Harness {
    fn drop(&mut self) {
        self.server.abort();
    }
}

async fn add_connection(state: &AppState, user_id: Uuid, provider: &str, access_token: &str) {
    let id = Uuid::new_v4();
    sqlx::query(
        "INSERT INTO agent_connections (id, user_id, provider, status)
         VALUES ($1, $2, $3, 'connected')",
    )
    .bind(id)
    .bind(user_id)
    .bind(provider)
    .execute(&state.pool)
    .await
    .unwrap();
    let token = json!({ "access_token": access_token, "account_id": "account-1" });
    let cipher = Aes256Gcm::new_from_slice(&state.config.credential_encryption_key).unwrap();
    let mut nonce = [0_u8; 12];
    rand::rngs::OsRng.fill_bytes(&mut nonce);
    let ciphertext = cipher
        .encrypt(
            Nonce::from_slice(&nonce),
            serde_json::to_vec(&token).unwrap().as_ref(),
        )
        .unwrap();
    sqlx::query(
        "INSERT INTO agent_connection_credentials
         (connection_id, credential_ciphertext, credential_nonce)
         VALUES ($1, $2, $3)",
    )
    .bind(id)
    .bind(ciphertext)
    .bind(nonce.to_vec())
    .execute(&state.pool)
    .await
    .unwrap();
}

async fn start(pool: PgPool) -> Harness {
    // Codex docs are fetched from this harness for each request. Claude still
    // uses its process cache.
    let cache =
        CLAUDE_DOCS_CACHE.get_or_init(|| std::sync::RwLock::new((Instant::now(), Value::Null)));
    *cache.write().unwrap() = (Instant::now(), default_claude_model_catalogue());
    let fake = FakeUpstream {
        tokens: Arc::new(Mutex::new(Vec::new())),
        claude_status: Arc::new(Mutex::new(StatusCode::OK)),
        codex_versions: Arc::default(),
        introductions: Arc::default(),
    };
    let router = Router::new()
        .route("/codex/models", get(chatgpt_models))
        .route("/codex/responses", post(chatgpt_responses))
        .route("/openai-models.md", get(openai_model_docs))
        .route("/v1/models", get(claude_models_upstream))
        .with_state(fake.clone());
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{}", listener.local_addr().unwrap());
    let server = tokio::spawn(async move { axum::serve(listener, router).await.unwrap() });
    let config = AppConfig {
        chatgpt_codex_models_url: format!("{url}/codex/models"),
        claude_models_url: format!("{url}/v1/models?limit=1000"),
        openai_models_docs_url: Some(format!("{url}/openai-models.md")),
        ..AppConfig::default()
    };
    let state = AppState {
        config,
        http: reqwest::Client::new(),
        gateway_http: reqwest::Client::new(),
        pool,
    };
    let user_id = Uuid::new_v4();
    sqlx::query("INSERT INTO users (id, username, password_hash) VALUES ($1, $2, 'test-only')")
        .bind(user_id)
        .bind(user_id.simple().to_string())
        .execute(&state.pool)
        .await
        .unwrap();
    sqlx::query(
        "INSERT INTO gateway_keys (id, user_id, key_hash, last_four) VALUES ($1, $2, $3, $4)",
    )
    .bind(Uuid::new_v4())
    .bind(user_id)
    .bind(hash_gateway_key(GATEWAY_KEY))
    .bind("6789")
    .execute(&state.pool)
    .await
    .unwrap();
    add_connection(&state, user_id, "chatgpt", "chatgpt-token").await;
    add_connection(&state, user_id, "claude", "claude-token").await;
    Harness {
        state,
        fake,
        server,
    }
}

fn key_headers() -> HeaderMap {
    let mut headers = HeaderMap::new();
    headers.insert(
        header::AUTHORIZATION,
        HeaderValue::from_str(&format!("Bearer {GATEWAY_KEY}")).unwrap(),
    );
    headers
}

fn asked_by_codex(version: Option<&str>) -> Query<ModelsQuery> {
    Query(ModelsQuery {
        client_version: version.map(str::to_owned),
    })
}

async fn payload(response: Response) -> Value {
    assert_eq!(response.status(), StatusCode::OK);
    let body = to_bytes(response.into_body(), 1_000_000).await.unwrap();
    serde_json::from_slice(&body).unwrap()
}

async fn ids(response: Response) -> Vec<String> {
    payload(response).await["data"]
        .as_array()
        .unwrap()
        .iter()
        .map(|model| model["id"].as_str().unwrap().to_owned())
        .collect()
}

#[sqlx::test]
async fn chatgpt_key_lists_only_models_the_subscription_has(pool: PgPool) {
    let harness = start(pool).await;
    let response = openai_models(
        State(harness.state.clone()),
        asked_by_codex(None),
        key_headers(),
    )
    .await
    .unwrap();
    assert_eq!(ids(response).await, ["gpt-6.3-astra", "gpt-5.6-luna"]);
    assert_eq!(
        *harness.fake.codex_versions.lock().unwrap(),
        [harness.state.config.codex_client_version.clone()],
        "a client that is not Codex is asked for as the configured version"
    );
    assert_eq!(
        *harness.fake.tokens.lock().unwrap(),
        ["Bearer chatgpt-token"],
        "the list came from the subscriber's own account"
    );
}

#[sqlx::test]
async fn codex_gets_chatgpts_own_catalogue_for_its_version(pool: PgPool) {
    let harness = start(pool).await;
    let response = openai_models(
        State(harness.state.clone()),
        asked_by_codex(Some("9.8.7")),
        key_headers(),
    )
    .await
    .unwrap();
    assert_eq!(
        response.headers()[header::ETAG],
        "W/\"catalogue-1\"",
        "Codex compares it with x-models-etag"
    );
    let payload = payload(response).await;
    assert!(payload.get("data").is_none());
    assert_eq!(
        payload["models"],
        json!([
            { "slug": "gpt-6.3-astra", "visibility": "list" },
            { "slug": "gpt-6-sol", "visibility": "list" },
            { "slug": "gpt-5.6-luna", "visibility": "list" },
            { "slug": "gpt-6-luna", "visibility": "hide" },
            { "slug": "retired-model", "visibility": "list" }
        ]),
        "every entry as ChatGPT sent it"
    );
    assert_eq!(*harness.fake.codex_versions.lock().unwrap(), ["9.8.7"]);
    assert_eq!(
        *harness.fake.introductions.lock().unwrap(),
        [["codex_cli_rs", "codex_cli_rs/9.8.7"]]
    );
}

#[sqlx::test]
async fn unreadable_codex_version_falls_back_to_the_configured_one(pool: PgPool) {
    let harness = start(pool).await;
    let response = openai_models(
        State(harness.state.clone()),
        asked_by_codex(Some("1.2.3\r\nx: y")),
        key_headers(),
    )
    .await
    .unwrap();
    assert!(payload(response).await["models"].is_array());
    assert_eq!(
        *harness.fake.codex_versions.lock().unwrap(),
        [harness.state.config.codex_client_version.clone()]
    );
}

#[sqlx::test]
async fn codex_reaches_chatgpt_under_its_own_version_only(pool: PgPool) {
    let harness = start(pool).await;
    let user_id = sqlx::query_scalar("SELECT id FROM users")
        .fetch_one(&harness.state.pool)
        .await
        .unwrap();
    let url = harness
        .state
        .config
        .chatgpt_codex_models_url
        .replace("/models", "/responses");
    let configured = format!("codex_cli_rs/{}", harness.state.config.codex_client_version);
    for (originator, user_agent, expected) in [
        (
            Some("codex-tui"),
            "codex-tui/9.8.7 (Mac OS 26.4.0; arm64)",
            vec!["codex-tui", "codex-tui/9.8.7 (Mac OS 26.4.0; arm64)"],
        ),
        (
            None,
            "opencode/1.19.0",
            vec!["codex_cli_rs", "opencode/1.19.0", &configured],
        ),
    ] {
        let mut headers = key_headers();
        headers.insert(header::USER_AGENT, HeaderValue::from_static(user_agent));
        if let Some(originator) = originator {
            headers.insert("originator", HeaderValue::from_static(originator));
        }
        let response = proxy_request_for_user(
            &harness.state,
            GatewaySelection {
                key_id: None,
                user_id,
                connection_id: None,
                organization_id: None,
            },
            GatewayUpstream {
                provider: AgentProvider::Chatgpt,
                url: &url,
            },
            Method::POST,
            &axum::http::Uri::from_static("/"),
            &headers,
            Bytes::from_static(b"{}"),
        )
        .await
        .unwrap();
        assert_eq!(response.status(), StatusCode::OK);
        assert_eq!(
            harness.fake.introductions.lock().unwrap().pop().unwrap(),
            expected
        );
    }
}

#[sqlx::test]
async fn claude_key_lists_only_models_the_subscription_has(pool: PgPool) {
    let harness = start(pool).await;
    let response = claude_models(State(harness.state.clone()), key_headers())
        .await
        .unwrap();
    assert_eq!(ids(response).await, ["claude-sonnet-5-5"]);
    assert_eq!(
        *harness.fake.tokens.lock().unwrap(),
        ["Bearer claude-token"]
    );
}

#[sqlx::test]
async fn account_without_access_gets_an_error_not_the_catalogue(pool: PgPool) {
    let harness = start(pool).await;
    *harness.fake.claude_status.lock().unwrap() = StatusCode::FORBIDDEN;
    let response = claude_models(State(harness.state.clone()), key_headers())
        .await
        .unwrap();
    assert_ne!(response.status(), StatusCode::OK);
    let body = to_bytes(response.into_body(), 1_000_000).await.unwrap();
    let text = String::from_utf8_lossy(&body);
    assert!(
        !text.contains("claude-sonnet-5-5") && !text.contains("claude-opus"),
        "no catalogue fallback: {text}"
    );
}
