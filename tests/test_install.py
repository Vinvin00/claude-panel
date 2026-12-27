"""install.sh must be safe to run twice: it should not duplicate its hooks.
--remove must drop this repo's hooks and only the panel's own status line.
"""
import json, os, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL = str(ROOT / "install.sh")
HOOK = str(ROOT / "hook.py")
EVENTS = [
    "SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse",
    "PermissionRequest", "Notification", "Stop", "SubagentStop", "SessionEnd",
]
UNRELATED_SESSION_START = {
    "hooks": [{"type": "command", "command": "/usr/bin/true unrelated-session-start"}],
}
UNRELATED_PRE_TOOL = {
    "matcher": "Bash",
    "hooks": [{"type": "command", "command": "echo unrelated-pretool"}],
}
OWN_STATUS_LINE = {
    "type": "command",
    "command": "/usr/bin/python3 /opt/user/my-statusline.py",
}


def panel_hook_commands(entries):
    commands = []
    for entry in entries:
        for hook in entry.get("hooks", []):
            command = hook.get("command", "")
            if HOOK in command:
                commands.append(command)
    return commands


def isolated_install_env(tmp):
    """Temp HOME and settings, with a fake swiftc so the Swift build never runs."""
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    settings = os.path.join(tmp, "settings.json")
    # Fail the Swift build so install.sh stops after writing settings
    # and never pkills or opens a real Claude Panel.
    bindir = os.path.join(tmp, "bin")
    os.makedirs(bindir)
    swiftc = os.path.join(bindir, "swiftc")
    with open(swiftc, "w") as f:
        f.write("#!/bin/sh\nexit 1\n")
    os.chmod(swiftc, 0o755)
    env = {
        **os.environ,
        "HOME": home,
        "CLAUDE_SETTINGS": settings,
        "PATH": bindir + os.pathsep + os.environ.get("PATH", ""),
    }
    return settings, env


def run_install(env, *args):
    return subprocess.run(
        [INSTALL, *args], env=env, cwd=str(ROOT),
        capture_output=True, text=True, timeout=30,
    )


def load_settings(path):
    with open(path) as f:
        return json.load(f)


def write_settings(path, data):
    with open(path, "w") as f:
        json.dump(data, f)


class InstallTests(unittest.TestCase):
    def test_second_run_does_not_duplicate_hooks(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "home")
            os.makedirs(home)
            settings = os.path.join(tmp, "settings.json")
            # Fail the Swift build so install.sh stops after writing settings
            # and never pkills or opens a real Claude Panel.
            bindir = os.path.join(tmp, "bin")
            os.makedirs(bindir)
            swiftc = os.path.join(bindir, "swiftc")
            with open(swiftc, "w") as f:
                f.write("#!/bin/sh\nexit 1\n")
            os.chmod(swiftc, 0o755)
            env = {
                **os.environ,
                "HOME": home,
                "CLAUDE_SETTINGS": settings,
                "PATH": bindir + os.pathsep + os.environ.get("PATH", ""),
            }
            for _ in range(2):
                subprocess.run(
                    [INSTALL], env=env, cwd=str(ROOT),
                    capture_output=True, text=True, timeout=30,
                )
                self.assertTrue(os.path.isfile(settings))
                with open(settings) as f:
                    hooks = json.load(f).get("hooks", {})
                for event in EVENTS:
                    commands = panel_hook_commands(hooks.get(event, []))
                    self.assertEqual(commands, [f"/usr/bin/python3 {HOOK}"], event)

    def test_remove_drops_panel_hooks_and_keeps_unrelated_hooks(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings, env = isolated_install_env(tmp)
            write_settings(settings, {
                "hooks": {
                    "SessionStart": [UNRELATED_SESSION_START],
                    "PreToolUse": [UNRELATED_PRE_TOOL],
                },
            })
            run_install(env)
            installed = load_settings(settings).get("hooks", {})
            for event in EVENTS:
                self.assertEqual(
                    panel_hook_commands(installed.get(event, [])),
                    [f"/usr/bin/python3 {HOOK}"],
                    event,
                )
            result = run_install(env, "--remove")
            self.assertEqual(result.returncode, 0, result.stderr)
            hooks = load_settings(settings).get("hooks", {})
            for event, entries in hooks.items():
                self.assertEqual(panel_hook_commands(entries), [], event)
            self.assertEqual(hooks.get("SessionStart"), [UNRELATED_SESSION_START])
            self.assertEqual(hooks.get("PreToolUse"), [UNRELATED_PRE_TOOL])

    def test_remove_deletes_panel_status_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings, env = isolated_install_env(tmp)
            run_install(env)
            status = load_settings(settings).get("statusLine", {})
            self.assertIn("claude-panel", status.get("command", ""))
            result = run_install(env, "--remove")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("statusLine", load_settings(settings))

    def test_remove_leaves_user_status_line_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings, env = isolated_install_env(tmp)
            write_settings(settings, {"statusLine": OWN_STATUS_LINE})
            run_install(env)
            self.assertEqual(load_settings(settings).get("statusLine"), OWN_STATUS_LINE)
            result = run_install(env, "--remove")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(load_settings(settings).get("statusLine"), OWN_STATUS_LINE)
