import sys, unittest
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import live

class LiveTests(unittest.TestCase):
    def test_pending_is_missing(self):
        self.assertIsNone(live.pharmacy({"date":"2026-12-28","published":False,"status":"pending","total":0},"2026-12-28",100000))
    def test_published_zero(self):
        self.assertEqual(live.pharmacy({"date":"2026-12-28","published":True,"status":"official_empty","total":0},"2026-12-28",100000)["duty_pharmacies"],0)
    def test_stale_station_is_missing(self):
        p={"objects":[{"City_Title":"İzmir","Values":{"Date":"2026-12-26T12:00:00","PM25":25}}]}
        with self.assertRaises(ValueError): live.air(p,{"izmir"},datetime(2026,12,28,12,tzinfo=timezone.utc))
    def test_station_median(self):
        p={"objects":[{"City_Title":"İzmir","Values":{"Date":"2026-12-28T13:00:00","PM25":x}} for x in (10,30)]}
        row=live.air(p,{"izmir"},datetime(2026,12,28,12,tzinfo=timezone.utc))[0]["izmir"]
        self.assertEqual(row["observed_pm25"],20)
        self.assertEqual(row["observed_pm25_stations"],2)
    def test_fuel_split_istanbul(self):
        text="il_kodu,il,benzin_tl,motorin_tl,lpg_tl,yururluk\n341,İstanbul Anadolu Yakası,70,80,40,2026-12-28\n342,İstanbul Avrupa Yakası,72,82,42,2026-12-28"
        self.assertEqual(live.fuel(text,{"istanbul"})[0]["istanbul"]["fuel_petrol"],71)
    def test_polygon_with_hole(self):
        self.assertTrue(live.inside_ring(1,1,[[0,0],[2,0],[2,2],[0,2],[0,0]]))
        self.assertFalse(live.inside_ring(3,3,[[0,0],[2,0],[2,2],[0,2],[0,0]]))

if __name__=="__main__": unittest.main()
