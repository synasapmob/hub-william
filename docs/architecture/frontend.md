# Frontend

The frontend is a React Router SPA in `apps/frontend`. It renders the Hub William workspace: Home, Tools, Agents, Playground and the Organization pages. It holds no provider credentials; every account-bound read and write goes through the Rust API in `apps/api`. This document covers the shell, session handling, data fetching, rendering and the Agents page. Other pages have their own documents: [Playground](./playground.md), [Tools](./tools.md) and [Organizations](./organizations.md).

## Route map

Routes are file-based (`flatRoutes()` in `src/routes.ts`). Every page renders inside the `_app` layout.

| Path                                                     | Route module                 | Purpose                                                             |
| -------------------------------------------------------- | ---------------------------- | ------------------------------------------------------------------- |
| `/`                                                      | `_app._index`                | Home, a static white paper about sharing tools and agents           |
| `/tools`, `/tools/:contributor`                          | `_app.tools.($contributor)`  | Tool catalogue, see [Tools](./tools.md)                             |
| `/skills`, `/skills/:contributor`                        | `_app.skills.($contributor)` | Skill catalogue, a tab per category, see [Skills](./skills.md)      |
| `/agents`                                                | `_app.agents`                | Provider and account explorer, pool access, Workspace key dialog    |
| `/playground`                                            | `_app.playground`            | Chat and calls, see [Playground](./playground.md)                   |
| `/organization`                                          | `_app.organization` layout   | Wraps the pages below, see [Organizations](./organizations.md)      |
| `/organization` (index), `/agents`, `/members`, `/usage` | `_app.organization.*`        | Overview, agents, members with usage; `/usage` redirects to members |
| any other URL                                            | `$.tsx`                      | `<Navigate replace to="/" />`                                       |

For an unknown URL nginx serves `/__spa-fallback.html`, and the `$.tsx` splat route redirects the client to `/`.

## App shell

`_app/route.tsx` renders `WorkspaceShell` (`src/components/workspace-shell/`), which wraps every page in `WorkspaceShellSession`.

- **Layout.** From the `md` breakpoint up, `WorkspaceShellDesktop` pins a 256px sidebar. Below `md`, `WorkspaceShellMobile` shows a sticky header with the logo and a menu button on the right, which opens and closes the same sidebar, account included, in a `Sheet` drawer under the header. Both consume `workspace-shell-navigation-items.ts`, so every page is reachable on either layout. Home is not in that list: the logo, in the sidebar or in the mobile header, links to it.
- **Contained pages.** `useMatch("/agents")` switches the shell to `h-svh overflow-hidden`. The Agents explorer owns its scroll container, so the page header and mobile header stay visible. Every other page scrolls inside `main`.
- **Navigation groups.** Workspace lists Agents and Playground. Organization lists Overview, Agents and Members. Third-party lists Extensions, Tools and Skills. In Organization, only Overview is a link until the organizations query returns at least one organization; the other two render as disabled buttons.
- **Notifications.** For a signed-in user a bell sits beside Log out in the sidebar and lists pending invitations. One to an organization links to `/organization?tab=invitations`, where the user accepts or declines it. One to an agent account (`workspace-shell-pool-invitation.tsx`) has Accept and Decline in the bell itself and names only the provider and the owner; accepting refetches the pools, so the account appears in Agents and Playground. Invitations are the only notification type.
- **Account area.** A guest sees a Login button (disabled while the session check runs). A signed-in user sees an avatar, the username, the notification bell and Log out. The avatar is `https://github.com/<username>.png` when the username is a valid GitHub login (`authService.githubAvatarUrl`), otherwise the first three letters of the username. It is display-only and proves nothing about identity.

## Session and auth

`WorkspaceShellSession` owns a `status` of `loading`, `authenticated` or `guest`, plus the user, and exposes them through `useWorkspaceSession()` together with `openAuth()` and `signOut()`.

- **Startup.** On mount it calls `authService.session()` once. The call issues `GET /auth/session`. A 200 returns the user. A 204 means the browser holds no session cookie, so the visitor is a guest after one request. A 401 means a refresh cookie exists, so the service issues `POST /auth/refresh` once and uses the result. Network failure resolves to guest.
- **No gating routes.** Browsing never redirects to a login page. Actions that change account-bound state call `session.openAuth()`, which opens `WorkspaceShellAuthDialog` (login and register). Examples are Connect Agent on Agents and Send in Playground.
- **Retry once.** The agent, gateway-keys, organizations and Playground services run a call, and when it answers 401 they call `POST /auth/refresh` and repeat the call once.
- **Cookies.** The browser only carries them. Their lifetime, rotation and storage are described in [Accounts and pools](./accounts-and-pools.md).

| State                      | Guest                                                         | Signed in                               |
| -------------------------- | ------------------------------------------------------------- | --------------------------------------- |
| Home, Tools                | Yes                                                           | Yes                                     |
| Agents: accounts           | Sign-in call to action                                        | Accounts the user owns or joined        |
| Agents: Connect Agent, key | Needs sign in                                                 | Yes                                     |
| Organization pages         | Sign-in call to action; sub-pages redirect to `/organization` | Overview for the default organization   |
| Playground                 | Setup shows "Must log in"; Send opens auth                    | Full, see [Playground](./playground.md) |

## Data fetching

TanStack Query is the only server-state store. `createQueryClient()` (`src/utils/utils.query-client.ts`) sets `retry: false` for queries and mutations; failures surface once and the user retries.

- **Per-identity keys.** Queries that depend on who is signed in append the user id, or `"guest"`, to their key, for example `[...agentService.poolsQueryKey, session.user?.id ?? "guest"]`. They stay disabled until there is a signed-in user.
- **Key roots.** `["agent-pools"]`, `["agent-connections"]`, `["organizations"]` and `["playground"]` are the roots that `invalidateAgentQueries` touches. `["agent-pool-invitations"]`, `["gateway-keys"]` and `["local-call-recordings"]` are separate roots that it leaves alone.
- **Cache coupling.** An organization agent is a live link to its owner's connection, so a change to one connection changes what Agents, every organization view and Playground show. `invalidateAgentQueries` (`src/utils/utils.agent-queries.ts`) invalidates all four roots after a refresh, reconnect or delete. It skips queries whose second key part is `refresh-status` or `status`, because completion polling already supplied the fresh connection and refetching it would re-trigger the completion callback.
- **Focus refetch.** The sidebar organization list and the invitation bell refetch on window focus and reconnect, except while `/playground` is open, so Playground's setup stays stable during a chat or call.

## Rendering

The app is a client-rendered SPA: `ssr: false` in `react-router.config.ts`, with `basename` taken from `VITE_BASE_PATH` (default `/`).

- **Prerendered:** `/`, `/tools`, `/agents`, `/playground`, and `/tools/<contributor>` for every contributor, `default` included, that has at least one recognised tool Markdown file.
- **Everything else**, including all `/organization*` URLs, is served by the SPA shell. Nginx tries `$uri/index.html`, then `$uri`, then `/__spa-fallback.html` (`infra/nginx/default.conf.template`). See [Deployment](./deployment.md).

## Styling

`tv` from `tailwind-variants` is the only way either app composes classes. ESLint rejects imports of `cn`, `clsx`, `class-variance-authority` and `tailwind-merge`.

- **`src/components/ui/` is ours.** The primitives began as shadcn output and are now maintained by hand, under the same ESLint rules and `check:tailwind` as the rest of the app. Do not overwrite one with `shadcn add`.
- **Adding a primitive.** `shadcn add <name>` writes it with `cn` calls and adds the package they come from. Turn the calls into `tv` contracts, remove the package, then run `check:tailwind --write`. ESLint fails until the calls are gone.
- **`utils` in `components.json`** names a file that does not exist. The shadcn schema requires the key, and nothing here reads it.

## Loading states

Every page renders its final layout from the first paint and fills in data as it arrives.

- Static text is real text. Values, lists and charts are `Skeleton` blocks or `animate-pulse` placeholders sized like the content that replaces them. No empty-state message appears for data that is still in flight.
- A loading region carries `role="status"` and an `sr-only` message (for example "Loading connected accounts", "Loading members", "Loading overview") and `aria-busy` where the region is a container.
- Organization pages receive `organization = null` from the layout until the session check and the organization list resolve, and render their skeletons meanwhile.
- Visible loading text is the exception. The Login button reads "Checking session…" while the session status is `loading`; the gateway key dialog shows a spinner and "Loading gateway keys…". The Playground selects ("Loading providers…", "Loading accounts…", "Loading models…"), the recordings dialog and the Vosk tool's model loader also print loading text.

## Agents page

`/agents` lists the accounts the viewer owns or was accepted into as a provider-first explorer. A guest sees a sign-in call to action, and a user without accounts sees a note to connect one or ask for an invite.

- **Data.** `GET /agent-pools` (`agentService.listPools`) returns each of those accounts with its owner, members, invited users, availability and usage, the one the viewer interacted with last first. The page keeps that order. The server side is described in [Accounts and pools](./accounts-and-pools.md).
- **Header actions.** Install links to `/tools?node=default/gateway`, on the Agents page of an organization too. `AgentsGatewayKeyDialog` (in `components/`) creates, lists and revokes Workspace keys; the Agents page of an organization renders the same dialog with `organization` set, which switches it to that organization's keys (`hw_org_…`) and endpoints. `AgentsConnectDialog` connects a provider account.
- **Explorer** (`agents-explorer.tsx`). A provider column (`AGENT_PROVIDERS`, derived from the provider catalogue) selects one provider and shows its accounts as rows that open an account card dialog. The first provider with an account is selected by default. An All / Joined filter (Joined leaves out the viewer's own accounts) and a text search over account label, owner username and plan narrow the list. At `lg` and wider the provider column is sticky; below that it is a wrapping row. Tooltips open after 100 ms.
- **Account card actions** (`agents-pool-card.tsx`). The owner refreshes the credential (`AgentsCredentialRefresh`) and deletes the account from the footer of the card. A deleted account leaves the cached list at once, which closes its card. A member sees a disabled button labelled Joined instead. When `GET /agent-connections/{id}`, read for the owner only, reports a failure message, the card shows it; an account that is cooling down also shows when it retries.
- **Members** (`agents-pool-members.tsx`), a section of the card that opens in place. It lists the members to everyone. The owner also invites a user by Hub username there, removes members, and sees and cancels the invitations nobody accepted yet.
- **Usage tooltip gate.** `agentProviderShowsUsage(provider)` reads `usage_metrics` from the provider catalogue. It is `true` for ChatGPT and Claude and `false` for Gemini, Grok and DeepSeek. Providers with `false` get no usage tooltip, no usage section in the account card and no usage warning. An account that is `reauth_required`, or whose usage is all Unavailable, gets no tooltip either.
- **Status label.** `agentPoolAvailabilityLabel` maps `active` and `half_open` to Active, `rate_limited` to Cooling down and `reauth_required` to Needs Login. An `active` or `half_open` account on a provider that shows usage reads Exhausted when any quota metric reports 0% remaining. The organization Agents page uses the same label.
- **Account card** (`agents-account-card.tsx`), shared by the Workspace and Organization lists. The left side has the account label, the plan and who linked it; the right side has the status, and a tooltip lists the usage. The card turns red (border and badge) only for `reauth_required`, the one state that needs someone to act.
- **Reauthorization link.** When the status is `reauth_required` and the API supplied a `validationUrl`, the card shows a Verify with Google alert. Only the account owner can complete verification.
- **Reset credits.** For ChatGPT, usage metrics include banked reset credits. `POST /agent-connections/{id}/reset-credits` redeems one. The provider's usage endpoint lags the reset, so `agentPoolUsageAfterReset` rewrites the cached pool in place: quota windows read 100% remaining and the credit count drops by one until the next provider read.
- **Avatars.** Member avatars show initials from the API's `avatarLabel` (the first three characters of the username, first one uppercased).

## Home

`/` is a static white paper: why Hub William exists, what Agents, Tools and Playground do, and how to contribute a tool. It contains no data fetching and is prerendered.
