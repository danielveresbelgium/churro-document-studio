"""No model, Churro installation or display required."""
import os
from pathlib import Path
import tempfile
import unittest

HOME = tempfile.TemporaryDirectory()
os.environ["CHURRO_STUDIO_HOME"] = HOME.name

from churro_document_studio import backend, records, projects
from churro_document_studio.export import export
from churro_document_studio.segments import propose
from churro_document_studio.studio import Studio

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "inventory.png"


class Checks(unittest.TestCase):
    def test_isolation(self):
        self.assertEqual(backend.ROOT, Path(HOME.name))
        self.assertTrue(backend.ENGINE.is_file())
        self.assertTrue(callable(Studio))

    def test_segments(self):
        im, _ = projects.load_image(str(SAMPLE), 0)
        cuts = propose(im, 5, True)
        self.assertEqual([cuts[0], cuts[-1]], [0, im.height])
        self.assertEqual(len(set(cuts)), 6)
        self.assertEqual(cuts, sorted(cuts))

    def test_edit_export(self):
        raw = SAMPLE.with_suffix(".xml").read_text(encoding="utf8")
        table = records.parse(raw)
        records.setcell(table[1][1], "Cotton")
        record = dict(raw=raw, xml=records.serialize(table), rows={}, text="")
        self.assertIn("Cotton", export(record, "CSV", False, 0, ""))
        self.assertEqual(export(record, "XML", True, 0, ""), raw)

    def test_write_and_reopen(self):
        from types import SimpleNamespace
        w = SimpleNamespace(project={"source": str(SAMPLE), "records": []},
                            recovery=backend.ROOT / "recovery.json", warn=lambda _: None)
        target = backend.ROOT / "result.csv"
        self.assertTrue(Studio.target(w, target, "A,B"))
        self.assertEqual(target.read_text(), "A,B")
        self.assertFalse(Studio.target(w, SAMPLE, "blocked"))
