use axum::{
    extract::State,
    http::{HeaderMap, HeaderValue, StatusCode, header},
    response::{IntoResponse, Response},
};

use crate::core::{AppConfig, AppState};

const BASE_URL_PLACEHOLDER: &str = "__HUB_WILLIAM_BASE_URL__";
const GATEWAY_SCRIPT: &str = include_str!("gateway.sh");

pub(crate) async fn gateway_script(State(state): State<AppState>, headers: HeaderMap) -> Response {
    let base_url = resolve_gateway_base_url(&state.config, &headers);
    let body = GATEWAY_SCRIPT.replace(BASE_URL_PLACEHOLDER, &base_url);

    let mut response = (StatusCode::OK, body).into_response();
    response.headers_mut().insert(
        header::CONTENT_TYPE,
        HeaderValue::from_static("text/plain; charset=utf-8"),
    );
    response
        .headers_mut()
        .insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    response
}

pub(crate) fn resolve_gateway_base_url(config: &AppConfig, headers: &HeaderMap) -> String {
    if config.trust_proxy_headers
        && let Some(url) = proxy_gateway_base_url(headers)
    {
        return url;
    }

    if let Some(host) = valid_header_value(headers, header::HOST.as_str()).filter(|h| valid_host(h))
        && is_local_host(host)
    {
        return format!("http://{host}");
    }

    fallback_base_url(config)
}

fn proxy_gateway_base_url(headers: &HeaderMap) -> Option<String> {
    let host = valid_header_value(headers, header::HOST.as_str())?;
    if !valid_host(host) {
        return None;
    }

    let proto = valid_header_value(headers, "x-forwarded-proto")
        .map(str::to_ascii_lowercase)
        .unwrap_or_else(|| {
            if is_local_host(host) {
                "http".to_owned()
            } else {
                "https".to_owned()
            }
        });

    match proto.as_str() {
        "https" => {}
        "http" if is_local_host(host) => {}
        _ => return None,
    }

    let base_path = match valid_header_value(headers, "x-gateway-base-path") {
        Some(path) => {
            let trimmed = path.trim_end_matches('/');
            if !valid_base_path(trimmed) {
                return None;
            }
            trimmed.to_owned()
        }
        None => String::new(),
    };

    Some(format!("{proto}://{host}{base_path}"))
}

fn fallback_base_url(config: &AppConfig) -> String {
    let origin = config
        .frontend_origin
        .to_str()
        .unwrap_or("http://localhost:5173")
        .trim_end_matches('/');
    if origin.ends_with("/api") {
        origin.to_owned()
    } else {
        format!("{origin}/api")
    }
}

fn valid_header_value<'a>(headers: &'a HeaderMap, name: &str) -> Option<&'a str> {
    headers
        .get(name)
        .and_then(|value| value.to_str().ok())
        .map(str::trim)
        .filter(|value| !value.is_empty())
}

fn valid_host(host: &str) -> bool {
    if host.is_empty() || host.len() > 253 {
        return false;
    }
    let (hostname, port) = match host.rsplit_once(':') {
        Some((name, port)) => (name, Some(port)),
        None => (host, None),
    };
    if hostname.is_empty()
        || hostname.starts_with('.')
        || hostname.ends_with('.')
        || hostname.starts_with('-')
        || hostname.ends_with('-')
        || !hostname
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'.' | b'-'))
    {
        return false;
    }
    match port {
        Some(raw) => {
            !raw.is_empty()
                && raw.bytes().all(|b| b.is_ascii_digit())
                && raw.parse::<u16>().is_ok_and(|p| p > 0)
        }
        None => true,
    }
}

fn is_local_host(host: &str) -> bool {
    let hostname = host.rsplit_once(':').map_or(host, |(name, _)| name);
    hostname.eq_ignore_ascii_case("localhost") || hostname == "127.0.0.1"
}

fn valid_base_path(path: &str) -> bool {
    path.is_empty()
        || (path.starts_with('/')
            && !path.contains("..")
            && path
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'/' | b'_' | b'-')))
}

#[cfg(test)]
mod tests {
    use axum::http::{HeaderMap, HeaderValue, header};

    use crate::core::AppConfig;

    use super::{BASE_URL_PLACEHOLDER, GATEWAY_SCRIPT, resolve_gateway_base_url};

    #[test]
    fn gateway_script_embeds_base_url_placeholder() {
        assert!(GATEWAY_SCRIPT.contains(BASE_URL_PLACEHOLDER));
    }

    #[test]
    fn trusted_proxy_headers_inject_public_api_base_url() {
        let config = AppConfig {
            trust_proxy_headers: true,
            ..Default::default()
        };
        let mut headers = HeaderMap::new();
        headers.insert(header::HOST, HeaderValue::from_static("hub-william.site"));
        headers.insert("x-forwarded-proto", HeaderValue::from_static("https"));
        headers.insert("x-gateway-base-path", HeaderValue::from_static("/api"));

        assert_eq!(
            resolve_gateway_base_url(&config, &headers),
            "https://hub-william.site/api"
        );
    }

    #[test]
    fn forged_host_with_shell_metacharacters_falls_back_safely() {
        let config = AppConfig {
            trust_proxy_headers: true,
            frontend_origin: HeaderValue::from_static("https://hub-william.site"),
            ..Default::default()
        };
        let mut headers = HeaderMap::new();
        headers.insert(header::HOST, HeaderValue::from_static("evil.example';id;'"));
        headers.insert("x-forwarded-proto", HeaderValue::from_static("https"));

        assert_eq!(
            resolve_gateway_base_url(&config, &headers),
            "https://hub-william.site/api"
        );
    }

    #[test]
    fn direct_localhost_request_uses_local_http_origin() {
        let config = AppConfig::default();
        let mut headers = HeaderMap::new();
        headers.insert(header::HOST, HeaderValue::from_static("localhost:8080"));

        assert_eq!(
            resolve_gateway_base_url(&config, &headers),
            "http://localhost:8080"
        );
    }
}
