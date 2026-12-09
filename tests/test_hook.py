import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK = os.path.join(os.path.dirname(__file__), "..", "plugins", "avg-wachter", "scripts", "hook.py")


def draai(prompt, cwd=None, config=None, invoer=None):
    with tempfile.TemporaryDirectory() as tmp:
        if config is not None:
            with open(os.path.join(tmp, ".avg-wachter.json"), "w") as f:
                json.dump(config, f)
        invoer = dict(invoer or {"hook_event_name": "UserPromptSubmit", "prompt": prompt}, cwd=cwd or tmp)
        r = subprocess.run([sys.executable, HOOK], input=json.dumps(invoer), capture_output=True, text=True,
                           env=dict(os.environ, HOME=tmp))
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else None


class TestPromptHook(unittest.TestCase):
    def test_schone_prompt_geen_uitvoer(self):
        self.assertIsNone(draai("Schrijf een functie die de elfproef controleert"))

    def test_bsn_blokkeert_zonder_waarde_te_lekken(self):
        uit = draai("Mail de klant met BSN 725763863 over zijn aanvraag")
        self.assertEqual(uit["decision"], "block")
        self.assertTrue(uit["hookSpecificOutput"]["suppressOriginalPrompt"])
        self.assertIn("[BSN-1]", uit["reason"])
        self.assertNotIn("725763863", uit["reason"])

    def test_telefoon_waarschuwt(self):
        uit = draai("Bel mevrouw Jansen op 0612345678 over haar afspraak")
        self.assertNotIn("decision", uit)
        context = uit["hookSpecificOutput"]["additionalContext"]
        self.assertIn("telefoonnummer", context)
        self.assertNotIn("0612345678", context)
        self.assertNotIn("0612345678", uit["systemMessage"])

    def test_doorlaatmarkering(self):
        uit = draai("#avg-ok mail de klant met BSN 725763863")
        self.assertNotIn("decision", uit)

    def test_testgegeven_blokkeert_niet(self):
        uit = draai("Valideer IBAN NL91ABNA0417164300 in de unittest")
        self.assertNotIn("decision", uit)

    def test_config_zet_bsn_op_waarschuwen(self):
        uit = draai("klant bsn 725763863", config={"modusPerType": {"bsn": "waarschuwen"}})
        self.assertNotIn("decision", uit)
        self.assertIn("BSN", uit["systemMessage"])

    def test_config_uit(self):
        self.assertIsNone(draai("klant bsn 725763863", config={"modusPerType": {"bsn": "uit"}}))

    def test_kapotte_invoer(self):
        r = subprocess.run([sys.executable, HOOK], input="geen json", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)

    def test_ander_event_doet_niets(self):
        r = subprocess.run([sys.executable, HOOK], input=json.dumps({"hook_event_name": "Stop"}),
                           capture_output=True, text=True)
        self.assertEqual(r.stdout, "")


def tool(naam, response):
    return draai(None, invoer={"hook_event_name": "PostToolUse", "tool_name": naam, "tool_response": response})


class TestToolUitvoer(unittest.TestCase):
    CSV = "naam,bsn,tel\nJan,725763863,0612345678\nPiet,162275869,0687654321\nJan,725763863,0612345678\n"

    def test_bash_bsn_geanonimiseerd_met_zelfde_vorm(self):
        resp = {"stdout": self.CSV, "stderr": "", "interrupted": False, "isImage": False}
        uit = tool("Bash", resp)
        nieuw = uit["hookSpecificOutput"]["updatedToolOutput"]
        self.assertEqual(set(nieuw), set(resp))
        self.assertNotIn("725763863", nieuw["stdout"])
        self.assertEqual(nieuw["stdout"].count("[BSN-1]"), 2)
        self.assertIn("[BSN-2]", nieuw["stdout"])
        self.assertNotIn("725763863", json.dumps(uit))

    def test_labels_gelden_over_meerdere_strings(self):
        uit = tool("Grep", {"regels": ["Jan bsn 725763863", "Weer bsn 725763863"]})
        self.assertEqual(uit["hookSpecificOutput"]["updatedToolOutput"]["regels"],
                         ["Jan bsn [BSN-1]", "Weer bsn [BSN-1]"])

    def test_alleen_telefoon_waarschuwt_zonder_vervangen(self):
        uit = tool("Read", {"file": {"content": "Bel Jan op 0612345678"}})
        self.assertNotIn("updatedToolOutput", uit["hookSpecificOutput"])
        self.assertIn("telefoonnummer", uit["hookSpecificOutput"]["additionalContext"])

    def test_schone_uitvoer_geen_antwoord(self):
        self.assertIsNone(tool("Bash", {"stdout": "Ran 40 tests OK", "stderr": ""}))

    def test_string_als_hele_uitvoer(self):
        uit = tool("Read", "bsn 725763863")
        self.assertEqual(uit["hookSpecificOutput"]["updatedToolOutput"], "bsn [BSN-1]")


class TestSchrijfControle(unittest.TestCase):
    def schrijf(self, tool_input):
        return draai(None, invoer={"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": tool_input})

    def test_plaatshouder_terugschrijven_geweigerd(self):
        uit = self.schrijf({"file_path": "/x/klanten.csv", "old_string": "Jan,[BSN-1]", "new_string": "Jan,[BSN-1],x"})
        self.assertEqual(uit["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_gewone_wijziging_mag(self):
        self.assertIsNone(self.schrijf({"file_path": "/x/a.py", "old_string": "a = 1", "new_string": "a = 2"}))


if __name__ == "__main__":
    unittest.main()
