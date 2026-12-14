import json
import unittest

import numpy as np

from churro_document_studio.restoration import engine
from churro_document_studio.restore_tools import settings


class RestorationChecks(unittest.TestCase):
    def test_selective_protection_after_reload(self):
        src = np.full((220, 360, 3), (199, 186, 152), dtype=np.uint8)
        src[50:58, 60:240] = 45
        recipe = dict(profile=5, state=[engine.PROFILES[5], [40, 30, 250, 180],
                                        [[1, 21, [(75, 55), (155, 55)]]]])
        state, _ = settings(json.loads(json.dumps(recipe)))
        out, labels = engine.restore(src, state)
        self.assertEqual(out.shape, src.shape)
        self.assertTrue((labels == 1).any())
        self.assertTrue((labels == 4).any())
        self.assertTrue(np.array_equal(out[labels == 4], src[labels == 4]))
        self.assertTrue(np.array_equal(out[:, 250:], src[:, 250:]))
        self.assertTrue(np.any(out != src))

    def test_cancel(self):
        def stop(progress):
            raise InterruptedError
        with self.assertRaises(InterruptedError):
            engine.restore(np.zeros((150, 200, 3), dtype=np.uint8),
                           (engine.PROFILES[0], None, []), stop)
