use std::str::FromStr;

use axum::{
    Json,
    extract::{Path, State},
    http::StatusCode,
};
use axum_extra::extract::CookieJar;
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use sqlx::FromRow;
use utoipa::ToSchema;
use uuid::Uuid;

#[cfg(all(test, feature = "database-tests"))]
mod database_tests;

use crate::{
    api::auth::{authenticated_user_id, normalize_username},
    core::{ApiError, AppState},
    utils::provider_catalogue::AgentProvider,
};

use super::usage;

#[derive(Clone, Debug, Serialize, ToSchema)]
pub struct AgentPoolShareEvidence {
    pub available_percent: i32,
    pub budget_units: Option<i64>,
    pub cap_units: Option<i64>,
    pub fail_open_reason: Option<String>,
    pub member_count: i32,
    pub pool_cached_tokens: i64,
    pub pool_input_tokens: i64,
    pub pool_output_tokens: i64,
    pub pool_units: i64,
    pub provider_used_percent: Option<f64>,
    pub remaining_units: Option<i64>,
    pub user_cached_tokens: i64,
    pub user_input_tokens: i64,
    pub user_output_tokens: i64,
    pub user_units: i64,
    pub window_label: Option<String>,
}

impl Default for AgentPoolShareEvidence {
    fn default() -> Self {
        Self {
            available_percent: 100,
            budget_units: None,
            cap_units: None,
            fail_open_reason: None,
            member_count: 1,
            pool_cached_tokens: 0,
            pool_input_tokens: 0,
            pool_output_tokens: 0,
            pool_units: 0,
            provider_used_percent: None,
            remaining_units: None,
            user_cached_tokens: 0,
            user_input_tokens: 0,
            user_output_tokens: 0,
            user_units: 0,
            window_label: None,
        }
    }
}

#[derive(Clone, Debug, Serialize, ToSchema)]
pub struct AgentPoolPerson {
    pub avatar_label: String,
    pub joined_at: DateTime<Utc>,
    pub share: AgentPoolShareEvidence,
    pub usage_available_percent: i32,
    pub username: String,
}

#[derive(Debug, Serialize, ToSchema)]
pub struct AgentPoolUsageMetric {
    pub detail: Option<String>,
    pub label: String,
    pub value: String,
}

/// A user the owner invited who has not answered yet.
#[derive(Debug, Serialize, ToSchema)]
pub struct AgentPoolInvitee {
    pub avatar_label: String,
    pub invited_at: DateTime<Utc>,
    pub username: String,
}

/// An invitation as the invited user sees it. It names the provider and the owner
/// only: the account itself stays hidden until they accept.
#[derive(Debug, Serialize, ToSchema)]
pub struct AgentPoolInvitation {
    pub agent: String,
    pub id: Uuid,
    pub invited_at: DateTime<Utc>,
    pub owner_username: String,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, ToSchema)]
#[serde(rename_all = "snake_case")]
pub enum AgentPoolAvailabilityStatus {
    Active,
    RateLimited,
    HalfOpen,
    ReauthRequired,
}

#[derive(Debug, Serialize, ToSchema)]
pub struct AgentPoolAvailability {
    pub retry_at: Option<DateTime<Utc>>,
    pub status: AgentPoolAvailabilityStatus,
    /// The provider's own account-verification link while this account needs
    /// its owner to verify it.
    pub validation_url: Option<String>,
}

#[derive(Debug, Serialize, ToSchema)]
pub struct AgentPool {
    pub account_label: String,
    pub agent: String,
    pub availability: AgentPoolAvailability,
    pub capacity: i32,
    pub created_at: DateTime<Utc>,
    pub id: Uuid,
    /// Users who have not answered their invitation yet. Only the owner sees them.
    pub invitees: Vec<AgentPoolInvitee>,
    pub members: Vec<AgentPoolPerson>,
    pub owner: AgentPoolPerson,
    pub plan: String,
    pub usage: Vec<AgentPoolUsageMetric>,
}

#[derive(Debug, Deserialize, ToSchema)]
pub struct InviteAgentPoolMember {
    pub username: String,
}

#[derive(FromRow)]
struct PoolRow {
    account_label: Option<String>,
    availability_status: String,
    capacity: i32,
    created_at: DateTime<Utc>,
    id: Uuid,
    owner_id: Uuid,
    owner_username: String,
    plan: Option<String>,
    provider: String,
    rate_limited_until: Option<DateTime<Utc>>,
    validation_url: Option<String>,
}

#[derive(FromRow)]
struct InvitationRow {
    id: Uuid,
    invited_at: DateTime<Utc>,
    owner_username: String,
    provider: String,
}

#[derive(FromRow)]
struct InviteeRow {
    invited_at: DateTime<Utc>,
    username: String,
}

#[derive(Clone, FromRow)]
struct MemberRow {
    joined_at: DateTime<Utc>,
    username: String,
}

#[utoipa::path(
    get,
    path = "/agent-pools",
    responses(
        (status = 200, description = "Connected account pools the user owns or belongs to, the one they interacted with last first", body = [AgentPool]),
        (status = 401, description = "Login required", body = crate::core::ErrorResponse)
    ),
    tag = "agent pools"
)]
pub async fn list(
    State(state): State<AppState>,
    jar: CookieJar,
) -> Result<Json<Vec<AgentPool>>, ApiError> {
    let viewer_id = authenticated_user_id(&state, &jar).await?;
    // The viewer's last interaction is their latest request through the account or,
    // before they send one, when they connected or joined it. `updated_at` cannot
    // tell: the background credential refresh moves it on every account.
    let rows = sqlx::query_as::<_, PoolRow>(
        "SELECT connections.id, connections.user_id AS owner_id, users.username AS owner_username,
                connections.provider, connections.account_label, connections.plan,
                connections.availability_status, connections.rate_limited_until,
                connections.validation_url, connections.capacity, connections.created_at
         FROM agent_connections AS connections
         JOIN users ON users.id = connections.user_id
         LEFT JOIN agent_pool_join_requests AS memberships
                ON memberships.connection_id = connections.id
               AND memberships.requester_user_id = $1
               AND memberships.status = 'accepted'
         WHERE connections.status = 'connected'
           AND (connections.user_id = $1 OR memberships.id IS NOT NULL)
         ORDER BY GREATEST(
                COALESCE(memberships.updated_at, connections.created_at),
                (SELECT MAX(events.created_at) FROM gateway_usage_events AS events
                 WHERE events.user_id = $1 AND events.connection_id = connections.id)
              ) DESC, connections.id",
    )
    .bind(viewer_id)
    .fetch_all(&state.pool)
    .await
    .map_err(database_error)?;

    let mut pools = Vec::with_capacity(rows.len());
    let mut providers = Vec::with_capacity(rows.len());
    for row in rows {
        let mut members = vec![MemberRow {
            joined_at: row.created_at,
            username: row.owner_username.clone(),
        }];
        let accepted = sqlx::query_as::<_, MemberRow>(
            "SELECT users.username, requests.updated_at AS joined_at
             FROM agent_pool_join_requests AS requests
             JOIN users ON users.id = requests.requester_user_id
             WHERE requests.connection_id = $1 AND requests.status = 'accepted'
             ORDER BY requests.updated_at",
        )
        .bind(row.id)
        .fetch_all(&state.pool)
        .await
        .map_err(database_error)?;
        members.extend(accepted);
        let people = members
            .iter()
            .map(|member| person(&member.username, member.joined_at, pending_share()))
            .collect();

        let invitees = if viewer_id == row.owner_id {
            invitees(&state, row.id).await?
        } else {
            Vec::new()
        };
        let provider = AgentProvider::from_str(&row.provider)?;
        providers.push(provider);

        pools.push(AgentPool {
            account_label: row
                .account_label
                .unwrap_or_else(|| "connected account".to_owned()),
            agent: provider.label().to_owned(),
            availability: availability_from_values(
                &row.availability_status,
                row.rate_limited_until,
                row.validation_url,
            )?,
            capacity: row.capacity,
            created_at: row.created_at,
            id: row.id,
            invitees,
            members: people,
            owner: person(&row.owner_username, row.created_at, pending_share()),
            plan: row.plan.unwrap_or_else(|| "Unknown".to_owned()),
            usage: Vec::new(),
        });
    }

    let mut usage_tasks = tokio::task::JoinSet::new();
    for (index, (pool, provider)) in pools.iter().zip(providers.iter().copied()).enumerate() {
        let state = state.clone();
        let connection_id = pool.id;
        usage_tasks.spawn(async move {
            (
                index,
                usage::for_connection(&state, connection_id, provider).await,
            )
        });
    }
    while let Some(joined) = usage_tasks.join_next().await {
        if let Ok((index, usage)) = joined {
            pools[index].usage = usage.metrics;
        }
    }

    Ok(Json(pools))
}

#[utoipa::path(
    post,
    path = "/agent-pools/{connection_id}/members",
    params(("connection_id" = Uuid, Path, description = "Connected account identifier")),
    request_body = InviteAgentPoolMember,
    responses(
        (status = 201, description = "User invited; they join once they accept", body = AgentPoolInvitee),
        (status = 403, description = "Pool ownership required", body = crate::core::ErrorResponse),
        (status = 422, description = "Invite rejected", body = crate::core::ErrorResponse)
    ),
    tag = "agent pools"
)]
pub async fn invite_member(
    State(state): State<AppState>,
    jar: CookieJar,
    Path(connection_id): Path<Uuid>,
    Json(payload): Json<InviteAgentPoolMember>,
) -> Result<(StatusCode, Json<AgentPoolInvitee>), ApiError> {
    let owner_id = authenticated_user_id(&state, &jar).await?;
    let username = normalize_username(&payload.username)?;
    let mut transaction = state.pool.begin().await.map_err(database_error)?;
    let pool_owner_id = sqlx::query_scalar::<_, Uuid>(
        "SELECT user_id FROM agent_connections
         WHERE id = $1 AND status = 'connected' FOR UPDATE",
    )
    .bind(connection_id)
    .fetch_optional(&mut *transaction)
    .await
    .map_err(database_error)?
    .ok_or(ApiError::NotFound)?;
    if pool_owner_id != owner_id {
        return Err(ApiError::Forbidden);
    }
    let member_id = sqlx::query_scalar::<_, Uuid>("SELECT id FROM users WHERE username = $1")
        .bind(&username)
        .fetch_optional(&mut *transaction)
        .await
        .map_err(database_error)?
        .ok_or(ApiError::NotFound)?;
    if member_id == owner_id {
        return Err(ApiError::Validation("You already own this account pool."));
    }
    let existing_status = sqlx::query_scalar::<_, String>(
        "SELECT status FROM agent_pool_join_requests
         WHERE connection_id = $1 AND requester_user_id = $2",
    )
    .bind(connection_id)
    .bind(member_id)
    .fetch_optional(&mut *transaction)
    .await
    .map_err(database_error)?;
    match existing_status.as_deref() {
        Some("accepted") => {
            return Err(ApiError::Validation("That user is already a member."));
        }
        Some("invited") => {
            return Err(ApiError::Validation("That user is already invited."));
        }
        _ => {}
    }
    let invited_at = sqlx::query_scalar::<_, DateTime<Utc>>(
        "INSERT INTO agent_pool_join_requests
            (id, connection_id, requester_user_id, telegram, reason, status)
         VALUES ($1, $2, $3, '', 'Invited by pool owner.', 'invited')
         ON CONFLICT (connection_id, requester_user_id) DO UPDATE
         SET status = 'invited', updated_at = NOW()
         RETURNING updated_at",
    )
    .bind(Uuid::new_v4())
    .bind(connection_id)
    .bind(member_id)
    .fetch_one(&mut *transaction)
    .await
    .map_err(database_error)?;
    transaction.commit().await.map_err(database_error)?;

    Ok((
        StatusCode::CREATED,
        Json(AgentPoolInvitee {
            avatar_label: avatar_label(&username),
            invited_at,
            username,
        }),
    ))
}

#[utoipa::path(
    delete,
    path = "/agent-pools/{connection_id}/members/{username}",
    params(
        ("connection_id" = Uuid, Path, description = "Connected account identifier"),
        ("username" = String, Path, description = "Hub William username")
    ),
    responses(
        (status = 204, description = "Member removed or invitation canceled"),
        (status = 403, description = "Pool ownership required", body = crate::core::ErrorResponse),
        (status = 404, description = "Membership not found", body = crate::core::ErrorResponse)
    ),
    tag = "agent pools"
)]
pub async fn remove_member(
    State(state): State<AppState>,
    jar: CookieJar,
    Path((connection_id, username)): Path<(Uuid, String)>,
) -> Result<StatusCode, ApiError> {
    let owner_id = authenticated_user_id(&state, &jar).await?;
    let username = normalize_username(&username)?;
    let owns_pool = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM agent_connections
         WHERE id = $1 AND user_id = $2 AND status = 'connected')",
    )
    .bind(connection_id)
    .bind(owner_id)
    .fetch_one(&state.pool)
    .await
    .map_err(database_error)?;
    if !owns_pool {
        return Err(ApiError::Forbidden);
    }
    let result = sqlx::query(
        "DELETE FROM agent_pool_join_requests AS requests
         USING users
         WHERE requests.connection_id = $1
           AND requests.requester_user_id = users.id
           AND users.username = $2
           AND requests.status IN ('accepted', 'invited')",
    )
    .bind(connection_id)
    .bind(username)
    .execute(&state.pool)
    .await
    .map_err(database_error)?;
    if result.rows_affected() == 0 {
        return Err(ApiError::NotFound);
    }
    Ok(StatusCode::NO_CONTENT)
}

#[utoipa::path(
    get,
    path = "/agent-pool-invitations",
    responses(
        (status = 200, description = "Viewer's unanswered account pool invitations", body = [AgentPoolInvitation]),
        (status = 401, description = "Login required", body = crate::core::ErrorResponse)
    ),
    tag = "agent pools"
)]
pub async fn list_pool_invitations(
    State(state): State<AppState>,
    jar: CookieJar,
) -> Result<Json<Vec<AgentPoolInvitation>>, ApiError> {
    let user_id = authenticated_user_id(&state, &jar).await?;
    sqlx::query_as::<_, InvitationRow>(
        "SELECT requests.id, requests.updated_at AS invited_at, connections.provider,
                owners.username AS owner_username
         FROM agent_pool_join_requests AS requests
         JOIN agent_connections AS connections ON connections.id = requests.connection_id
         JOIN users AS owners ON owners.id = connections.user_id
         WHERE requests.requester_user_id = $1 AND requests.status = 'invited'
           AND connections.status = 'connected'
         ORDER BY requests.updated_at, requests.id",
    )
    .bind(user_id)
    .fetch_all(&state.pool)
    .await
    .map_err(database_error)?
    .into_iter()
    .map(|row| {
        Ok(AgentPoolInvitation {
            agent: AgentProvider::from_str(&row.provider)?.label().to_owned(),
            id: row.id,
            invited_at: row.invited_at,
            owner_username: row.owner_username,
        })
    })
    .collect::<Result<Vec<_>, ApiError>>()
    .map(Json)
}

#[utoipa::path(
    post,
    path = "/agent-pool-invitations/{invitation_id}/accept",
    params(("invitation_id" = Uuid, Path, description = "Invitation identifier")),
    responses(
        (status = 204, description = "Invitation accepted; the viewer is a member"),
        (status = 404, description = "Invitation not found", body = crate::core::ErrorResponse)
    ),
    tag = "agent pools"
)]
pub async fn accept_pool_invitation(
    State(state): State<AppState>,
    jar: CookieJar,
    Path(invitation_id): Path<Uuid>,
) -> Result<StatusCode, ApiError> {
    let user_id = authenticated_user_id(&state, &jar).await?;
    let result = sqlx::query(
        "UPDATE agent_pool_join_requests SET status = 'accepted', updated_at = NOW()
         WHERE id = $1 AND requester_user_id = $2 AND status = 'invited'",
    )
    .bind(invitation_id)
    .bind(user_id)
    .execute(&state.pool)
    .await
    .map_err(database_error)?;
    if result.rows_affected() == 0 {
        return Err(ApiError::NotFound);
    }
    Ok(StatusCode::NO_CONTENT)
}

#[utoipa::path(
    delete,
    path = "/agent-pool-invitations/{invitation_id}",
    params(("invitation_id" = Uuid, Path, description = "Invitation identifier")),
    responses(
        (status = 204, description = "Invitation declined"),
        (status = 404, description = "Invitation not found", body = crate::core::ErrorResponse)
    ),
    tag = "agent pools"
)]
pub async fn decline_pool_invitation(
    State(state): State<AppState>,
    jar: CookieJar,
    Path(invitation_id): Path<Uuid>,
) -> Result<StatusCode, ApiError> {
    let user_id = authenticated_user_id(&state, &jar).await?;
    let result = sqlx::query(
        "DELETE FROM agent_pool_join_requests
         WHERE id = $1 AND requester_user_id = $2 AND status = 'invited'",
    )
    .bind(invitation_id)
    .bind(user_id)
    .execute(&state.pool)
    .await
    .map_err(database_error)?;
    if result.rows_affected() == 0 {
        return Err(ApiError::NotFound);
    }
    Ok(StatusCode::NO_CONTENT)
}

fn availability_from_values(
    status: &str,
    retry_at: Option<DateTime<Utc>>,
    validation_url: Option<String>,
) -> Result<AgentPoolAvailability, ApiError> {
    let status = match status {
        "active" => AgentPoolAvailabilityStatus::Active,
        "rate_limited" => AgentPoolAvailabilityStatus::RateLimited,
        "half_open" => AgentPoolAvailabilityStatus::HalfOpen,
        "reauth_required" => AgentPoolAvailabilityStatus::ReauthRequired,
        _ => return Err(ApiError::Internal),
    };
    Ok(AgentPoolAvailability {
        retry_at,
        status,
        validation_url,
    })
}

async fn invitees(
    state: &AppState,
    connection_id: Uuid,
) -> Result<Vec<AgentPoolInvitee>, ApiError> {
    let rows = sqlx::query_as::<_, InviteeRow>(
        "SELECT requests.updated_at AS invited_at, users.username
         FROM agent_pool_join_requests AS requests
         JOIN users ON users.id = requests.requester_user_id
         WHERE requests.connection_id = $1 AND requests.status = 'invited'
         ORDER BY requests.updated_at, users.username",
    )
    .bind(connection_id)
    .fetch_all(&state.pool)
    .await
    .map_err(database_error)?;
    Ok(rows
        .into_iter()
        .map(|row| AgentPoolInvitee {
            avatar_label: avatar_label(&row.username),
            invited_at: row.invited_at,
            username: row.username,
        })
        .collect())
}

fn person(
    username: &str,
    joined_at: DateTime<Utc>,
    share: AgentPoolShareEvidence,
) -> AgentPoolPerson {
    AgentPoolPerson {
        avatar_label: avatar_label(username),
        joined_at,
        usage_available_percent: share.available_percent,
        share,
        username: username.to_owned(),
    }
}

fn pending_share() -> AgentPoolShareEvidence {
    AgentPoolShareEvidence::default()
}

fn avatar_label(username: &str) -> String {
    let mut label = username.chars().take(3).collect::<String>();
    if let Some(first) = label.get_mut(0..1) {
        first.make_ascii_uppercase();
    }
    label
}

fn database_error(error: sqlx::Error) -> ApiError {
    crate::utils::database_error("agent pool", error)
}
