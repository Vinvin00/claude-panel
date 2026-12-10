"""The Stop hook must not answer for the user: it leaves the question for the panel and returns."""
import glob, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

HOOK = str(Path(__file__).resolve().parents[1] / "hook.py")


class StopTests(unittest.TestCase):
    def test_question_is_left_for_the_panel_without_blocking(self):
        with tempfile.TemporaryDirectory() as home:
            os.makedirs(f"{home}/.claude-panel")
            Path(f"{home}/.claude-panel/alive").touch()
            event = {"session_id": "s1", "hook_event_name": "Stop", "last_assistant_message": "Ship it?"}
            out = subprocess.run([sys.executable, HOOK], input=json.dumps(event), capture_output=True,
                                 text=True, env={**os.environ, "HOME": home}, timeout=20).stdout
            self.assertEqual(out, "")
            [req] = glob.glob(f"{home}/.claude-panel/requests/*.json")
            self.assertEqual(json.load(open(req))["question"], "Ship it?")
