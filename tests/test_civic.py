import unittest
from scripts.civic import culture_parse, accident_parse, enrich_counts
class CivicTest(unittest.TestCase):
    def test_tables_split_across_two_tables(self):
        html='<table><caption>İllere göre sinema salonu, 2025</caption><tr><td>1.</td><td>İzmir</td><td>103</td></tr></table><table aria-label="İllere göre sinema salonu, 2025 (devamı)"><tr><td>2.</td><td>Adana</td><td>25</td></tr></table>'
        period, rows=culture_parse(html,{"izmir","adana"})
        self.assertEqual(period,"2025")
        self.assertEqual(rows,{"izmir":103,"adana":25})
        with self.assertRaises(ValueError): culture_parse(html,{"izmir","adana","ankara"})
    def test_national_density(self):
        rows=enrich_counts({"a":5,"b":10},{"a":{"population":100},"b":{"population":1000}},"count","density",100)
        self.assertAlmostEqual(rows["tr"]["density"],15/1100*100,places=3)
    def test_road_csv(self):
        rows=accident_parse("İl,Ölü,Yaralı,100 bin kişide ölü\nİzmir,30,40,1.0\n",{"izmir"})
        self.assertEqual(rows["izmir"]["road_injuries"],40)
