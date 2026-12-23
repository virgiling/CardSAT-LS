import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from script.MaxSAT_to_KNF import load_bounds
from script.WSNO_to_KNF import convert

DATA = Path(__file__).resolve().parents[1] / "data"


class BenchmarkInputs(unittest.TestCase):
    def test_maxsat24_uses_list_and_cost(self):
        manifest = DATA / "csv/MaxSAT24/satvbs.txt"
        bounds = DATA / "maxsat-2024-bounds.csv"
        selected = load_bounds(bounds, manifest)
        self.assertEqual(len(selected), 368)
        self.assertEqual(
            [f"{name}-sat" for name in selected], manifest.read_text().splitlines()
        )
        with bounds.open(encoding="utf-8-sig") as src:
            costs = {row["Name"]: int(row["cost"]) for row in csv.DictReader(src)}
        for name, value in selected.items():
            self.assertEqual(value, costs[name], name)
        self.assertEqual(selected["CircuitTraceCompaction-ctrl"], 15)

    def test_mvc_uses_soft_unit_bounds(self):
        bounds = load_bounds(DATA / "mvc-bounds.csv")
        self.assertEqual(len(bounds), 117)
        self.assertEqual(bounds["scc_rt_obama"], 4)

    def test_wsno_preserves_degree_and_combines_soft_units(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "test.ecnf"
            target = Path(folder) / "test.knf"
            source.write_text(
                "p wcnf 4 4 3\n3 2 -1 -2 -3 0\n3 1 1 4 0\n1 1 3 0\n1 1 4 0\n"
            )
            convert(source, target, soft_count=2, threshold=2)
            self.assertEqual(
                target.read_text(), "p knf 4 3\nk 2 -1 -2 -3 0\n1 4 0\nk 2 3 4 0\n"
            )

    def test_wsno_rejects_coefficient_pairs_in_soft_rows(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "wrong.ecnf"
            source.write_text("p wcnf 3 1 2\n1 1 1 3 0\n")
            with self.assertRaisesRegex(ValueError, "unit soft clause"):
                convert(source, Path(folder) / "out.knf", soft_count=1, threshold=1)
