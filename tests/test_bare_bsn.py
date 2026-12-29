import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "avg-wachter", "scripts"))

from avg_wachter import config as cfg  # noqa: E402
from avg_wachter.engine import filter_op_score, scan  # noqa: E402


def modes(text):
    config = cfg.STANDAARD
    return [cfg.modus_voor(config, v.type, v.score)
            for v in filter_op_score(scan(text), config["minimaleZekerheid"]) if v.type == "bsn"]


class BareBsnTest(unittest.TestCase):
    def test_bare_number_warns(self):
        self.assertEqual(modes("Zoek 725763863 op"), [cfg.WAARSCHUWEN])
        self.assertEqual(modes("Wat weet je van Jan Jansen, 725763863?"), [cfg.WAARSCHUWEN])

    def test_technical_context_stays_silent(self):
        self.assertEqual(modes("Order 725763863 is nog niet geleverd"), [])
        self.assertEqual(modes("/var/log/725763863"), [])

    def test_failing_check_and_eight_digits_stay_silent(self):
        self.assertEqual(modes("Zoek 725763864 op"), [])
        self.assertEqual(modes("Zoek 10000008 op"), [])

    def test_option_turns_it_off(self):
        self.assertEqual(scan("Zoek 725763863 op", losse_bsn=False)[0].score, 0.5)

    def test_option_in_project_file(self):
        hook = os.path.join(os.path.dirname(__file__), "..", "plugins", "avg-wachter", "scripts", "hook.py")
        with tempfile.TemporaryDirectory() as folder:
            data = {"hook_event_name": "UserPromptSubmit", "prompt": "Zoek 725763863 op", "cwd": folder}

            def run():
                return subprocess.run([sys.executable, hook], input=json.dumps(data).encode(),
                                      capture_output=True, check=True, env=dict(os.environ, HOME=folder,
                                                                                USERPROFILE=folder)).stdout

            self.assertIn(b"BSN", run())
            with open(os.path.join(folder, ".avg-wachter.json"), "w", encoding="utf-8") as f:
                f.write('{"losseBsnMelden": false}')
            self.assertEqual(run(), b"")

    def test_plugin_setting_and_file_precedence(self):
        with tempfile.TemporaryDirectory() as folder:
            env = {"HOME": folder, "USERPROFILE": folder, "CLAUDE_PLUGIN_OPTION_LOSSE_BSN_MELDEN": "false"}
            with mock.patch.dict(os.environ, env):
                self.assertFalse(cfg.laad(folder)["losseBsnMelden"])
                with open(os.path.join(folder, ".avg-wachter.json"), "w", encoding="utf-8") as f:
                    f.write('{"losseBsnMelden": true}')
                self.assertTrue(cfg.laad(folder)["losseBsnMelden"])

    def test_plugin_manifest_declares_the_setting(self):
        path = os.path.join(os.path.dirname(__file__), "..", "plugins", "avg-wachter", ".claude-plugin", "plugin.json")
        with open(path, encoding="utf-8") as f:
            self.assertIs(json.load(f)["userConfig"]["losse_bsn_melden"]["default"], True)


if __name__ == "__main__":
    unittest.main()
