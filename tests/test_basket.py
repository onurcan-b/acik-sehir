import unittest
from scripts.basket import parse
class BasketTest(unittest.TestCase):
    def test_parse(self):
        baseline, rows = parse("date,index,coverage,baseline_date\n2026-09-05,100,0.89,2026-09-05\n2026-09-06,101,0.9,2026-09-05\n")
        self.assertEqual(baseline, "2026-09-05")
        self.assertEqual(rows[-1]["index"], 101)
    def test_reject_invalid_coverage(self):
        with self.assertRaises(ValueError):
            parse("date,index,coverage,baseline_date\n2026-09-05,100,1.1,2026-09-05\n")
