-- Groq is no longer a provider. The API does not know the name any more and cannot
-- read a connection that has it, so the connections go too.
--
-- This deletes data and cannot be undone: the Groq connections with their stored
-- keys, who they were shared with and their join requests. Their usage events stay,
-- without the account.
DELETE FROM agent_connections WHERE provider = 'groq';

ALTER TABLE agent_connections
    DROP CONSTRAINT agent_connections_provider_check,
    ADD CONSTRAINT agent_connections_provider_check
    CHECK (provider IN ('chatgpt', 'claude', 'grok', 'gemini', 'deepseek'));

-- The icon Groq was seeded with, unless the shop sells a provider under that name.
-- The picture stays in the bucket.
DELETE FROM dashboard_provider_icons
WHERE provider = 'groq'
  AND NOT EXISTS (SELECT 1 FROM telegram_providers WHERE slug = 'groq');
