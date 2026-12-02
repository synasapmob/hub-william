"""End-to-end tests for the server-rendered bash install.sh gateway installer."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import pty
import select
import shutil
import subprocess
import tempfile
import threading
import unittest


FRONTEND_ROOT = Path(__file__).resolve().parents[3]
REPO_ROOT = FRONTEND_ROOT.parents[1]
INSTALL_SH = REPO_ROOT / "apps" / "api" / "src" / "api" / "gateway" / "install.sh"


class MockGatewayHandler(BaseHTTPRequestHandler):
    expected_key = "hw_live_test_key_1234"
    requests_seen = []

    def log_message(self, format, *args):  # noqa: A002
        return None

    def do_GET(self):  # noqa: N802
        MockGatewayHandler.requests_seen.append(self.path)
        auth = self.headers.get("Authorization")
        if auth != f"Bearer {MockGatewayHandler.expected_key}":
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"code":"invalid_gateway_key"}')
            return

        if self.path.startswith("/gateway/openai/v1/models"):
            payload = {"data": [{"id": "gpt-6-sol", "display_name": "GPT-6 Sol"}]}
        elif self.path.startswith("/gateway/claude/v1/models"):
            payload = {
                "data": [
                    {
                        "id": "claude-opus-5-5",
                        "display_name": "Claude Opus 5.5",
                        "capabilities": {
                            "effort": {
                                "supported": True,
                                "low": {"supported": True},
                                "medium": {"supported": True},
                                "high": {"supported": True},
                            }
                        },
                    }
                ]
            }
        else:
            payload = {"data": []}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class InstallShTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), MockGatewayHandler)
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.home = tempfile.TemporaryDirectory(prefix="hub-install-sh-")
        self.addCleanup(self.home.cleanup)
        MockGatewayHandler.requests_seen = []

    def rendered_script(self, base_url=None):
        target = base_url or f"http://127.0.0.1:{self.port}"
        return INSTALL_SH.read_text(encoding="utf-8").replace(
            "__HUB_WILLIAM_BASE_URL__", target
        )

    def run_piped_bash(self, script_text, args, extra_env=None):
        env = {
            "HOME": self.home.name,
            "PATH": os.environ["PATH"],
            "SHELL": "/bin/zsh",
            "NO_COLOR": "1",
        }
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            ["bash", "-s", "--", *args],
            input=script_text,
            text=True,
            capture_output=True,
            env=env,
            timeout=20,
        )

    def test_piped_bash_installs_all_clients_with_server_injected_url(self):
        # Pre-seed existing settings to confirm non-Hub fields survive.
        codex_dir = Path(self.home.name, ".codex")
        codex_dir.mkdir(parents=True)
        (codex_dir / "config.toml").write_text(
            'model = "gpt-existing"\n\n[projects."/work"]\ntrust_level = "trusted"\n',
            encoding="utf-8",
        )
        claude_dir = Path(self.home.name, ".claude")
        claude_dir.mkdir(parents=True)
        (claude_dir / "settings.json").write_text(
            json.dumps({"permissions": {"allow": ["Read"]}}),
            encoding="utf-8",
        )

        result = self.run_piped_bash(
            self.rendered_script(),
            ["--tool", "all", MockGatewayHandler.expected_key],
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr + result.stdout)

        codex_text = (codex_dir / "config.toml").read_text(encoding="utf-8")
        self.assertIn('model = "gpt-existing"', codex_text)
        self.assertIn('[projects."/work"]', codex_text)
        self.assertIn("[model_providers.hub-william]", codex_text)
        self.assertIn(f"http://127.0.0.1:{self.port}/gateway/openai/v1", codex_text)

        claude_doc = json.loads((claude_dir / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(claude_doc["permissions"], {"allow": ["Read"]})
        self.assertEqual(
            claude_doc["env"]["ANTHROPIC_AUTH_TOKEN"], MockGatewayHandler.expected_key
        )
        self.assertEqual(
            claude_doc["env"]["ANTHROPIC_BASE_URL"],
            f"http://127.0.0.1:{self.port}/gateway/claude",
        )

        grok_text = Path(self.home.name, ".grok/config.toml").read_text(encoding="utf-8")
        self.assertIn("[model.grok-build]", grok_text)

        agy_doc = json.loads(
            Path(self.home.name, ".gemini/antigravity-cli/settings.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(agy_doc["modelProvider"], "gemini")
        zshrc = Path(self.home.name, ".zshrc").read_text(encoding="utf-8")
        self.assertIn("GOOGLE_GEMINI_BASE_URL=", zshrc)

        opencode_doc = json.loads(
            Path(self.home.name, ".config/opencode/opencode.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertIn("hub-codex", opencode_doc["provider"])
        self.assertIn("hub-claude", opencode_doc["provider"])
        self.assertEqual(opencode_doc["model"], "hub-codex/gpt-6-sol")

        omp_text = Path(self.home.name, ".omp/agent/models.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("hub-codex:", omp_text)
        self.assertIn("hub-claude:", omp_text)

        # Shared discovery runs once per provider even when both opencode and omp run.
        self.assertEqual(
            len([p for p in MockGatewayHandler.requests_seen if "openai" in p]), 1
        )

    def test_works_without_python3_or_node_on_path(self):
        # Build a restricted bin dir containing only core POSIX/curl utilities (no python3, no node).
        minimal_bin = Path(self.home.name, "minbin")
        minimal_bin.mkdir()
        for tool in (
            "bash",
            "sh",
            "awk",
            "sed",
            "grep",
            "curl",
            "cat",
            "mkdir",
            "chmod",
            "cp",
            "mv",
            "rm",
            "mktemp",
            "dirname",
            "basename",
            "tr",
            "stty",
        ):
            found = shutil.which(tool)
            if found:
                os.symlink(found, minimal_bin / tool)

        result = self.run_piped_bash(
            self.rendered_script(),
            ["--tool", "codex,claude,agy,grok,opencode,omp", MockGatewayHandler.expected_key],
            extra_env={"PATH": str(minimal_bin)},
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr + result.stdout)
        self.assertIn("[model_providers.hub-william]", Path(self.home.name, ".codex/config.toml").read_text(encoding="utf-8"))
        claude_doc = json.loads(Path(self.home.name, ".claude/settings.json").read_text(encoding="utf-8"))
        self.assertEqual(claude_doc["env"]["ANTHROPIC_AUTH_TOKEN"], MockGatewayHandler.expected_key)
        opencode_doc = json.loads(Path(self.home.name, ".config/opencode/opencode.json").read_text(encoding="utf-8"))
        self.assertIn("hub-codex", opencode_doc["provider"])
        omp_text = Path(self.home.name, ".omp/agent/models.yml").read_text(encoding="utf-8")
        self.assertIn("hub-claude:", omp_text)

    def test_remove_mode_cleans_managed_blocks(self):
        self.run_piped_bash(
            self.rendered_script(),
            ["--tool", "all", MockGatewayHandler.expected_key],
        )
        result = self.run_piped_bash(
            self.rendered_script(),
            ["--tool", "all", "--remove"],
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr + result.stdout)
        self.assertNotIn(
            "hub-william",
            Path(self.home.name, ".codex/config.toml").read_text(encoding="utf-8"),
        )
        self.assertNotIn(
            "GOOGLE_GEMINI_BASE_URL",
            Path(self.home.name, ".zshrc").read_text(encoding="utf-8"),
        )
        opencode_doc = json.loads(
            Path(self.home.name, ".config/opencode/opencode.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertNotIn("provider", opencode_doc)
        omp_text = Path(self.home.name, ".omp/agent/models.yml").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("hub-codex:", omp_text)

    def test_interactive_pty_picker_groups_tools_and_toggles_with_space(self):
        minimal_bin = Path(self.home.name, "minbin")
        minimal_bin.mkdir()
        for tool in (
            "bash",
            "sh",
            "awk",
            "sed",
            "grep",
            "curl",
            "cat",
            "mkdir",
            "chmod",
            "cp",
            "mv",
            "rm",
            "mktemp",
            "dirname",
            "basename",
            "tr",
            "stty",
        ):
            found = shutil.which(tool)
            if found:
                os.symlink(found, minimal_bin / tool)

        Path(self.home.name, ".codex").mkdir(parents=True)
        Path(self.home.name, ".codex/config.toml").write_text(
            '[model_providers.hub-william]\nname = "Hub William"\n',
            encoding="utf-8",
        )
        Path(self.home.name, ".config/opencode").mkdir(parents=True)

        script_file = Path(self.home.name, "install.sh")
        script_file.write_text(self.rendered_script(), encoding="utf-8")

        master, slave = pty.openpty()
        env = {
            "HOME": self.home.name,
            "PATH": str(minimal_bin),
            "SHELL": "/bin/zsh",
            "NO_COLOR": "1",
        }
        proc = subprocess.Popen(
            ["bash", str(script_file), MockGatewayHandler.expected_key],
            stdin=subprocess.DEVNULL,
            stdout=slave,
            stderr=slave,
            preexec_fn=lambda: (os.setsid(), __import__("fcntl").ioctl(slave, __import__("termios").TIOCSCTTY, 0)),
            env=env,
        )
        os.close(slave)

        output = b""
        deadline = 10.0
        sent_keys = False
        try:
            while proc.poll() is None and deadline > 0:
                ready, _, _ = select.select([master], [], [], 0.2)
                if ready:
                    chunk = os.read(master, 4096)
                    if not chunk:
                        break
                    output += chunk
                    if not sent_keys and b"esc quit" in output:
                        # Uncheck opencode (2nd row) then press Enter.
                        os.write(master, b"\x1b[B \r")
                        sent_keys = True
                else:
                    deadline -= 0.2
            proc.wait(timeout=5)
        finally:
            try:
                while select.select([master], [], [], 0.05)[0]:
                    chunk = os.read(master, 4096)
                    if not chunk:
                        break
                    output += chunk
            except OSError:
                pass
            os.close(master)

        text = output.decode("utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, msg=text)
        self.assertIn("Hub William configured", text)
        self.assertIn("Detected", text)
        self.assertIn("Not detected", text)
        self.assertIn("codex      refreshed", text)
        self.assertFalse(
            Path(self.home.name, ".config/opencode/opencode.json").exists()
        )


if __name__ == "__main__":
    unittest.main()
