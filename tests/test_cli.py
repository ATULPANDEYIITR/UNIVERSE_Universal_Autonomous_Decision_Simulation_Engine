import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from universe_engine.cli import main


class CliTests(unittest.TestCase):
    def test_default_scenario_runs_and_emits_json(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["run", "--iterations", "5", "--seed", "19", "--format", "json"])
        self.assertEqual(code, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["iterations"], 5)
        self.assertEqual(payload["seed"], 19)
        self.assertTrue(payload["agents"])

    def test_scenario_validation_command(self):
        scenario = {
            "name": "CLI test",
            "alternatives": [
                {"id": "one", "name": "One", "expected_value": 1},
                {"id": "two", "name": "Two", "expected_value": 2},
            ],
            "agents": [{"id": "agent", "name": "Agent", "strategy": "expected_value"}],
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scenario.json"
            path.write_text(json.dumps(scenario), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["validate", str(path)])
        self.assertEqual(code, 0)
        self.assertIn("Valid scenario", output.getvalue())

    def test_missing_scenario_file_returns_error(self):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = main(["run", "--scenario", "/not/a/real/scenario.json"])
        self.assertEqual(code, 2)
        self.assertIn("Unable to read scenario", errors.getvalue())

    def test_invalid_iterations_return_error(self):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = main(["run", "--iterations", "0"])
        self.assertEqual(code, 2)
        self.assertIn("iterations", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
