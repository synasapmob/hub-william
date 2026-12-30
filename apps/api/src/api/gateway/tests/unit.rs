#[test]
fn a_gemini_validation_link_must_be_googles_own_https_address() {
    use crate::api::gateway::providers::gemini_verification::gemini_validation_url;

    assert_eq!(
        gemini_validation_url(
            br#"{"ineligibleTiers":[{"reasonCode":"VALIDATION_REQUIRED",
                     "validationUrl":"https://accounts.google.com/signin/continue?sarp=1"}]}"#
        )
        .as_deref(),
        Some("https://accounts.google.com/signin/continue?sarp=1")
    );
    assert_eq!(
        gemini_validation_url(br#"{"validationUrl":"http://accounts.google.com/signin/continue"}"#),
        None
    );
    assert_eq!(
        gemini_validation_url(br#"{"validationUrl":"https://accounts.google.com.evil.test/x"}"#),
        None
    );
    assert_eq!(
        gemini_validation_url(br#"{"error":{"message":"Verify your account to continue."}}"#),
        None
    );
    assert_eq!(gemini_validation_url(b"not json"), None);
}

#[test]
fn gemini_verification_challenge_requires_an_explicit_provider_message() {
    use crate::api::gateway::providers::gemini_verification::gemini_verification_challenge;

    assert!(gemini_verification_challenge(
            br#"{"error":{"code":403,"message":"Verify your account to continue.","status":"PERMISSION_DENIED"}}"#
        ));
    assert!(gemini_verification_challenge(
        b"Please verify your account to continue."
    ));
    assert!(!gemini_verification_challenge(
            br#"{"error":{"message":"Project lacks model permission"},"debug":"Verify your account to continue."}"#
        ));
    assert!(!gemini_verification_challenge(
        br#"{"error":{"status":"PERMISSION_DENIED"}}"#
    ));
}

#[tokio::test]
async fn playground_gemini_disconnect_closes_upstream_without_waiting_for_next_chunk() {
    use axum::{Router, routing::get};
    use std::{sync::Arc, time::Duration};
    use tokio::{
        net::TcpListener,
        sync::{Mutex, mpsc},
    };
    use tokio_stream::wrappers::ReceiverStream;

    let (tx, rx) = mpsc::channel::<Result<axum::body::Bytes, std::io::Error>>(1);
    tx.send(Ok(axum::body::Bytes::from_static(
        b"data: {\"response\":{\"candidates\":[]}}\n\n",
    )))
    .await
    .unwrap();
    let receiver = Arc::new(Mutex::new(Some(rx)));
    let server = Router::new().route(
        "/stream",
        get(move || {
            let receiver = receiver.clone();
            async move {
                axum::body::Body::from_stream(ReceiverStream::new(
                    receiver.lock().await.take().unwrap(),
                ))
            }
        }),
    );
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{}/stream", listener.local_addr().unwrap());
    let task = tokio::spawn(async move { axum::serve(listener, server).await.unwrap() });
    let upstream = reqwest::get(url).await.unwrap();
    let response = crate::api::gateway::providers::gemini::gemini_upstream_response(
        upstream,
        crate::api::gateway::providers::gemini::GeminiOperation::StreamGenerate,
        true,
    )
    .await
    .unwrap();
    drop(response);
    tokio::time::timeout(Duration::from_secs(2), tx.closed())
        .await
        .expect("cancel must drop the upstream stream");
    task.abort();
}

use axum::{
    body::Bytes,
    http::{HeaderMap, HeaderValue},
};
use base64::{Engine, engine::general_purpose::URL_SAFE_NO_PAD};
use serde_json::{Value, json};
use uuid::Uuid;

use crate::utils::provider_catalogue::AgentProvider;

use crate::api::gateway::catalogue::{
    default_claude_model_catalogue, default_openai_model_catalogue,
    filter_live_chat_model_catalogue, filter_live_chat_model_response, intersect_live_catalogue,
    parse_claude_models_markdown, parse_openai_models_markdown,
};
use crate::api::gateway::keys::hash_gateway_key;
use crate::api::gateway::models::is_release_version;
use crate::api::gateway::providers::gemini::{
    GeminiOperation, GeminiSseTransformer, antigravity_model_id, gemini_code_assist_request,
    gemini_model_catalogue, gemini_upstream_disposition, parse_gemini_operation,
    unwrap_gemini_response,
};
use crate::api::gateway::proxy::may_send_again;
use crate::api::gateway::proxy::{
    UpstreamDisposition, chatgpt_account_id, codex_client_headers, ensure_claude_billing_header,
    grok_proxy_headers, is_codex_client, merged_anthropic_beta, retry_delay,
    should_retry_same_candidate, strip_unsupported_codex_fields, upstream_disposition,
};
use crate::api::gateway::rate_limit::{
    body_preview, cooldown_for, rate_limit_retry, requested_delay,
};
use crate::api::gateway::usage::{
    MAX_USAGE_PAYLOAD_BYTES, TokenUsage, UsageObserver, quota_snapshot,
};

#[test]
fn codex_clients_are_told_apart_by_name_and_version() {
    let headers = |originator: Option<&str>, user_agent: &str| {
        let mut headers = HeaderMap::new();
        if let Some(originator) = originator {
            headers.insert("originator", HeaderValue::from_str(originator).unwrap());
        }
        headers.insert("user-agent", HeaderValue::from_str(user_agent).unwrap());
        headers
    };
    for (originator, user_agent) in [
        (
            "codex_cli_rs",
            "codex_cli_rs/0.180.0 (Mac OS 26.4.0; arm64)",
        ),
        ("codex-tui", "codex-tui/0.180.0 (Mac OS 26.4.0; arm64)"),
        ("codex_exec", "codex_exec/0.181.0 (Linux; x86_64)"),
        (
            "Codex Desktop",
            "Codex Desktop/0.180.0 (Mac OS 26.4.0; arm64)",
        ),
    ] {
        assert!(
            is_codex_client(&headers(Some(originator), user_agent)),
            "{user_agent}"
        );
    }
    assert!(is_codex_client(&codex_client_headers("0.180.0").unwrap()));

    assert!(!is_codex_client(&HeaderMap::new()));
    assert!(!is_codex_client(&headers(None, "codex-tui/0.180.0")));
    assert!(!is_codex_client(&headers(Some("codex-tui"), "curl/8.7.1")));
    assert!(!is_codex_client(&headers(
        Some("opencode"),
        "opencode/1.19.0"
    )));
}

#[test]
fn only_plain_release_versions_are_passed_upstream() {
    for version in ["0.180.0", "1.0.0", "0.0.0"] {
        assert!(is_release_version(version), "{version}");
    }
    for version in [
        "",
        "0.180",
        "0.180.0-alpha.1",
        "0.180.0.1",
        "a.b.c",
        "+1.2.3",
        "1..3",
    ] {
        assert!(!is_release_version(version), "{version}");
    }
    assert!(!is_release_version(&format!("1.2.{}", "3".repeat(40))));
}

#[test]
fn usage_observer_reads_split_responses_event_without_counting_partial_streams() {
    let mut observer = UsageObserver::new(AgentProvider::Chatgpt, true);
    observer.push(
        b"data: {\"type\":\"response.completed\",\"response\":{\"usage\":{\"input_tokens\":12,",
    );
    observer.push(b"\"output_tokens\":7,\"input_tokens_details\":{\"cached_tokens\":3}}}}\n\n");
    assert_eq!(
        observer.finish_with_completion().1,
        Some(TokenUsage {
            input_tokens: Some(12),
            output_tokens: Some(7),
            cached_tokens: Some(3),
        })
    );

    let mut incomplete = UsageObserver::new(AgentProvider::Chatgpt, true);
    incomplete
        .push(b"data: {\"type\":\"response.in_progress\",\"usage\":{\"input_tokens\":12}}\n\n");
    assert_eq!(incomplete.finish_with_completion().1, None);
}

#[test]
fn usage_observer_includes_claude_cached_input_and_final_output() {
    let mut observer = UsageObserver::new(AgentProvider::Claude, true);
    observer.push(b"data: {\"type\":\"message_start\",\"message\":{\"usage\":{\"input_tokens\":5,\"cache_read_input_tokens\":20,\"cache_creation_input_tokens\":10,\"output_tokens\":1}}}\n\n");
    observer.push(b"data: {\"type\":\"message_delta\",\"delta\":{\"stop_reason\":\"end_turn\"},\"usage\":{\"output_tokens\":8}}\n\n");
    observer.push(b"data: {\"type\":\"message_stop\"}\n\n");
    assert_eq!(
        observer.finish_with_completion().1,
        Some(TokenUsage {
            input_tokens: Some(35),
            output_tokens: Some(8),
            cached_tokens: Some(20),
        })
    );
}

#[test]
fn usage_observer_counts_claude_turns_that_call_a_tool() {
    let usage = Some(TokenUsage {
        input_tokens: Some(5),
        output_tokens: Some(8),
        cached_tokens: None,
    });

    let mut streamed = UsageObserver::new(AgentProvider::Claude, true);
    streamed.push(b"data: {\"type\":\"message_start\",\"message\":{\"usage\":{\"input_tokens\":5,\"output_tokens\":1}}}\n\n");
    streamed.push(b"data: {\"type\":\"message_delta\",\"delta\":{\"stop_reason\":\"tool_use\"},\"usage\":{\"output_tokens\":8}}\n\n");
    streamed.push(b"data: {\"type\":\"message_stop\"}\n\n");
    assert_eq!(streamed.finish_with_completion(), (true, usage));

    let mut json = UsageObserver::new(AgentProvider::Claude, false);
    json.push(br#"{"type":"message","stop_reason":"tool_use","usage":{"input_tokens":5,"output_tokens":8}}"#);
    assert_eq!(json.finish_with_completion(), (true, usage));
}

#[test]
fn usage_observer_reads_gemini_metadata_and_bounded_json() {
    let mut observer = UsageObserver::new(AgentProvider::Gemini, true);
    observer.push(b"data: {\"response\":{\"candidates\":[{\"finishReason\":\"STOP\"}],\"usageMetadata\":{\"promptTokenCount\":10,\"totalTokenCount\":18,\"candidatesTokenCount\":5,\"cachedContentTokenCount\":4}}}\n\n");
    assert_eq!(
        observer.finish_with_completion().1,
        Some(TokenUsage {
            input_tokens: Some(10),
            output_tokens: Some(8),
            cached_tokens: Some(4),
        })
    );

    let mut oversized = UsageObserver::new(AgentProvider::Grok, false);
    oversized.push(b"{");
    oversized.push(&vec![b'x'; MAX_USAGE_PAYLOAD_BYTES]);
    assert!(oversized.pending.is_empty());
    assert_eq!(oversized.finish_with_completion().1, None);
}

#[test]
fn usage_observer_requires_provider_completion_not_just_stream_end() {
    let mut failed_response = UsageObserver::new(AgentProvider::Chatgpt, true);
    failed_response.push(b"data: {\"type\":\"response.incomplete\"}\n\ndata: [DONE]\n\n");
    assert_eq!(failed_response.finish_with_completion(), (false, None));

    let mut partial_gemini = UsageObserver::new(AgentProvider::Gemini, true);
    partial_gemini.push(b"data: {\"response\":{\"usageMetadata\":{\"promptTokenCount\":12}}}\n\n");
    assert_eq!(partial_gemini.finish_with_completion(), (false, None));

    let mut limited_claude = UsageObserver::new(AgentProvider::Claude, true);
    limited_claude.push(b"data: {\"type\":\"message_delta\",\"delta\":{\"stop_reason\":\"max_tokens\"}}\n\ndata: {\"type\":\"message_stop\"}\n\n");
    assert_eq!(limited_claude.finish_with_completion(), (false, None));

    let mut completed_chat = UsageObserver::new(AgentProvider::Deepseek, true);
    completed_chat.push(b"data: {\"choices\":[{\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n");
    assert_eq!(completed_chat.finish_with_completion(), (true, None));
}

#[test]
fn gateway_key_hash_does_not_store_the_plaintext() {
    let key = "hw_live_test-secret-that-is-long-enough";
    let hash = hash_gateway_key(key);
    assert_ne!(hash, key.as_bytes());
    assert_eq!(hash.len(), 32);
}

#[test]
fn codex_subscription_requests_drop_the_unsupported_output_limit() {
    let body =
        Bytes::from_static(br#"{"model":"gpt-5.6-sol","input":"hello","max_output_tokens":32000}"#);
    let normalized = strip_unsupported_codex_fields(body);
    let payload: serde_json::Value = serde_json::from_slice(&normalized).unwrap();

    assert_eq!(payload["model"], "gpt-5.6-sol");
    assert_eq!(payload["input"], "hello");
    assert!(payload.get("max_output_tokens").is_none());
}

#[test]
fn grok_proxy_headers_match_the_current_subscription_contract() {
    let body = Bytes::from_static(br#"{"model":"grok-4.6","input":"hello"}"#);
    let headers = grok_proxy_headers("1.0.30", &body, true);

    assert_eq!(headers["x-xai-token-auth"], "xai-grok-cli");
    assert_eq!(headers["x-authenticateresponse"], "authenticate-response");
    assert_eq!(headers["x-grok-client-identifier"], "hub-william");
    assert_eq!(headers["x-grok-client-mode"], "headless");
    assert_eq!(headers["x-grok-client-version"], "1.0.30");
    assert_eq!(headers["x-grok-model-override"], "grok-4.6");
    assert_eq!(headers["x-grok-conv-id"], headers["x-grok-session-id"]);
    assert!(Uuid::parse_str(headers["x-grok-req-id"].to_str().unwrap()).is_ok());
}

#[test]
fn claude_oauth_beta_is_preserved_without_duplication() {
    let mut headers = HeaderMap::new();
    headers.insert(
        "anthropic-beta",
        HeaderValue::from_static("prompt-caching-2024-07-31"),
    );
    let merged = merged_anthropic_beta(&headers);
    let text = merged.to_str().unwrap();
    assert!(text.contains("prompt-caching-2024-07-31"));
    assert!(text.contains("claude-code-20250219"));
    assert!(text.contains("oauth-2025-04-20"));

    headers.insert(
        "anthropic-beta",
        HeaderValue::from_static("oauth-2025-04-20"),
    );
    let merged = merged_anthropic_beta(&headers);
    let text = merged.to_str().unwrap();
    assert!(text.contains("claude-code-20250219"));
    assert!(text.contains("oauth-2025-04-20"));
    assert_eq!(text.matches("oauth-2025-04-20").count(), 1);
}

#[test]
fn claude_billing_header_is_injected_into_system_prompt() {
    let empty_body = Bytes::from_static(br#"{"model":"claude-opus-5","messages":[]}"#);
    let with_billing = ensure_claude_billing_header(empty_body, "2.1.223");
    let parsed: Value = serde_json::from_slice(&with_billing).unwrap();
    let system_arr = parsed["system"].as_array().unwrap();
    assert!(
        system_arr[0]["text"]
            .as_str()
            .unwrap()
            .contains("x-anthropic-billing-header: cc_version=2.1.223.bd6; cc_entrypoint=sdk-cli;")
    );

    let string_body = Bytes::from_static(
        br#"{"model":"claude-opus-5","system":"You are helpful.","messages":[]}"#,
    );
    let with_billing = ensure_claude_billing_header(string_body, "2.1.223");
    let parsed: Value = serde_json::from_slice(&with_billing).unwrap();
    let system_str = parsed["system"].as_str().unwrap();
    assert!(system_str.starts_with(
            "x-anthropic-billing-header: cc_version=2.1.223.bd6; cc_entrypoint=sdk-cli;\n\nYou are helpful."
        ));
}

#[test]
fn chatgpt_account_id_can_be_read_from_trusted_token_claims() {
    let claims = json!({
        "https://api.openai.com/auth.chatgpt_account_id": "account-123"
    });
    let jwt = format!(
        "header.{}.signature",
        URL_SAFE_NO_PAD.encode(serde_json::to_vec(&claims).unwrap())
    );
    assert_eq!(
        chatgpt_account_id(&json!({ "access_token": jwt })),
        Some("account-123".to_owned())
    );
}

#[test]
fn a_rate_limited_pool_rests_a_minute_unless_the_provider_asked_for_another_wait() {
    use chrono::Duration;

    assert_eq!(cooldown_for(None).num_seconds(), 60);
    assert_eq!(cooldown_for(Some(Duration::seconds(34))).num_seconds(), 34);
    // A delay of zero still rests the pool for a moment.
    assert_eq!(cooldown_for(Some(Duration::zero())).num_seconds(), 1);
    // A provider that asks for more than the default is believed, up to half an hour.
    assert_eq!(cooldown_for(Some(Duration::minutes(10))).num_minutes(), 10);
    assert_eq!(cooldown_for(Some(Duration::hours(5))).num_minutes(), 30);
}

#[test]
fn a_429_is_retried_twice_unless_the_provider_asked_for_a_long_wait_or_it_was_a_probe() {
    use chrono::Duration;

    let wait = |asked: Option<Duration>, retries_done: usize, probe: bool| {
        rate_limit_retry(asked, retries_done, probe).map(|wait| wait.as_millis())
    };

    // Two retries after the first send, each waiting longer than the last (±20%).
    assert!((400..=600).contains(&wait(None, 0, false).unwrap()));
    assert!((800..=1_200).contains(&wait(None, 1, false).unwrap()));
    assert_eq!(wait(None, 2, false), None, "three sends in all");
    // A probe is a single call.
    assert_eq!(wait(None, 0, true), None);
    // A short ask is waited out; a long one is believed, not asked again.
    assert_eq!(
        wait(Some(Duration::milliseconds(1_500)), 0, false),
        Some(1_500)
    );
    assert_eq!(wait(Some(Duration::seconds(7)), 0, false), None);
}

#[test]
fn a_429_retry_goes_to_the_same_account_only_while_the_budget_leaves_one_for_each_other_account() {
    // One account may use the whole of its three sends.
    assert!(may_send_again(3, 1, 1, 0, 1));
    assert!(may_send_again(3, 2, 2, 0, 1));
    assert!(
        !may_send_again(3, 4, 4, 0, 1),
        "the budget of four is spent"
    );
    // With three accounts the budget is four sends: the first account may retry
    // once, then must leave a send for each of the others.
    assert!(may_send_again(3, 1, 1, 0, 3));
    assert!(!may_send_again(3, 2, 2, 0, 3));
}

#[test]
fn the_providers_own_retry_delay_is_read_from_its_header_and_error_details() {
    use axum::http::{HeaderMap, HeaderValue, header::RETRY_AFTER};

    let millis = |headers: &HeaderMap, body: &[u8]| {
        requested_delay(headers, body).map(|delay| delay.num_milliseconds())
    };
    let none = HeaderMap::new();
    let mut retry_after = HeaderMap::new();
    retry_after.insert(RETRY_AFTER, HeaderValue::from_static("34"));

    assert_eq!(millis(&retry_after, b""), Some(34_000));
    assert_eq!(
        millis(
            &none,
            br#"{"error":{"code":429,"status":"RESOURCE_EXHAUSTED","details":[
                {"@type":"type.googleapis.com/google.rpc.RetryInfo","retryDelay":"1.5s"}]}}"#
        ),
        Some(1_500)
    );
    assert_eq!(
        millis(
            &none,
            br#"{"error":{"details":[
                {"@type":"type.googleapis.com/google.rpc.ErrorInfo",
                 "metadata":{"quotaResetDelay":"2m30.5s"}}]}}"#
        ),
        Some(150_500)
    );
    assert_eq!(
        millis(&none, br#"{"error":{"details":[{"retryDelay":"250ms"}]}}"#),
        Some(250)
    );
    // The longest ask wins, whether it is the header or a detail.
    assert_eq!(
        millis(
            &retry_after,
            br#"{"error":{"details":[{"retryDelay":"90s"},{"retryDelay":"5s"}]}}"#
        ),
        Some(90_000)
    );
    // Nothing usable means the provider did not say.
    assert_eq!(millis(&none, b"not json"), None);
    assert_eq!(millis(&none, br#"{"error":{"message":"slow down"}}"#), None);
    assert_eq!(
        millis(
            &none,
            br#"{"error":{"details":[{"retryDelay":"soon"},{"retryDelay":"12"}]}}"#
        ),
        None
    );
}

#[test]
fn a_log_preview_is_one_short_line() {
    assert_eq!(
        body_preview(b"{\n  \"error\": {\n    \"code\": 429\n  }\n}"),
        r#"{ "error": { "code": 429 } }"#
    );
    assert_eq!(body_preview(&[b'x'; 1_000]).len(), 300);
    assert_eq!(body_preview(b""), "");
}

#[test]
fn upstream_authentication_and_rate_limits_advance_to_the_next_pool() {
    assert_eq!(
        upstream_disposition(axum::http::StatusCode::UNAUTHORIZED),
        UpstreamDisposition::Reauthorize
    );
    assert_eq!(
        upstream_disposition(axum::http::StatusCode::TOO_MANY_REQUESTS),
        UpstreamDisposition::RateLimit
    );
    assert_eq!(
        upstream_disposition(axum::http::StatusCode::BAD_REQUEST),
        UpstreamDisposition::Return
    );
}

#[test]
fn gemini_forbidden_is_account_failover_without_changing_other_client_errors() {
    use axum::http::StatusCode;

    assert_eq!(
        gemini_upstream_disposition(StatusCode::FORBIDDEN),
        UpstreamDisposition::NextPool
    );
    assert_eq!(
        upstream_disposition(StatusCode::FORBIDDEN),
        UpstreamDisposition::Return
    );
    assert_eq!(
        gemini_upstream_disposition(StatusCode::BAD_REQUEST),
        UpstreamDisposition::Return
    );
    assert_eq!(
        gemini_upstream_disposition(StatusCode::UNAUTHORIZED),
        UpstreamDisposition::Reauthorize
    );
}

#[test]
fn transient_upstream_statuses_are_retried_before_returning_to_the_client() {
    for status in [
        axum::http::StatusCode::REQUEST_TIMEOUT,
        axum::http::StatusCode::INTERNAL_SERVER_ERROR,
        axum::http::StatusCode::BAD_GATEWAY,
        axum::http::StatusCode::SERVICE_UNAVAILABLE,
        axum::http::StatusCode::GATEWAY_TIMEOUT,
    ] {
        assert_eq!(
            upstream_disposition(status),
            UpstreamDisposition::RetryTransient
        );
    }
}

#[test]
fn transient_retries_preserve_attempts_for_remaining_candidates() {
    assert!(should_retry_same_candidate(1, 1, 0, 3));
    assert!(!should_retry_same_candidate(2, 2, 0, 3));
    assert!(!should_retry_same_candidate(3, 1, 1, 3));
    assert!(!should_retry_same_candidate(4, 1, 2, 3));

    assert!(should_retry_same_candidate(1, 1, 0, 1));
    assert!(should_retry_same_candidate(2, 2, 0, 1));
    assert!(should_retry_same_candidate(3, 3, 0, 1));
    assert!(!should_retry_same_candidate(4, 4, 0, 1));
}

#[test]
fn retry_backoff_is_bounded_and_honors_short_retry_after_values() {
    let first = retry_delay(1, None);
    assert!((400..=600).contains(&first.as_millis()));

    let third = retry_delay(3, None);
    assert!((1_600..=2_000).contains(&third.as_millis()));

    let mut headers = HeaderMap::new();
    headers.insert("retry-after", HeaderValue::from_static("1"));
    assert!(retry_delay(1, Some(&headers)).as_millis() >= 1_000);
    headers.insert("retry-after", HeaderValue::from_static("60"));
    assert_eq!(retry_delay(1, Some(&headers)).as_millis(), 2_000);
}

#[test]
fn gemini_native_requests_are_wrapped_for_code_assist() {
    let wrapped = gemini_code_assist_request(
        "gemini-3.8-flash-medium",
        "project-123",
        GeminiOperation::Generate,
        &json!({"contents": [{"role": "user", "parts": [{"text": "Hi"}]}]}),
    );
    assert_eq!(wrapped["model"], "gemini-3.8-flash-medium");
    assert_eq!(wrapped["project"], "project-123");
    assert_eq!(wrapped["request"]["contents"][0]["role"], "user");
    assert!(
        wrapped["requestId"]
            .as_str()
            .is_some_and(|request_id| request_id.starts_with("agent/"))
    );
    assert_eq!(wrapped["userAgent"], "antigravity");
    assert_eq!(wrapped["requestType"], "agent");
}

#[test]
fn gemini_native_base_models_map_to_current_agy_effort_ids() {
    assert_eq!(
        antigravity_model_id(
            "gemini-4-argon",
            &json!({"generationConfig": {"thinkingConfig": {"thinkingBudget": -1}}})
        ),
        "gemini-4-argon-high"
    );
    assert_eq!(
        antigravity_model_id(
            "gemini-4-argon",
            &json!({"generationConfig": {"thinkingConfig": {"thinkingBudget": 4000}}})
        ),
        "gemini-4-argon-medium"
    );
    assert_eq!(
        antigravity_model_id(
            "gemini-4-argon",
            &json!({"generationConfig": {"thinkingConfig": {"thinkingBudget": 1000}}})
        ),
        "gemini-4-argon-low"
    );
    assert_eq!(
        antigravity_model_id(
            "gemini-3.8-flash",
            &json!({"generationConfig": {"thinkingConfig": {"thinkingBudget": -1}}})
        ),
        "gemini-3.8-flash-high"
    );
    assert_eq!(
        antigravity_model_id(
            "gemini-3.8-flash",
            &json!({"generationConfig": {"thinkingConfig": {"thinkingBudget": 4000}}})
        ),
        "gemini-3.8-flash-medium"
    );
    assert_eq!(
        antigravity_model_id(
            "gemini-3.8-flash",
            &json!({"generationConfig": {"thinkingConfig": {"thinkingBudget": 1000}}})
        ),
        "gemini-3.8-flash-low"
    );
    assert_eq!(
        antigravity_model_id("gemini-3.1-pro-preview-customtools", &json!({})),
        "gemini-3.1-pro-high"
    );
    assert_eq!(
        antigravity_model_id(
            "gemini-3.1-pro-preview",
            &json!({"generationConfig": {"thinkingConfig": {"thinkingBudget": 1024}}})
        ),
        "gemini-3.1-pro-low"
    );
}

#[test]
fn gemini_model_catalogue_offers_every_named_chat_model_of_the_account() {
    let mut payload = json!({
        "models": {
            "gemini-3.8-flash-high": {"displayName": "Gemini 3.8 Flash (High)"},
            "gemini-3.7-flash-medium": {"displayName": "Gemini 3.7 Flash (Medium)"},
            "gemini-3.6-flash-low": {"displayName": "Gemini 3.6 Flash (Low)", "isInternal": true},
            "gemini-2.5-pro": {"displayName": "Gemini 2.5 Pro"},
            "gemini-9-fixture-high": {"displayName": "Gemini 9 Fixture (High)"},
            "gemini-8-fixture-high": {"displayName": "Gemini 8 Fixture (High)"},
            "gemini-9-image": {"displayName": "Gemini 9 Image"},
            "tab_fixture": {"displayName": "Tab"},
            "gemini-9-unnamed": {}
        },
        "deprecatedModelIds": {"gemini-8-fixture-high": {"newModelId": "gemini-9-fixture-high"}}
    });
    let ids = |payload: &Value| {
        let catalogue = gemini_model_catalogue(payload);
        assert_eq!(catalogue["object"], "list");
        catalogue["data"]
            .as_array()
            .unwrap()
            .iter()
            .map(|model| model["id"].as_str().unwrap().to_owned())
            .collect::<Vec<_>>()
    };
    assert_eq!(
        ids(&payload),
        [
            "gemini-3.8-flash-high",
            "gemini-3.7-flash-medium",
            "gemini-9-fixture-high"
        ]
    );

    // Google's own picker leads when the answer describes it, and a model that is
    // neither there nor in the reviewed catalogue is not a chat model.
    payload["models"]["gemini-9-helper"] = json!({"displayName": "Helper"});
    payload["agentModelSorts"] = json!([{
        "displayName": "Recommended",
        "groups": [{"modelIds": ["gemini-9-fixture-high", "gemini-3.7-flash-medium"]}]
    }]);
    assert_eq!(
        ids(&payload),
        [
            "gemini-9-fixture-high",
            "gemini-3.7-flash-medium",
            "gemini-3.8-flash-high"
        ]
    );
    assert!(ids(&json!({})).is_empty());
}

#[test]
fn gemini_route_parser_accepts_only_native_content_operations() {
    assert!(matches!(
        parse_gemini_operation("gemini-3.1-pro-preview:generateContent"),
        Ok(("gemini-3.1-pro-preview", GeminiOperation::Generate))
    ));
    assert!(parse_gemini_operation("gemini-3.1-pro-preview:delete").is_err());
    assert!(parse_gemini_operation("nested/model:generateContent").is_err());
}

#[test]
fn gemini_code_assist_responses_are_unwrapped_for_agy() {
    let response = unwrap_gemini_response(json!({
        "response": {"candidates": [], "usageMetadata": {"promptTokenCount": 2}},
        "traceId": "trace-123"
    }));
    assert_eq!(response["responseId"], "trace-123");
    assert_eq!(response["usageMetadata"]["promptTokenCount"], 2);
}

#[test]
fn gemini_sse_transformer_handles_split_events() {
    let mut transformer = GeminiSseTransformer::default();
    assert!(
        transformer
            .push(br#"data: {"response":{"candidates"#)
            .is_empty()
    );
    let output = transformer.push(b"\":[]},\"traceId\":\"trace-1\"}\n\n");
    let text = String::from_utf8(output.to_vec()).unwrap();
    assert!(text.contains(r#""responseId":"trace-1""#));
    assert!(!text.contains(r#""response":{"#));
}

#[test]
fn gemini_sse_transformer_normalizes_crlf_event_boundaries() {
    let mut transformer = GeminiSseTransformer::default();
    let output = transformer
        .push(b"data: {\"response\":{\"candidates\":[]},\"traceId\":\"trace-1\"}\r\n\r\n");
    let text = String::from_utf8(output.to_vec()).unwrap();
    assert!(!text.contains('\r'));
    assert!(text.ends_with("\n\n"));
}

#[test]
fn default_openai_model_catalogue_includes_current_rollout_models() {
    let catalogue = default_openai_model_catalogue();
    assert_eq!(catalogue["object"], "list");
    let models = catalogue["data"].as_array().unwrap();
    assert_eq!(models.len(), 6);
    assert_eq!(models[0]["id"], "gpt-6-astra");
    assert_eq!(models[1]["id"], "gpt-6-sol");
    assert_eq!(models[2]["id"], "gpt-6-luna");
    assert_eq!(models[3]["id"], "gpt-5.6-sol");
    assert_eq!(models[4]["id"], "gpt-5.6-terra");
    assert_eq!(models[5]["id"], "gpt-5.6-luna");
}

#[test]
fn subscriber_catalogue_keeps_only_models_the_account_lists() {
    let current = default_openai_model_catalogue();
    let live = json!({ "models": [
            { "slug": "gpt-6-sol", "visibility": "list" },
            { "slug": "gpt-5.6-luna" },
            { "slug": "gpt-6-luna", "visibility": "hide" },
            { "slug": "gpt-6-astra", "active": false },
            { "slug": "legacy-model" }
        ] });
    let filtered = intersect_live_catalogue(&current, &live).unwrap();
    let ids: Vec<&str> = filtered["data"]
        .as_array()
        .unwrap()
        .iter()
        .map(|model| model["id"].as_str().unwrap())
        .collect();
    assert_eq!(ids, ["gpt-6-sol", "gpt-5.6-luna"]);
    assert_eq!(filtered["object"], "list");
}

#[test]
fn subscriber_catalogue_keeps_current_metadata_for_claude_models() {
    let current = default_claude_model_catalogue();
    let live = json!({ "data": [{ "id": "claude-sonnet-5-5" }, { "id": "claude-old" }] });
    let filtered = intersect_live_catalogue(&current, &live).unwrap();
    let models = filtered["data"].as_array().unwrap();
    assert_eq!(models.len(), 1);
    assert_eq!(models[0]["id"], "claude-sonnet-5-5");
    assert_eq!(models[0]["capabilities"]["effort"]["supported"], true);
}

#[test]
fn subscriber_catalogue_is_empty_when_the_account_lists_nothing_current() {
    let current = default_claude_model_catalogue();
    let filtered = intersect_live_catalogue(&current, &json!({ "data": [] })).unwrap();
    assert!(filtered["data"].as_array().unwrap().is_empty());
    assert!(intersect_live_catalogue(&current, &json!({})).is_err());
}

#[test]
fn default_claude_model_catalogue_includes_current_models_and_sonnet_effort() {
    let catalogue = default_claude_model_catalogue();
    assert_eq!(catalogue["object"], "list");
    let models = catalogue["data"].as_array().unwrap();
    assert_eq!(models.len(), 4);
    assert_eq!(models[0]["id"], "claude-fable-5-2");
    assert_eq!(models[0]["display_name"], "Claude Fable 5.2");
    assert_eq!(models[0]["capabilities"]["effort"]["supported"], true);
    assert_eq!(models[1]["id"], "claude-opus-5-5");
    assert_eq!(models[1]["display_name"], "Claude Opus 5.5");
    assert_eq!(models[1]["capabilities"]["effort"]["supported"], true);
    assert_eq!(models[2]["id"], "claude-sonnet-5-5");
    assert_eq!(models[2]["capabilities"]["effort"]["supported"], true);
    assert_eq!(models[3]["id"], "claude-haiku-5-5");
    assert_eq!(models[3]["capabilities"]["effort"]["supported"], true);
}

#[test]
fn parse_claude_models_markdown_extracts_models_and_effort() {
    let markdown = r#"
# Models overview

## Latest models

If you're unsure which model to use, start with Claude Opus 5.5.

| Feature | Claude Fable 5.2 | Claude Opus 5.5 | Claude Sonnet 5.5 | Claude Haiku 5.5 |
| :--- | :--- | :--- | :--- | :--- |
| Claude API ID | `claude-fable-5-2` | `claude-opus-5-5` | `claude-sonnet-5-5` | `claude-haiku-5-5` |
| [Default effort](https://platform.claude.com/effort) | `high` | `medium` | `high` | `medium` |
| Claude API alias | `claude-fable-5-2` | `claude-opus-5-5` | `claude-sonnet-5-5` | `claude-haiku-5-5` |

## All models

| Model | Capabilities: Context window | Capabilities: Max output |
| :--- | :--- | :--- |
| [Claude Fable 5.1](https://platform.claude.com/docs/en/models/fable-5-1/overview) | 1M tokens | 128K tokens |
"#;
    let parsed = parse_claude_models_markdown(markdown).unwrap();
    assert_eq!(parsed["object"], "list");
    let models = parsed["data"].as_array().unwrap();
    assert_eq!(models.len(), 4);
    assert_eq!(models[0]["id"], "claude-fable-5-2");
    assert_eq!(models[0]["display_name"], "Claude Fable 5.2");
    assert_eq!(models[0]["capabilities"]["effort"]["supported"], true);
    assert_eq!(models[1]["id"], "claude-opus-5-5");
    assert_eq!(models[1]["display_name"], "Claude Opus 5.5");
    assert_eq!(models[1]["capabilities"]["effort"]["supported"], true);
    assert_eq!(models[3]["id"], "claude-haiku-5-5");
    assert_eq!(models[3]["display_name"], "Claude Haiku 5.5");
    assert_eq!(models[3]["capabilities"]["effort"]["supported"], true);
}

#[test]
fn parse_claude_models_markdown_finds_the_table_under_any_heading() {
    for heading in ["## Compare models", "## Latest models", "## Models"] {
        let markdown = format!(
            r#"
{heading}

| Feature | Claude Fable 5.2 | Claude Haiku 4.5 |
| :--- | :--- | :--- |
| Claude API ID | `claude-fable-5-2` | `claude-haiku-4-5-20251001` |
| [Default effort](https://platform.claude.com/effort) | `high` | Not supported |
"#
        );
        let parsed = parse_claude_models_markdown(&markdown).unwrap();
        let models = parsed["data"].as_array().unwrap();
        assert_eq!(models.len(), 2, "{heading}");
        assert_eq!(models[0]["id"], "claude-fable-5-2", "{heading}");
        assert_eq!(models[1]["id"], "claude-haiku-4-5-20251001", "{heading}");
        assert!(models[1].get("capabilities").is_none(), "{heading}");
    }
}

#[test]
fn parse_claude_models_markdown_is_none_without_the_api_id_row() {
    let markdown = r#"
## Latest models

| Feature | Claude Fable 5.2 |
| :--- | :--- |
| Context window | 1M tokens |
"#;
    assert!(parse_claude_models_markdown(markdown).is_none());
}

#[test]
fn parse_openai_models_markdown_reads_current_model_sections() {
    let markdown = r#"
## Flagship models

- [GPT-6.3 Astra](/api/docs/models/gpt-6.3-astra.md): Flagship model
- [GPT-6.2 Sol](/api/docs/models/gpt-6.2-sol.md): Everyday model
- [GPT-6.1 Terra](/api/docs/models/gpt-6.1-terra.md): Fast model
- [GPT-6 Luna](/api/docs/models/gpt-6-luna.md): Efficient model

## More models

- [GPT-6.2 Astra](/api/docs/models/gpt-6.2-astra.md): Previous flagship
- [GPT-6 Astra](/api/docs/models/gpt-6-astra.md): Previous flagship
- [GPT-6.1 Sol](/api/docs/models/gpt-6.1-sol.md): Previous Sol
- [GPT-6 Sol](/api/docs/models/gpt-6-sol.md): Previous Sol
- [GPT-5.6 Sol](/api/docs/models/gpt-5.6-sol.md): Previous generation
- [GPT-5.6 Terra](/api/docs/models/gpt-5.6-terra.md): Previous generation
- [GPT-5.6 Luna](/api/docs/models/gpt-5.6-luna.md): Previous generation

## Deprecated models

- [GPT-5.3-Codex](/api/docs/models/gpt-5.3-codex.md): Retired model
"#;
    let parsed = parse_openai_models_markdown(markdown).unwrap();
    assert_eq!(parsed["object"], "list");
    let models = parsed["data"].as_array().unwrap();
    assert_eq!(models.len(), 11);
    assert_eq!(models[0]["id"], "gpt-6.3-astra");
    assert_eq!(models[0]["name"], "GPT-6.3 Astra");
    assert_eq!(models[1]["id"], "gpt-6.2-sol");
    assert_eq!(models[2]["id"], "gpt-6.1-terra");
    assert_eq!(models[3]["id"], "gpt-6-luna");
    assert_eq!(models[4]["id"], "gpt-6.2-astra");
    assert_eq!(models[8]["id"], "gpt-5.6-sol");
    assert_eq!(models[10]["id"], "gpt-5.6-luna");
    assert!(
        parse_openai_models_markdown(
            "## Deprecated models\n- [GPT-6.4 Astra](/api/docs/models/gpt-6.4-astra.md)"
        )
        .is_none()
    );
}

#[test]
fn live_catalogues_offer_new_chat_models_only() {
    let mut live = json!({"data": [
        {"id": "deepseek-flash", "active": true},
        {"id": "example/new-chat-model", "active": true},
        {"id": "example/paused-model", "active": false},
        {"id": "example/new-voice", "output_modalities": ["audio"]},
        {"id": "example/new-vision", "output_modalities": ["text"]},
        {"id": "deepseek-v4-flash"},
        {"name": "no id"}
    ]});
    filter_live_chat_model_catalogue(&mut live, AgentProvider::Deepseek).unwrap();
    let ids = live["data"]
        .as_array()
        .unwrap()
        .iter()
        .map(|model| model["id"].as_str().unwrap())
        .collect::<Vec<_>>();
    assert_eq!(
        ids,
        [
            "deepseek-flash",
            "example/new-chat-model",
            "example/new-vision"
        ]
    );
}

#[test]
fn live_deepseek_and_grok_catalogues_drop_retired_aliases() {
    let mut deepseek = json!({"data": [
        {"id": "deepseek-flash"},
        {"id": "deepseek-v4-flash"},
        {"id": "deepseek-v4-pro"}
    ]});
    filter_live_chat_model_catalogue(&mut deepseek, AgentProvider::Deepseek).unwrap();
    assert_eq!(deepseek["data"].as_array().unwrap().len(), 2);
    assert_eq!(deepseek["data"][0]["id"], "deepseek-flash");
    assert_eq!(deepseek["data"][1]["id"], "deepseek-v4-pro");

    let mut grok = json!({"data": [
        {"id": "grok-4.7"},
        {"id": "grok-4.2"},
        {"id": "grok-build"}
    ]});
    filter_live_chat_model_catalogue(&mut grok, AgentProvider::Grok).unwrap();
    assert_eq!(grok["data"].as_array().unwrap().len(), 1);
    assert_eq!(grok["data"][0]["id"], "grok-4.7");
}

#[tokio::test]
async fn filtered_live_catalogue_keeps_upstream_status_and_non_body_headers() {
    let response = axum::response::Response::builder()
        .status(axum::http::StatusCode::PARTIAL_CONTENT)
        .header("x-request-id", "upstream-request")
        .header(axum::http::header::CONTENT_LENGTH, "999")
        .body(axum::body::Body::from(
            r#"{"data":[{"id":"grok-4.7"},{"id":"grok-build"}]}"#,
        ))
        .unwrap();
    let filtered = filter_live_chat_model_response(response, AgentProvider::Grok)
        .await
        .unwrap();
    assert_eq!(filtered.status(), axum::http::StatusCode::PARTIAL_CONTENT);
    assert_eq!(filtered.headers()["x-request-id"], "upstream-request");
    assert!(
        !filtered
            .headers()
            .contains_key(axum::http::header::CONTENT_LENGTH)
    );
    let body = axum::body::to_bytes(filtered.into_body(), 1024)
        .await
        .unwrap();
    let payload: Value = serde_json::from_slice(&body).unwrap();
    assert_eq!(payload["data"].as_array().unwrap().len(), 1);
    assert_eq!(payload["data"][0]["id"], "grok-4.7");
}

#[test]
fn quota_snapshot_keeps_only_the_providers_quota_signals() {
    use axum::http::{HeaderMap, HeaderValue};

    let mut headers = HeaderMap::new();
    headers.insert(
        "content-type",
        HeaderValue::from_static("text/event-stream"),
    );
    headers.insert("x-request-id", HeaderValue::from_static("abc"));
    headers.insert(
        "x-codex-primary-used-percent",
        HeaderValue::from_static("12"),
    );
    headers.insert(
        "x-codex-secondary-reset-at",
        HeaderValue::from_static("1767225600"),
    );
    headers.insert(
        "anthropic-ratelimit-requests-remaining",
        HeaderValue::from_static("49"),
    );

    assert_eq!(
        quota_snapshot(&headers, None),
        Some(json!({
            "headers": {
                "x-codex-primary-used-percent": "12",
                "x-codex-secondary-reset-at": "1767225600",
                "anthropic-ratelimit-requests-remaining": "49",
            }
        }))
    );
    assert_eq!(
        quota_snapshot(
            &HeaderMap::new(),
            Some(json!({"type": "codex.rate_limits"}))
        ),
        Some(json!({"event": {"type": "codex.rate_limits"}}))
    );
    assert_eq!(quota_snapshot(&headers_without_quota(), None), None);
}

fn headers_without_quota() -> axum::http::HeaderMap {
    let mut headers = axum::http::HeaderMap::new();
    headers.insert(
        "content-type",
        axum::http::HeaderValue::from_static("application/json"),
    );
    headers
}

#[test]
fn usage_observer_remembers_the_rate_limit_event_and_ignores_oversized_ones() {
    let mut observer = UsageObserver::new(AgentProvider::Chatgpt, true);
    observer.push(
        b"data: {\"type\":\"codex.rate_limits\",\"rate_limits\":{\"primary\":{\"used_percent\":12.5}}}\n\n",
    );
    observer.push(b"data: {\"type\":\"response.completed\",\"response\":{\"usage\":{\"input_tokens\":1}}}\n\n");
    assert_eq!(
        observer.quota_event,
        Some(
            json!({"type": "codex.rate_limits", "rate_limits": {"primary": {"used_percent": 12.5}}})
        )
    );

    let mut oversized = UsageObserver::new(AgentProvider::Chatgpt, false);
    oversized.read_value(&json!({"type": "rate_limits", "blob": "x".repeat(16 * 1024)}));
    assert_eq!(oversized.quota_event, None);
}
