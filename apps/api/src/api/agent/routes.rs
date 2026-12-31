use axum::{
    Router,
    middleware::from_fn_with_state,
    routing::{delete, get, post},
};
use utoipa::OpenApi;

use crate::{
    api::limits::{Limit, UserLimit, limit_by_user},
    core::AppState,
};

use super::{
    connections::{
        authorize::{complete_authorization, connect_deepseek, start},
        manage::{
            disconnect, get_connection, list_connections, refresh_connection,
            reset_connection_credits,
        },
    },
    pools::{
        accept_pool_invitation, decline_pool_invitation, invite_member, list,
        list_pool_invitations, remove_member,
    },
};

pub(crate) fn routes(state: &AppState) -> Router<AppState> {
    let pool_invite = UserLimit::new(state, Limit::PoolInvite);
    // Answering an invitation and removing a member both decide who is in a pool.
    let pool_decision = UserLimit::new(state, Limit::PoolDecision);
    let key_connect = UserLimit::new(state, Limit::AgentKeyConnect);
    // The listing fans out to a live provider usage call per pool.
    let pools = UserLimit::new(state, Limit::AgentPools);
    // Starting and completing the OAuth flow are one connection attempt.
    let oauth = UserLimit::new(state, Limit::AgentOAuth);
    let refresh = UserLimit::new(state, Limit::AgentRefresh);
    let reset_credits = UserLimit::new(state, Limit::AgentResetCredits);

    Router::new()
        .route(
            "/agent-pools",
            get(list).layer(from_fn_with_state(pools, limit_by_user)),
        )
        .route(
            "/agent-pools/{connection_id}/members",
            post(invite_member).layer(from_fn_with_state(pool_invite, limit_by_user)),
        )
        .route(
            "/agent-pools/{connection_id}/members/{username}",
            delete(remove_member).layer(from_fn_with_state(pool_decision.clone(), limit_by_user)),
        )
        .route(
            "/agent-pool-invitations/{invitation_id}/accept",
            post(accept_pool_invitation)
                .layer(from_fn_with_state(pool_decision.clone(), limit_by_user)),
        )
        .route(
            "/agent-pool-invitations/{invitation_id}",
            delete(decline_pool_invitation).layer(from_fn_with_state(pool_decision, limit_by_user)),
        )
        .route("/agent-pool-invitations", get(list_pool_invitations))
        .route("/agent-connections", get(list_connections))
        .route(
            "/agent-connections/deepseek",
            post(connect_deepseek).layer(from_fn_with_state(key_connect, limit_by_user)),
        )
        .route(
            "/agent-connections/start",
            post(start).layer(from_fn_with_state(oauth.clone(), limit_by_user)),
        )
        .route(
            "/agent-connections/{connection_id}",
            get(get_connection).delete(disconnect),
        )
        .route(
            "/agent-connections/{connection_id}/complete",
            post(complete_authorization).layer(from_fn_with_state(oauth, limit_by_user)),
        )
        .route(
            "/agent-connections/{connection_id}/refresh",
            post(refresh_connection).layer(from_fn_with_state(refresh, limit_by_user)),
        )
        .route(
            "/agent-connections/{connection_id}/reset-credits",
            post(reset_connection_credits).layer(from_fn_with_state(reset_credits, limit_by_user)),
        )
}

#[derive(OpenApi)]
#[openapi(
    paths(
        super::pools::list,
        super::pools::invite_member,
        super::pools::remove_member,
        super::pools::list_pool_invitations,
        super::pools::accept_pool_invitation,
        super::pools::decline_pool_invitation,
        super::connections::manage::list_connections,
        super::connections::authorize::start,
        super::connections::authorize::connect_deepseek,
        super::connections::manage::get_connection,
        super::connections::manage::refresh_connection,
        super::connections::manage::reset_connection_credits,
        super::connections::authorize::complete_authorization,
        super::connections::manage::disconnect
    ),
    components(schemas(
        crate::utils::provider_catalogue::AgentProvider,
        super::connections::AgentConnection,
        super::connections::AgentConnectionStatus,
        super::connections::CompleteAuthorizationRequest,
        super::connections::ConnectDeepseekRequest,
        super::connections::StartAgentConnectionRequest,
        super::pools::AgentPool,
        super::pools::AgentPoolAvailability,
        super::pools::AgentPoolAvailabilityStatus,
        super::pools::AgentPoolInvitation,
        super::pools::AgentPoolInvitee,
        super::pools::AgentPoolPerson,
        super::pools::AgentPoolShareEvidence,
        super::pools::AgentPoolUsageMetric,
        super::pools::InviteAgentPoolMember
    )),
    tags(
        (name = "agent connections", description = "Encrypted upstream provider connection lifecycle"),
        (name = "agent pools", description = "Connected account pools of their owners and members, and invitations to them")
    )
)]
pub(crate) struct AgentApi;
