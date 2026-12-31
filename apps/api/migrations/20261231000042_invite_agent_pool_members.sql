-- Asking to join an account pool is gone. The owner invites a user instead, and the
-- user accepts before they can see and use the account.
--
-- An invitation has a status of its own. 'pending' is what a join request was saved
-- with, so reusing it would let everyone who once asked to join let themselves in.
-- Old 'pending' and 'rejected' rows stay as they are and give no access.
ALTER TABLE agent_pool_join_requests
    DROP CONSTRAINT agent_pool_join_requests_status_check,
    ADD CONSTRAINT agent_pool_join_requests_status_check
    CHECK (status IN ('invited', 'pending', 'accepted', 'rejected'));

-- The bell reads a user's invitations by user.
CREATE INDEX agent_pool_join_requests_invited_user_idx
    ON agent_pool_join_requests(requester_user_id)
    WHERE status = 'invited';
