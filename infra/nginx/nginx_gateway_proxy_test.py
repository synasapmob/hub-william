"""Deployment proxy contracts for coding-agent gateway requests."""

import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
NGINX_CONFIG = REPO_ROOT / "infra" / "nginx" / "default.conf.template"
DASHBOARD_NGINX_CONFIG = REPO_ROOT / "infra" / "nginx" / "dashboard.conf.template"


class GatewayProxyTest(unittest.TestCase):
    def test_unlimited_body_handling_is_scoped_to_gateway_routes(self):
        document = NGINX_CONFIG.read_text(encoding="utf-8")
        gateway = re.search(
            r"location \^~ /api/gateway/ \{(?P<body>.*?)\n    \}",
            document,
            re.DOTALL,
        )
        browser_api = re.search(
            r"location /api/ \{(?P<body>.*?)\n    \}",
            document,
            re.DOTALL,
        )

        self.assertIsNotNone(gateway)
        self.assertIsNotNone(browser_api)
        self.assertIn("client_max_body_size 0;", gateway.group("body"))
        self.assertIn("proxy_pass $api_internal_url;", gateway.group("body"))
        self.assertNotIn("client_max_body_size", browser_api.group("body"))

    def test_markdown_under_a_kind_and_an_owner_is_served_as_text_not_a_download(self):
        document = NGINX_CONFIG.read_text(encoding="utf-8")
        catalog = re.search(
            re.escape("location ~ ^/(tools|extensions|skills)/@[^/]+/.+\\.md$") + r" \{(?P<body>.*?)\n    \}",
            document,
            re.DOTALL,
        )

        self.assertIsNotNone(catalog)
        body = catalog.group("body")
        self.assertIn("text/markdown md;", body)
        self.assertIn("charset utf-8;", body)
        self.assertIn("charset_types text/markdown;", body)

    def test_scripts_under_a_kind_and_an_owner_are_served_as_text_not_a_download(self):
        document = NGINX_CONFIG.read_text(encoding="utf-8")
        catalog = re.search(
            re.escape("location ~ ^/(tools|extensions|skills)/@[^/]+/.+\\.(sh|py|ps1)$") + r" \{(?P<body>.*?)\n    \}",
            document,
            re.DOTALL,
        )

        self.assertIsNotNone(catalog)
        body = catalog.group("body")
        self.assertIn("text/plain sh py ps1;", body)
        self.assertIn("charset utf-8;", body)

    def test_a_script_or_zip_that_is_not_there_is_a_404_and_not_the_page_of_the_site(self):
        document = NGINX_CONFIG.read_text(encoding="utf-8")
        gone = re.search(
            r"location ~ \\\.\(sh\|py\|ps1\|zip\)\$ \{(?P<body>.*?)\n    \}",
            document,
            re.DOTALL,
        )

        self.assertIsNotNone(gone)
        self.assertIn("try_files $uri =404;", gone.group("body"))
        # the block of a file under a kind and an owner comes first, since the first regex that matches wins
        self.assertLess(document.index("location ~ ^/(tools|extensions|skills)/@[^/]+/.+\\.(sh|py|ps1)$"), document.index(gone.group(0)))

    def test_playground_streaming_upload_limit_is_explicit(self):
        document = NGINX_CONFIG.read_text(encoding="utf-8")
        playground = re.search(r"location = /api/playground/chat \{(?P<body>.*?)\n    \}", document, re.DOTALL)
        self.assertIsNotNone(playground)
        body = playground.group("body")
        self.assertIn("client_max_body_size 32m;", body)
        self.assertIn("proxy_buffering off;", body)
        self.assertIn("proxy_read_timeout 300s;", body)
        self.assertIn("proxy_pass $api_internal_url;", body)

    def test_install_script_is_proxied_to_api_with_public_origin_headers(self):
        document = NGINX_CONFIG.read_text(encoding="utf-8")
        installer = re.search(
            re.escape("location = /tools/@default/gateway.sh") + r" \{(?P<body>.*?)\n    \}",
            document,
            re.DOTALL,
        )

        self.assertIsNotNone(installer)
        body = installer.group("body")
        self.assertIn("rewrite ^ /gateway.sh break;", body)
        self.assertIn("proxy_pass $api_internal_url;", body)
        self.assertIn("proxy_set_header Host $http_host;", body)
        self.assertIn("proxy_set_header X-Forwarded-Proto $scheme;", body)
        self.assertIn('proxy_set_header X-Gateway-Base-Path "/api";', body)


class DashboardProxyTest(unittest.TestCase):
    def test_internal_routes_are_not_reachable_from_the_public_side(self):
        document = DASHBOARD_NGINX_CONFIG.read_text(encoding="utf-8")

        for location in ("= /api/internal", "^~ /api/internal/"):
            block = re.search(
                r"location " + re.escape(location) + r" \{(?P<body>.*?)\n    \}",
                document,
                re.DOTALL,
            )
            self.assertIsNotNone(block, location)
            self.assertIn("return 404;", block.group("body"))

    def test_api_is_proxied_on_the_dashboards_own_origin(self):
        document = DASHBOARD_NGINX_CONFIG.read_text(encoding="utf-8")
        browser_api = re.search(r"location /api/ \{(?P<body>.*?)\n    \}", document, re.DOTALL)

        self.assertIsNotNone(browser_api)
        body = browser_api.group("body")
        self.assertIn("rewrite ^/api/(.*)$ /$1 break;", body)
        self.assertIn("proxy_pass $api_internal_url;", body)
        self.assertNotIn("client_max_body_size", body)
        self.assertNotIn("/api/gateway/", document)

    def test_a_missing_asset_is_a_404_and_other_paths_fall_back_to_the_shell(self):
        document = DASHBOARD_NGINX_CONFIG.read_text(encoding="utf-8")
        assets = re.search(r"location \^~ /assets/ \{(?P<body>.*?)\n    \}", document, re.DOTALL)
        fallback = re.search(r"location / \{(?P<body>.*?)\n    \}", document, re.DOTALL)

        self.assertIsNotNone(assets)
        self.assertIn("try_files $uri =404;", assets.group("body"))
        self.assertIsNotNone(fallback)
        self.assertIn("try_files $uri /index.html;", fallback.group("body"))


if __name__ == "__main__":
    unittest.main()
