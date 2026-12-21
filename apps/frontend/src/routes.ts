import {
  index,
  layout,
  route,
  type RouteConfig,
} from "@react-router/dev/routes";

export default [
  layout("routes/workspace/route.tsx", [
    index("routes/index.tsx"),
    route("agents", "routes/workspace/agents/route.tsx"),
    route("playground", "routes/workspace/playground/route.tsx"),
    route(
      "extensions/auto-gplx",
      "routes/third-party/extensions/auto-gplx/route.tsx",
    ),
    route("extensions/jobs", "routes/third-party/extensions/jobs/route.tsx"),
    route(
      "extensions/:contributor?",
      "routes/third-party/extensions/index.tsx",
    ),
    route("skills/:contributor?", "routes/third-party/skills/index.tsx"),
    route("tools/:contributor?", "routes/third-party/tools/index.tsx"),
    route("organization", "routes/organization/route.tsx", [
      index("routes/organization/overview/route.tsx"),
      route("agents", "routes/organization/agents/route.tsx"),
      route("members", "routes/organization/members/route.tsx"),
      route("usage", "routes/organization/usage/route.tsx"),
    ]),
  ]),
  route("*", "routes/not-found.tsx"),
] satisfies RouteConfig;
