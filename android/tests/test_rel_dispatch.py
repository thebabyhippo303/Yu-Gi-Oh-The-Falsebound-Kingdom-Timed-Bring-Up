# SPDX-License-Identifier: GPL-3.0-only
"""Package checks use the public dispatch format. No disc or generated code needed."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rel_dispatch import read_map, verify_images, verify_symbols


class DispatchTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "rel-images.txt"
        self.rows = {i: f"m{i:03d}_" for i in range(7, 240)}
        self.specs = [f"{i}:any:0x81700000:{prefix}" for i, prefix in self.rows.items()]
        self.path.write_text("\n".join(self.specs) + "\n")

    def test_real_shape(self):
        payload, rows = read_map(self.path)
        self.assertEqual(rows, self.rows)
        self.assertEqual(payload, self.path.read_bytes())

    def test_bad_maps(self):
        for last in ("", self.specs[0], "240:any:0x81700000:m240_",
                     "239:any:0x81700000:m238_", "239:any:0x81800000:m239_",
                     "239:0x81700000:0:m239_", "0239:any:0x81700000:m239_"):
            with self.subTest(last=last):
                self.path.write_text("\n".join(self.specs[:-1] + [last]))
                with self.assertRaises(SystemExit):
                    read_map(self.path)

    def test_image_agreement(self):
        images = [dict(mid=i, prefix=p, relocatable_base="0x81700000")
                  for i, p in self.rows.items()]
        lift = dict(id="GYFEA4", images=images)
        self.assertEqual(verify_images(self.path, lift), self.path.read_bytes())
        images[0]["prefix"] = "m009_"
        with self.assertRaises(SystemExit):
            verify_images(self.path, lift)

    def test_partial_library(self):
        symbols = {p + s for p in self.rows.values()
                   for s in ("nimbus_get_module", "nimbus_core_build_id_v1", "nimbus_rel_delta")}
        symbols.update(("nimbus_get_module", "nimbus_core_build_id_v1", "nimbus_gx_stream"))
        verify_symbols(self.rows, symbols)
        for missing in ("m007_nimbus_core_build_id_v1", "m239_nimbus_rel_delta",
                        "m122_nimbus_get_module", "nimbus_get_module", "nimbus_gx_stream"):
            with self.assertRaises(SystemExit):
                verify_symbols(self.rows, symbols - {missing})


if __name__ == "__main__":
    unittest.main()
