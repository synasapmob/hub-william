-- The account list puts the account its viewer used last first, so it looks up the
-- viewer's latest request through each account. The existing indexes hold one of
-- the two columns each and would read past everyone else's requests to find it.
CREATE INDEX gateway_usage_events_user_connection_created_idx
    ON gateway_usage_events (user_id, connection_id, created_at DESC);
