import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "plugins", "avg-wachter")


class WindowsTest(unittest.TestCase):
    def test_utf8_output_with_ansi_default(self):
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        data = {"hook_event_name": "UserPromptSubmit", "prompt": "\u00c1gnes, BSN 725763863 \U0001F44D"}
        out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "hook.py")],
                             input=json.dumps(data, ensure_ascii=False).encode("utf-8"),
                             capture_output=True, env=env, check=True).stdout
        reason = json.loads(out.decode("utf-8"))["reason"]
        self.assertIn("\u00c1gnes, BSN [BSN-1] \U0001F44D", reason)

    def test_powershell_is_checked(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            matcher = json.load(f)["hooks"]["PostToolUse"][0]["matcher"]
        self.assertIn("PowerShell", matcher.split("|"))


if __name__ == "__main__":
    unittest.main()
