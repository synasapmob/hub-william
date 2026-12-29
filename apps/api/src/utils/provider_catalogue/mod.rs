//! Reviewed public metadata shared with the frontend, installers and docs.
//! Availability still comes from the authenticated provider/account discovery.

use std::{collections::BTreeMap, sync::OnceLock};

use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use utoipa::ToSchema;

pub use generated::AgentProvider;

pub(crate) mod generated;

#[derive(Clone, Debug, Deserialize, PartialEq, Serialize, ToSchema)]
#[serde(rename_all = "snake_case")]
pub enum ModelCapability {
    Chat,
    ImageInput,
    RealtimeAudio,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Serialize, ToSchema)]
#[serde(rename_all = "snake_case")]
pub enum CallKind {
    NativeRealtime,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Serialize, ToSchema)]
#[serde(rename_all = "snake_case")]
pub enum CallTransport {
    CodexV3Webrtc,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Serialize, ToSchema)]
pub struct CallProfile {
    pub id: String,
    pub provider: AgentProvider,
    pub name: String,
    pub kind: CallKind,
    pub transport: CallTransport,
    pub selector_model: String,
    pub availability: String,
    pub models: BTreeMap<String, String>,
}

#[derive(Deserialize)]
pub(crate) struct ModelDefinition {
    pub id: String,
    pub name: String,
    pub status: String,
    pub capabilities: Vec<ModelCapability>,
    #[serde(default)]
    pub reasoning_efforts: Vec<String>,
}

#[derive(Deserialize)]
pub(crate) struct DiscoveryDefinition {
    pub strategy: String,
    pub docs_url: String,
    /// Ids an account may list that are not current chat models. `*` matches any
    /// text.
    #[serde(default)]
    pub hidden_models: Vec<String>,
}

#[derive(Deserialize)]
pub(crate) struct GatewayDefinition {
    pub owned_by: String,
}

#[derive(Deserialize)]
pub(crate) struct ProviderDefinition {
    pub id: AgentProvider,
    pub label: String,
    pub usage_metrics: bool,
    pub chat_capabilities: Vec<ModelCapability>,
    pub discovery: DiscoveryDefinition,
    pub gateway: GatewayDefinition,
    pub models: Vec<ModelDefinition>,
}

#[derive(Deserialize)]
struct Catalogue {
    schema_version: u32,
    providers: Vec<ProviderDefinition>,
    call_profiles: Vec<CallProfile>,
}

fn catalogue() -> &'static Catalogue {
    static CATALOGUE: OnceLock<Catalogue> = OnceLock::new();
    CATALOGUE.get_or_init(|| {
        let catalogue: Catalogue = serde_json::from_str(include_str!("catalogue.json"))
            .expect("validated, embedded provider catalogue");
        assert_eq!(catalogue.schema_version, 1, "unsupported catalogue schema");
        catalogue
    })
}

pub(crate) fn provider(id: AgentProvider) -> &'static ProviderDefinition {
    catalogue()
        .providers
        .iter()
        .find(|definition| definition.id == id)
        .expect("generated provider exists in the catalogue")
}

impl ProviderDefinition {
    pub(crate) fn chat_models(&self) -> impl Iterator<Item = &ModelDefinition> {
        self.models.iter().filter(|model| {
            model.status != "deprecated" && model.capabilities.contains(&ModelCapability::Chat)
        })
    }

    /// Whether a model the account lists belongs in a chat model picker. The
    /// catalogue decides for the ids it knows; any other id is a newer model and is
    /// offered unless it is hidden.
    pub(crate) fn offers_chat(&self, id: &str) -> bool {
        if self.models.iter().any(|model| model.id == id) {
            return self.chat_models().any(|model| model.id == id);
        }
        !self
            .discovery
            .hidden_models
            .iter()
            .any(|pattern| matches_pattern(pattern, id))
    }

    pub(crate) fn capabilities(&self, id: &str) -> Vec<ModelCapability> {
        self.models
            .iter()
            .find(|model| model.id == id)
            .map(|model| &model.capabilities)
            // New current IDs from live official documentation retain the existing
            // integration's accepted inputs; this does not claim new upstream features.
            .unwrap_or(&self.chat_capabilities)
            .clone()
    }
}

fn matches_pattern(pattern: &str, id: &str) -> bool {
    let Some((prefix, rest)) = pattern.split_once('*') else {
        return pattern == id;
    };
    id.strip_prefix(prefix).is_some_and(|tail| {
        tail.char_indices()
            .map(|(start, _)| start)
            .chain([tail.len()])
            .any(|start| matches_pattern(rest, &tail[start..]))
    })
}

pub(crate) fn effort_capability(efforts: &[String]) -> Value {
    let mut value = json!({ "supported": true });
    for effort in efforts {
        value[effort] = json!({ "supported": true });
    }
    value
}

pub(crate) fn default_model_catalogue(provider_id: AgentProvider) -> Value {
    let definition = provider(provider_id);
    let data = definition
        .chat_models()
        .map(|model| {
            let mut entry = json!({"id": model.id});
            if provider_id == AgentProvider::Claude {
                entry["display_name"] = json!(model.name);
            } else {
                entry["name"] = json!(model.name);
                entry["object"] = json!("model");
                entry["owned_by"] = json!(definition.gateway.owned_by);
            }
            if !model.reasoning_efforts.is_empty() {
                entry["capabilities"] =
                    json!({"effort": effort_capability(&model.reasoning_efforts)});
            }
            entry
        })
        .collect::<Vec<_>>();
    json!({"object": "list", "data": data})
}

pub(crate) fn call_profiles(
    provider_id: AgentProvider,
) -> impl Iterator<Item = &'static CallProfile> {
    catalogue()
        .call_profiles
        .iter()
        .filter(move |call| call.provider == provider_id)
}

pub(crate) fn call_profile(
    provider_id: AgentProvider,
    model: &str,
) -> Option<&'static CallProfile> {
    call_profiles(provider_id).find(|call| call.selector_model == model)
}

pub(crate) fn call_available(call: &CallProfile, has_chat_models: bool) -> bool {
    match call.availability.as_str() {
        "chat_catalogue" => has_chat_models,
        _ => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn all_generated_providers_have_exactly_one_definition() {
        assert_eq!(catalogue().providers.len(), AgentProvider::ALL.len());
        for id in AgentProvider::ALL {
            assert_eq!(
                catalogue().providers.iter().filter(|p| p.id == id).count(),
                1
            );
            assert!(!provider(id).label.is_empty());
        }
    }

    #[test]
    fn coding_catalogues_exclude_audio_models_and_keep_preview_chat() {
        for id in AgentProvider::ALL {
            let list = default_model_catalogue(id);
            for model in list["data"].as_array().unwrap() {
                assert!(
                    provider(id)
                        .capabilities(model["id"].as_str().unwrap())
                        .contains(&ModelCapability::Chat)
                );
            }
        }
        assert!(!provider(AgentProvider::Chatgpt).offers_chat("gpt-live-1-codex"));
        assert!(provider(AgentProvider::Groq).offers_chat("qwen/qwen3.8-27b"));
    }

    #[test]
    fn a_model_the_catalogue_does_not_know_is_offered_unless_it_is_hidden() {
        let groq = provider(AgentProvider::Groq);
        assert!(groq.offers_chat("example/new-chat-model"));
        for hidden in [
            "whisper-large-v3-turbo",
            "canopylabs/orpheus-v1-english",
            "meta-llama/llama-prompt-guard-2-22m",
            "openai/gpt-oss-safeguard-20b",
        ] {
            assert!(!groq.offers_chat(hidden), "offered {hidden}");
        }
    }

    #[test]
    fn hidden_patterns_match_whole_ids() {
        for (pattern, id, expected) in [
            ("whisper", "whisper", true),
            ("whisper", "whisper-large", false),
            ("whisper*", "whisper-large", true),
            ("whisper*", "openai/whisper-large", false),
            ("*guard*", "meta/prompt-guard-2", true),
            ("*-image", "example-image-2", false),
            ("a*b*c", "a-b-b-c", true),
        ] {
            assert_eq!(matches_pattern(pattern, id), expected, "{pattern} {id}");
        }
    }

    #[test]
    fn native_call_preserves_its_separate_account_availability_gate() {
        let call = call_profiles(AgentProvider::Chatgpt).next().unwrap();
        assert_eq!(call.kind, CallKind::NativeRealtime);
        assert!(!call_available(call, false));
        assert!(call_available(call, true));
    }
}
