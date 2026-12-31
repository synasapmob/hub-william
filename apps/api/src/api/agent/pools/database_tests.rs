use axum::{
    Json,
    extract::{Path, State},
    http::StatusCode,
};
use axum_extra::extract::{CookieJar, cookie::Cookie};
use sha2::{Digest, Sha256};
use sqlx::PgPool;
use uuid::Uuid;

use super::{
    AgentPoolInvitation, InviteAgentPoolMember, accept_pool_invitation, decline_pool_invitation,
    invite_member, list, list_pool_invitations, remove_member,
};
use crate::core::{ApiError, AppConfig, AppState};

struct TestUser {
    id: Uuid,
    username: String,
    jar: CookieJar,
}

async fn user(pool: &PgPool) -> TestUser {
    let id = Uuid::new_v4();
    let username = id.simple().to_string();
    sqlx::query("INSERT INTO users (id, username, password_hash) VALUES ($1, $2, 'test-only')")
        .bind(id)
        .bind(&username)
        .execute(pool)
        .await
        .unwrap();
    let token = Uuid::new_v4().to_string();
    sqlx::query(
        "INSERT INTO sessions (id, user_id, token_hash, expires_at)
         VALUES ($1, $2, $3, NOW() + INTERVAL '1 hour')",
    )
    .bind(Uuid::new_v4())
    .bind(id)
    .bind(format!("{:x}", Sha256::digest(token.as_bytes())))
    .execute(pool)
    .await
    .unwrap();
    TestUser {
        id,
        username,
        jar: CookieJar::new().add(Cookie::new("hub_session", token)),
    }
}

fn state(pool: PgPool) -> AppState {
    AppState {
        config: AppConfig::default(),
        http: reqwest::Client::new(),
        gateway_http: reqwest::Client::new(),
        pool,
    }
}

async fn connection(state: &AppState, owner: &TestUser) -> Uuid {
    let id = Uuid::new_v4();
    sqlx::query(
        "INSERT INTO agent_connections (id, user_id, provider, status, capacity)
         VALUES ($1, $2, 'deepseek', 'connected', 6)",
    )
    .bind(id)
    .bind(owner.id)
    .execute(&state.pool)
    .await
    .unwrap();
    id
}

async fn invite(
    state: &AppState,
    owner: &TestUser,
    connection_id: Uuid,
    member: &TestUser,
) -> Result<StatusCode, ApiError> {
    invite_member(
        State(state.clone()),
        owner.jar.clone(),
        Path(connection_id),
        Json(InviteAgentPoolMember {
            username: member.username.clone(),
        }),
    )
    .await
    .map(|(status, Json(invitee))| {
        assert_eq!(invitee.username, member.username);
        status
    })
}

async fn accept(
    state: &AppState,
    user: &TestUser,
    invitation: Uuid,
) -> Result<StatusCode, ApiError> {
    accept_pool_invitation(State(state.clone()), user.jar.clone(), Path(invitation)).await
}

async fn invitations(state: &AppState, user: &TestUser) -> Vec<AgentPoolInvitation> {
    let Json(invitations) = list_pool_invitations(State(state.clone()), user.jar.clone())
        .await
        .unwrap();
    invitations
}

async fn listed_pools(state: &AppState, user: &TestUser) -> Vec<Uuid> {
    let Json(pools) = list(State(state.clone()), user.jar.clone()).await.unwrap();
    let mut ids = pools.into_iter().map(|pool| pool.id).collect::<Vec<_>>();
    ids.sort();
    ids
}

fn sorted<const N: usize>(mut ids: [Uuid; N]) -> [Uuid; N] {
    ids.sort();
    ids
}

#[sqlx::test]
async fn sharing_beyond_legacy_capacity_preserves_owner_and_duplicate_checks(pool: PgPool) {
    let state = state(pool);
    let owner = user(&state.pool).await;
    let shared = connection(&state, &owner).await;

    for _ in 0..7 {
        let member = user(&state.pool).await;
        assert!(matches!(
            invite(&state, &member, shared, &member).await,
            Err(ApiError::Forbidden)
        ));
        assert_eq!(
            invite(&state, &owner, shared, &member).await.unwrap(),
            StatusCode::CREATED
        );
        assert!(matches!(
            invite(&state, &owner, shared, &member).await,
            Err(ApiError::Validation("That user is already invited."))
        ));
        let invitation = invitations(&state, &member).await[0].id;
        accept(&state, &member, invitation).await.unwrap();
        assert!(matches!(
            invite(&state, &owner, shared, &member).await,
            Err(ApiError::Validation("That user is already a member."))
        ));
    }

    let Json(pools) = list(State(state.clone()), owner.jar.clone()).await.unwrap();
    assert_eq!(
        pools[0].members.len(),
        8,
        "seven members plus the owner exceed the old limit"
    );
}

#[sqlx::test]
async fn an_invited_user_sees_the_pool_only_after_accepting(pool: PgPool) {
    let state = state(pool);
    let owner = user(&state.pool).await;
    let viewer = user(&state.pool).await;
    let outsider = user(&state.pool).await;
    let shared = connection(&state, &owner).await;
    let private = connection(&state, &owner).await;
    let own = connection(&state, &viewer).await;

    let guest = list(State(state.clone()), CookieJar::new()).await;
    assert!(matches!(guest, Err(ApiError::Unauthorized)));
    let guest = list_pool_invitations(State(state.clone()), CookieJar::new()).await;
    assert!(matches!(guest, Err(ApiError::Unauthorized)));
    assert_eq!(listed_pools(&state, &viewer).await, [own]);

    // An invitation names the provider and the owner. The pool stays hidden.
    invite(&state, &owner, shared, &viewer).await.unwrap();
    assert_eq!(listed_pools(&state, &viewer).await, [own]);
    let pending = invitations(&state, &viewer).await;
    assert_eq!(pending.len(), 1);
    assert_eq!(pending[0].agent, "DeepSeek");
    assert_eq!(pending[0].owner_username, owner.username);

    // Only the invited user can answer it.
    assert!(invitations(&state, &outsider).await.is_empty());
    assert!(matches!(
        accept(&state, &outsider, pending[0].id).await,
        Err(ApiError::NotFound)
    ));

    accept(&state, &viewer, pending[0].id).await.unwrap();
    assert_eq!(listed_pools(&state, &viewer).await, sorted([shared, own]));
    assert!(invitations(&state, &viewer).await.is_empty());
    assert!(matches!(
        accept(&state, &viewer, pending[0].id).await,
        Err(ApiError::NotFound)
    ));
    assert_eq!(
        listed_pools(&state, &owner).await,
        sorted([shared, private])
    );

    remove_member(
        State(state.clone()),
        owner.jar.clone(),
        Path((shared, viewer.username.clone())),
    )
    .await
    .unwrap();
    assert_eq!(listed_pools(&state, &viewer).await, [own]);
}

#[sqlx::test]
async fn an_invitation_can_be_declined_canceled_and_sent_again(pool: PgPool) {
    let state = state(pool);
    let owner = user(&state.pool).await;
    let viewer = user(&state.pool).await;
    let member = user(&state.pool).await;
    let shared = connection(&state, &owner).await;
    invite(&state, &owner, shared, &member).await.unwrap();
    let invitation = invitations(&state, &member).await[0].id;
    accept(&state, &member, invitation).await.unwrap();

    invite(&state, &owner, shared, &viewer).await.unwrap();
    let invitation = invitations(&state, &viewer).await[0].id;
    let invitees = async |user: &TestUser| {
        let Json(pools) = list(State(state.clone()), user.jar.clone()).await.unwrap();
        pools
            .into_iter()
            .flat_map(|pool| pool.invitees)
            .map(|invitee| invitee.username)
            .collect::<Vec<_>>()
    };
    assert_eq!(invitees(&owner).await, [viewer.username.as_str()]);
    assert!(
        invitees(&member).await.is_empty(),
        "a member does not see who else is invited"
    );

    decline_pool_invitation(State(state.clone()), viewer.jar.clone(), Path(invitation))
        .await
        .unwrap();
    assert!(invitees(&owner).await.is_empty());
    assert!(matches!(
        accept(&state, &viewer, invitation).await,
        Err(ApiError::NotFound)
    ));

    invite(&state, &owner, shared, &viewer).await.unwrap();
    let invitation = invitations(&state, &viewer).await[0].id;
    remove_member(
        State(state.clone()),
        owner.jar.clone(),
        Path((shared, viewer.username.clone())),
    )
    .await
    .unwrap();
    assert!(invitations(&state, &viewer).await.is_empty());
    assert!(matches!(
        accept(&state, &viewer, invitation).await,
        Err(ApiError::NotFound)
    ));
    assert!(listed_pools(&state, &viewer).await.is_empty());
}

#[sqlx::test]
async fn an_old_join_request_cannot_be_accepted_by_the_user_who_sent_it(pool: PgPool) {
    let state = state(pool);
    let owner = user(&state.pool).await;
    let viewer = user(&state.pool).await;

    for status in ["pending", "rejected"] {
        let shared = connection(&state, &owner).await;
        let request = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO agent_pool_join_requests
                (id, connection_id, requester_user_id, telegram, reason, status)
             VALUES ($1, $2, $3, '@viewer', 'Sharing for development.', $4)",
        )
        .bind(request)
        .bind(shared)
        .bind(viewer.id)
        .bind(status)
        .execute(&state.pool)
        .await
        .unwrap();

        assert!(invitations(&state, &viewer).await.is_empty());
        assert!(matches!(
            accept(&state, &viewer, request).await,
            Err(ApiError::NotFound)
        ));

        // The owner can still invite them, and then it is theirs to accept.
        invite(&state, &owner, shared, &viewer).await.unwrap();
        accept(&state, &viewer, request).await.unwrap();
        assert!(listed_pools(&state, &viewer).await.contains(&shared));
    }
}

#[sqlx::test]
async fn pools_are_listed_from_the_viewers_newest_interaction_to_the_oldest(pool: PgPool) {
    let state = state(pool);
    let owner = user(&state.pool).await;
    let viewer = user(&state.pool).await;
    let first = connection(&state, &viewer).await;
    let second = connection(&state, &viewer).await;
    let shared = connection(&state, &owner).await;
    for (id, days_ago) in [(first, 9), (second, 8), (shared, 7)] {
        sqlx::query(
            "UPDATE agent_connections SET created_at = NOW() - $2 * INTERVAL '1 day' WHERE id = $1",
        )
        .bind(id)
        .bind(days_ago)
        .execute(&state.pool)
        .await
        .unwrap();
    }
    let order = async |user: &TestUser| {
        let Json(pools) = list(State(state.clone()), user.jar.clone()).await.unwrap();
        pools.into_iter().map(|pool| pool.id).collect::<Vec<_>>()
    };
    let request = async |user: &TestUser, connection_id: Uuid, days_ago: i32| {
        sqlx::query(
            "INSERT INTO gateway_usage_events
                (id, user_id, connection_id, provider, outcome, scope, created_at)
             VALUES ($1, $2, $3, 'deepseek', 'completed', 'workspace',
                     NOW() - $4 * INTERVAL '1 day')",
        )
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(connection_id)
        .bind(days_ago)
        .execute(&state.pool)
        .await
        .unwrap();
    };

    // Accounts nobody used yet: the newest connected first, a joined one by when
    // the viewer joined it.
    assert_eq!(order(&viewer).await, [second, first]);
    invite(&state, &owner, shared, &viewer).await.unwrap();
    let invitation = invitations(&state, &viewer).await[0].id;
    accept(&state, &viewer, invitation).await.unwrap();
    assert_eq!(order(&viewer).await, [shared, second, first]);

    // A request moves its account up, and only for the user who sent it.
    request(&viewer, first, 2).await;
    assert_eq!(order(&viewer).await, [shared, first, second]);
    request(&owner, second, 0).await;
    assert_eq!(order(&viewer).await, [shared, first, second]);

    // An older request than the latest one changes nothing, and neither does the
    // background refresh, which touches `updated_at`.
    request(&viewer, second, 3).await;
    sqlx::query("UPDATE agent_connections SET updated_at = NOW() WHERE id = $1")
        .bind(second)
        .execute(&state.pool)
        .await
        .unwrap();
    assert_eq!(order(&viewer).await, [shared, first, second]);
    request(&viewer, second, 0).await;
    request(&viewer, first, 0).await;
    assert_eq!(order(&viewer).await, [first, second, shared]);
}
