"""install.sh must be safe to run twice: it should not duplicate its hooks."""
import json, os, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL = str(ROOT / "install.sh")
HOOK = str(ROOT / "hook.py")
EVENTS = [
    "SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse",
    "PermissionRequest", "Notification", "Stop", "SubagentStop", "SessionEnd",
]


def panel_hook_commands(entries):
    commands = []
    for entry in entries:
        for hook in entry.get("hooks", []):
            command = hook.get("command", "")
            if HOOK in command:
                commands.append(command)
    return commands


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
