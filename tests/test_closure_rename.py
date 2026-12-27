"""2026-12-27 の配布名・(import)名・親(project)参照名の検査。"""
import importlib
import importlib.metadata
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestClosureRename(unittest.TestCase):
    def test_distribution_metadata(self):
        dist = importlib.metadata.distribution("closure-scorer")
        self.assertEqual(dist.metadata["Name"], "closure-scorer")
        self.assertIn(
            "Homepage, https://github.com/sh-sunfaded/closure-scorer",
            dist.metadata.get_all("Project-URL") or [],
        )
        source = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('packages = ["closure_scorer"]', source)

    def test_package_and_adapter_import(self):
        package = importlib.import_module("closure_scorer")
        self.assertTrue(hasattr(package, "GaugeScorer"))
        core = importlib.import_module("closure_scorer._core")
        self.assertEqual(core.__name__, "closure_scorer._core")
        adapter = importlib.import_module("closure_scorer.closure_probe_adapter")
        self.assertTrue(hasattr(adapter, "GaugeScorer"))

    def test_parent_locator_uses_closure_probe(self):
        path = ROOT / "tests" / "_closure_probe.py"
        spec = importlib.util.spec_from_file_location("_closure_probe", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        source = path.read_text(encoding="utf-8")
        self.assertIn("CLOSURE_PROBE_PATH", source)
        self.assertIn('"closure_probe"', source)
        self.assertTrue(callable(module.require))


if __name__ == "__main__":
    unittest.main()
