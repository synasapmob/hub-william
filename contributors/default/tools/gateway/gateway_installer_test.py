"""Gateway installer config merging without touching the real home directory."""

import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock


REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPT = REPO_ROOT / "contributors" / "default" / "tools" / "gateway" / "gateway.py"
GATEWAY_MD = (
    REPO_ROOT / "contributors" / "default" / "tools" / "gateway" / "gateway.md"
)
SPEC = importlib.util.spec_from_file_location(
    "gateway_installer", str(SCRIPT)
)
gateway = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gateway)


class GatewayInstallerTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory(prefix="hub-gateway-")
        self.addCleanup(self.home.cleanup)

    def write(self, relative, text):
        path = os.path.join(self.home.name, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_build_changes_preserves_unrelated_agent_configuration(self):
        codex_path = self.write(
            ".codex/config.toml",
            'model = "gpt-existing"\n\n[projects."/work"]\ntrust_level = "trusted"\n',
        )
        claude_path = self.write(
            ".claude/settings.json",
            json.dumps({"permissions": {"allow": ["Read"]}}),
        )
        grok_path = self.write(
            ".grok/config.toml",
            '[telemetry]\nenabled = false\n\n[model.grok-build]\nbase_url = "https://old.example.com"\n',
        )
        agy_path = self.write(
            ".gemini/antigravity-cli/settings.json",
            json.dumps({"theme": "system"}),
        )
        profile_path = self.write(".zshrc", "export KEEP_ME=true\n")

        with mock.patch.dict(os.environ, {"SHELL": "/bin/zsh"}, clear=False):
            changes = gateway.build_changes(
                self.home.name,
                "hw_test_gateway_key",
                "https://gateway.example.com",
                ["codex", "claude", "agy", "grok"],
            )

        self.assertIn('model = "gpt-existing"', changes[codex_path])
        self.assertIn('[projects."/work"]', changes[codex_path])
        self.assertIn("[model_providers.hub-william]", changes[codex_path])
        self.assertEqual(
            json.loads(changes[claude_path])["permissions"], {"allow": ["Read"]}
        )
        self.assertEqual(
            json.loads(changes[claude_path])["env"]["ANTHROPIC_AUTH_TOKEN"],
            "hw_test_gateway_key",
        )
        self.assertIn("[telemetry]", changes[grok_path])
        self.assertEqual(
            json.loads(changes[claude_path])["env"]["CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY"],
            "1",
        )
        self.assertNotIn("[model.grok-build]", changes[grok_path])
        self.assertIn(
            'cli_chat_proxy_base_url = "https://gateway.example.com/gateway/grok/v1"',
            changes[grok_path],
        )
        self.assertIn(
            'auth_provider_command = "printf %s hw_test_gateway_key"', changes[grok_path]
        )
        self.assertEqual(json.loads(changes[agy_path])["theme"], "system")
        self.assertEqual(json.loads(changes[agy_path])["modelProvider"], "gemini")
        self.assertIn("export KEEP_ME=true", changes[profile_path])
        self.assertIn(
            "GOOGLE_GEMINI_BASE_URL=https://gateway.example.com/gateway/gemini",
            changes[profile_path],
        )
        self.assertIn("GEMINI_API_KEY=hw_test_gateway_key", changes[profile_path])

    def test_gateway_url_requires_https_except_for_local_testing(self):
        self.assertEqual(
            gateway._validated_gateway_url("http://localhost:8080/"),
            "http://localhost:8080",
        )
        with self.assertRaises(ValueError):
            gateway._validated_gateway_url("http://gateway.example.com")

    def test_agy_managed_shell_block_is_replaced_without_duplication(self):
        original = (
            "export KEEP_ME=true\n"
            "# >>> hub-william agy >>>\n"
            "export GEMINI_API_KEY=old\n"
            "# <<< hub-william agy <<<\n"
        )
        updated = gateway._upsert_managed_block(
            original,
            "# >>> hub-william agy >>>",
            "# <<< hub-william agy <<<",
            "export GEMINI_API_KEY=new",
        )

        self.assertIn("export KEEP_ME=true", updated)
        self.assertNotIn("GEMINI_API_KEY=old", updated)
        self.assertEqual(updated.count("# >>> hub-william agy >>>"), 1)
        self.assertEqual(updated.count("GEMINI_API_KEY=new"), 1)

    def test_terminal_menu_uses_arrows_space_enter_and_escape(self):
        class Terminal:
            def __init__(self):
                self.output = ""

            def fileno(self):
                return 42

            def isatty(self):
                return False

            def flush(self):
                return None

            def write(self, value):
                self.output += value

        # Seed configured (codex) and detected (opencode) clients in isolated home.
        self.write(
            ".codex/config.toml",
            'model_provider = "hub-william"\n[model_providers.hub-william]\nname = "Hub William"\n',
        )
        os.makedirs(os.path.join(self.home.name, ".config", "opencode"), exist_ok=True)

        def choose(keys):
            terminal = Terminal()
            with mock.patch.object(
                gateway.shutil, "which", return_value=None
            ), mock.patch.object(
                gateway.termios, "tcgetattr", return_value=[]
            ), mock.patch.object(
                gateway.termios, "tcsetattr"
            ), mock.patch.object(
                gateway.tty, "setcbreak"
            ), mock.patch.object(
                gateway, "_read_key", side_effect=keys
            ):
                result = gateway.choose_agents(terminal, home=self.home.name)
            self.assertIn("Hub William configured", terminal.output)
            self.assertIn("Detected", terminal.output)
            self.assertIn("Not detected", terminal.output)
            self.assertIn("↑/↓ move", terminal.output)
            return result

        # Order: codex (configured), opencode (detected), then not-detected (claude, agy, grok, omp).
        # Down to opencode (unchecked with space) -> only codex remains.
        self.assertEqual(choose(["down", "space", "enter"]), ["codex"])
        # Down twice to claude (not detected) and space to toggle it on -> codex, claude, opencode.
        self.assertEqual(
            choose(["down", "down", "space", "enter"]),
            ["codex", "claude", "opencode"],
        )
        # Toggle uninstall mode on codex with left/right arrow.
        self.assertEqual(
            choose(["toggle_mode", "enter"]),
            [("codex", "remove"), ("opencode", "install")],
        )
        self.assertIsNone(choose(["escape"]))

    def test_raw_key_reader_recognizes_arrow_and_escape_sequences(self):
        read_fd, write_fd = os.pipe()
        try:
            os.write(write_fd, b"\x1b[B")
            self.assertEqual(gateway._read_key(read_fd), "down")
            os.write(write_fd, b"\x1b[C")
            self.assertEqual(gateway._read_key(read_fd), "toggle_mode")
            os.write(write_fd, b"\x1b")
            self.assertEqual(gateway._read_key(read_fd), "escape")
        finally:
            os.close(read_fd)
            os.close(write_fd)

    def test_unified_install_configures_codex_opencode_and_omp_in_one_run(self):
        terminal = io.StringIO()
        args = gateway.parse_args(
            ["--url=https://gateway.example.com", "--tool=codex,opencode,omp"]
        )

        def models(_url, _key, spec):
            if spec["id"] == "chatgpt":
                return [{"id": "gpt-6-sol"}]
            return []

        with mock.patch.object(
            gateway.getpass, "getpass", return_value="hw_live_test-install-key"
        ) as prompt, mock.patch.object(
            gateway, "_gateway_models", side_effect=models
        ) as gateway_models, mock.patch.object(
            gateway, "_codex_models", return_value=[]
        ):
            self.assertEqual(gateway.install(terminal, args, home=self.home.name), 0)

        prompt.assert_called_once_with("Hub William API key: ", stream=terminal)
        # Shared discovery runs once across opencode + omp (6 providers, not 12).
        self.assertEqual(gateway_models.call_count, len(gateway.OPENCODE_CATALOGUE))

        codex_text = Path(self.home.name, ".codex/config.toml").read_text(encoding="utf-8")
        self.assertIn("[model_providers.hub-william]", codex_text)

        opencode_doc = json.loads(
            Path(self.home.name, ".config/opencode/opencode.json").read_text(encoding="utf-8")
        )
        self.assertIn("hub-codex", opencode_doc["provider"])
        self.assertEqual(opencode_doc["model"], "hub-codex/gpt-6-sol")

        omp_text = Path(self.home.name, ".omp/agent/models.yml").read_text(encoding="utf-8")
        self.assertIn("hub-codex:", omp_text)
        self.assertIn("gpt-6-sol", omp_text)

    def test_remove_mode_strips_hub_config_without_prompting_for_key(self):
        self.write(
            ".codex/config.toml",
            'model_provider = "hub-william"\n'
            'model = "gpt-existing"\n\n'
            "[model_providers.hub-william]\n"
            'name = "Hub William"\n'
            'base_url = "https://gateway.example.com/gateway/openai/v1"\n'
            'experimental_bearer_token = "hw_secret"\n'
            'wire_api = "responses"\n',
        )
        self.write(
            ".config/opencode/opencode.json",
            json.dumps(
                {
                    "model": "hub-codex/gpt-6-sol",
                    "provider": {
                        "hub-codex": {"models": {"gpt-6-sol": {}}},
                        "personal": {"npm": "custom"},
                    },
                }
            ),
        )
        self.write(
            ".omp/agent/models.yml",
            "providers:\n"
            "  personal:\n"
            "    auth: none\n"
            "  # hub-william: providers begin\n"
            "  hub-codex:\n"
            "    baseUrl: \"https://gateway.example.com/gateway/openai/v1\"\n"
            "  # hub-william: providers end\n",
        )

        terminal = io.StringIO()
        args = gateway.parse_args(
            ["--url=https://gateway.example.com", "--tool=codex,opencode,omp", "--remove"]
        )
        with mock.patch.object(gateway.getpass, "getpass") as prompt:
            self.assertEqual(gateway.install(terminal, args, home=self.home.name), 0)

        prompt.assert_not_called()
        codex_text = Path(self.home.name, ".codex/config.toml").read_text(encoding="utf-8")
        self.assertNotIn("hub-william", codex_text)
        self.assertIn('model = "gpt-existing"', codex_text)

        opencode_doc = json.loads(
            Path(self.home.name, ".config/opencode/opencode.json").read_text(encoding="utf-8")
        )
        self.assertNotIn("hub-codex", opencode_doc["provider"])
        self.assertIn("personal", opencode_doc["provider"])
        self.assertNotIn("model", opencode_doc)

        omp_text = Path(self.home.name, ".omp/agent/models.yml").read_text(encoding="utf-8")
        self.assertNotIn("hub-codex", omp_text)
        self.assertIn("personal:", omp_text)

    def test_remove_mode_signs_grok_out_of_the_hub_key_first(self):
        changes = gateway.build_changes(
            self.home.name, "hw_test_gateway_key", "https://gateway.example.com", ["grok"]
        )
        (config, installed), = changes.items()
        config = self.write(".grok/config.toml", "[telemetry]\nenabled = false\n\n" + installed)
        auth = self.write(".grok/auth.json", '{"x": {"auth_mode": "external"}}')
        args = gateway.parse_args(
            ["--url=https://gateway.example.com", "--tool=grok", "--remove"]
        )

        # A login that stays would be sent to xAI once the Hub endpoints are gone.
        with mock.patch.object(gateway.subprocess, "run") as run:
            self.assertEqual(gateway.install(io.StringIO(), args, home=self.home.name), 1)
        self.assertEqual(run.call_args.args[0][1:], ["logout"])
        self.assertIn("cli_chat_proxy_base_url", Path(config).read_text(encoding="utf-8"))

        with mock.patch.object(
            gateway.subprocess, "run", side_effect=lambda *_, **__: os.unlink(auth)
        ):
            self.assertEqual(gateway.install(io.StringIO(), args, home=self.home.name), 0)
        left = Path(config).read_text(encoding="utf-8")
        self.assertIn("[telemetry]", left)
        for gone in ("gateway/grok", "hw_test_gateway_key", "Hub William"):
            self.assertNotIn(gone, left)

    def test_one_client_error_does_not_block_other_clients(self):
        self.write(".omp/agent/models.json", "{}")
        terminal = io.StringIO()
        args = gateway.parse_args(
            [
                "--url=https://gateway.example.com",
                "--key=hw_live_test-install-key",
                "--tool=codex,omp",
            ]
        )
        with mock.patch.object(
            gateway, "_gateway_models", return_value=[{"id": "gpt-6-sol"}]
        ):
            exit_code = gateway.install(terminal, args, home=self.home.name)

        self.assertEqual(exit_code, 1)
        self.assertIn("codex      installed", terminal.getvalue())
        self.assertIn("omp        error", terminal.getvalue())
        self.assertTrue(os.path.isfile(os.path.join(self.home.name, ".codex/config.toml")))

    def test_main_opens_tty_as_separate_read_and_write_streams(self):
        import pty

        master, slave = pty.openpty()
        slave_name = os.ttyname(slave)
        try:
            real_open = open

            def open_tty(path, *args, **kwargs):
                if path == "/dev/tty":
                    return real_open(slave_name, *args, **kwargs)
                return real_open(path, *args, **kwargs)

            with mock.patch("builtins.open", side_effect=open_tty), mock.patch.object(
                gateway, "choose_agents", return_value=None
            ):
                self.assertEqual(
                    gateway.main(["--url=https://gateway.example.com"]), 0
                )
        finally:
            os.close(master)
            os.close(slave)

    def test_enter_flow_prompts_once_and_writes_the_key_to_selected_configs(self):
        destination = os.path.join(self.home.name, "config.toml")
        terminal = io.StringIO()
        with mock.patch.dict(
            os.environ,
            {"HUB_WILLIAM_GATEWAY_URL": "https://gateway.example.com"},
            clear=False,
        ), mock.patch.object(
            gateway, "choose_agents", return_value=["codex", "claude"]
        ), mock.patch.object(
            gateway.getpass, "getpass", return_value="hw_live_test-install-key"
        ) as prompt, mock.patch.object(
            gateway,
            "build_changes",
            return_value={destination: "api_key = \"hw_live_test-install-key\"\n"},
        ):
            self.assertEqual(
                gateway.install(terminal, gateway.parse_args([])), 0
            )

        prompt.assert_called_once_with("Hub William API key: ", stream=terminal)
        with open(destination, encoding="utf-8") as handle:
            self.assertIn("hw_live_test-install-key", handle.read())

    def test_key_flag_skips_the_hidden_prompt_and_injects_on_enter(self):
        destination = os.path.join(self.home.name, "config.toml")
        terminal = io.StringIO()
        args = gateway.parse_args(
            [
                "--url=https://gateway.example.com",
                "--key=hw_live_test-install-key",
            ]
        )
        with mock.patch.object(
            gateway, "choose_agents", return_value=["codex"]
        ), mock.patch.object(
            gateway.getpass, "getpass"
        ) as prompt, mock.patch.object(
            gateway,
            "build_changes",
            return_value={destination: "api_key = \"hw_live_test-install-key\"\n"},
        ):
            self.assertEqual(gateway.install(terminal, args), 0)

        prompt.assert_not_called()
        with open(destination, encoding="utf-8") as handle:
            self.assertIn("hw_live_test-install-key", handle.read())

    def test_url_flag_overrides_the_environment_origin(self):
        args = gateway.parse_args(["--url=https://from-flag.example"])
        self.assertEqual(args.url, "https://from-flag.example")
        self.assertIsNone(args.key)

    def test_invalid_key_flag_fails_before_the_picker(self):
        terminal = io.StringIO()
        args = gateway.parse_args(
            ["--url=https://gateway.example.com", "--key=short"]
        )
        with mock.patch.object(gateway, "choose_agents") as choose:
            with self.assertRaises(ValueError):
                gateway.install(terminal, args)
        choose.assert_not_called()

    def test_gateway_markdown_documents_the_written_config(self):
        markdown = GATEWAY_MD.read_text(encoding="utf-8")
        self.assertIn('model_provider = "hub-william"', markdown)
        self.assertIn("[model_providers.hub-william]", markdown)
        self.assertIn("/gateway/openai/v1", markdown)
        self.assertIn("experimental_bearer_token", markdown)
        self.assertIn('wire_api = "responses"', markdown)
        self.assertIn("ANTHROPIC_BASE_URL", markdown)
        self.assertIn("CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY", markdown)
        self.assertIn("auth_provider_command", markdown)
        self.assertIn("cli_chat_proxy_base_url", markdown)
        self.assertIn("/gateway/claude", markdown)
        self.assertIn("/gateway/grok/v1", markdown)
        self.assertIn("/gateway/gemini", markdown)
        self.assertIn("GOOGLE_GEMINI_BASE_URL", markdown)
        self.assertIn("GEMINI_API_KEY", markdown)
        self.assertIn("~/.codex/config.toml", markdown)
        self.assertIn("gateway.sh | bash -s -- 'YOUR_GATEWAY_KEY'", markdown)
        self.assertIn("hidden prompt", markdown)


if __name__ == "__main__":
    unittest.main()
