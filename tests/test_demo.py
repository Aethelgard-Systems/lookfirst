"""Tests for the scripted offline demo and decision manipulation."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from lookfirst import demo


class TestDemo(unittest.TestCase):
    def test_demo_escapes_only_characters_missing_from_the_stream_encoding(self):
        for encoding, expected in (("cp1251", r"\xdcberwiesen –"), ("cp1252", "Überwiesen –")):
            with self.subTest(encoding=encoding):
                raw = io.BytesIO()
                with io.TextIOWrapper(raw, encoding=encoding) as stream, redirect_stdout(stream):
                    demo.say("Überwiesen –")
                    self.assertIn(expected, raw.getvalue().decode(encoding))

    def test_redirected_gbk_output_keeps_utf8_audit_log(self):
        raw = io.BytesIO()
        with tempfile.TemporaryDirectory() as tmp, io.TextIOWrapper(raw, encoding="gbk") as stream:
            with redirect_stdout(stream):
                self.assertEqual(demo.run_demo(answer="y", keep=tmp), 0)
            stream.flush()
            output = raw.getvalue().decode("gbk")
            self.assertIn(r"\xdcberwiesen", output)
            self.assertIn("verify-log: OK", output)
            self.assertIn("verify-log: TAMPERED", output)
            self.assertEqual(stream.errors, "strict")

            log = (Path(tmp) / "lookfirst-audit.jsonl").read_text(encoding="utf-8")
            entries = [json.loads(line) for line in log.splitlines()]
            self.assertTrue(any("–" in e.get("summary", "") for e in entries))

    def test_demo_yes_and_no_manipulates_exact_decision_entry(self):
        for ans in ("y", "n"):
            with self.subTest(answer=ans):
                with tempfile.TemporaryDirectory() as tmp:
                    d = Path(tmp)
                    rc = demo.run_demo(answer=ans, keep=str(d))
                    self.assertEqual(rc, 0)
                    log_file = d / "lookfirst-audit.jsonl"
                    self.assertTrue(log_file.exists())
                    lines = [json.loads(l) for l in log_file.read_text(encoding="utf-8").splitlines()]
                    
                    # Finde den manipulierten Eintrag (by='auto', note='approved automatically')
                    tampered = [e for e in lines if e.get("by") == "auto"]
                    self.assertEqual(len(tampered), 1, "Genau ein Eintrag muss manipuliert sein")
                    self.assertEqual(tampered[0]["event"], "decision", "Manipulierter Eintrag muss das decision-Event sein")
                    self.assertEqual(tampered[0]["tool"], "ueberweisung", "Manipulierter Eintrag muss das Tool ueberweisung betreffen")
                    self.assertEqual(tampered[0]["seq"], 6, "Decision fuer ueberweisung muss Eintrag #6 sein")

                    # Bei Ablehnung (ans='n') muss der Grund 'user rejected' lauten (nicht 'action=accept')
                    if ans == "n":
                        # Beachte: tampered[0] hat by='auto' bekommen, aber vorher war die decision deny mit 'user rejected'
                        self.assertEqual(tampered[0]["decision"], "deny")
                        self.assertEqual(tampered[0]["note"], "approved automatically")

    def test_find_decision_index_without_decision_raises_error(self):
        sample_lines = [
            json.dumps({"seq": 1, "event": "start", "tool": "init"}),
            json.dumps({"seq": 2, "event": "call", "tool": "kontostand"}),
            json.dumps({"seq": 3, "event": "result", "tool": "kontostand"}),
        ]
        with self.assertRaises(RuntimeError) as cm:
            demo.find_decision_index(sample_lines)
        self.assertIn("no 'decision' entry", str(cm.exception))

    def test_find_decision_index_selects_ueberweisung_decision(self):
        sample_lines = [
            json.dumps({"seq": 1, "event": "start"}),
            json.dumps({"seq": 2, "event": "decision", "tool": "anderes_tool"}),
            json.dumps({"seq": 3, "event": "decision", "tool": "ueberweisung"}),
        ]
        self.assertEqual(demo.find_decision_index(sample_lines), 2)


if __name__ == "__main__":
    unittest.main()
