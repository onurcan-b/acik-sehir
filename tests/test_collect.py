import unittest
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from pathlib import Path
import csv
import json
from scripts.collect import model_rows, traffic_rows, write_outputs, hour, TR

NOW=datetime(2026,12,27,12,tzinfo=timezone.utc)
class Tests(unittest.TestCase):
    def test_model_excludes_future_and_null(self):
        def fake(url,params):
            ts=["2026-12-27T11:00","2026-12-27T12:00","2026-12-27T13:00"]
            return {"hourly":{"time":ts,**{m:[1,None,2] for m in params["hourly"].split(",")}}}
        rows=model_rows("izmir",(38,27),"weather",NOW,fake)
        self.assertEqual(len(rows),6)
        self.assertTrue(all(r["hour_utc"]=="2026-12-27T11:00:00+00:00" for r in rows))
    def test_traffic_local_time(self):
        rows=traffic_rows(NOW,lambda url:[{"TrafficIndex":40,"TrafficIndexDate":"2026-12-27T14:00:00"},{"TrafficIndex":101,"TrafficIndexDate":"2026-12-27T14:00:00"}])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["hour_utc"],"2026-12-27T11:00:00+00:00")
        self.assertEqual(hour("2026-12-27T14:35:00",TR).hour,11)
        with TemporaryDirectory() as d:
            out=Path(d)
            write_outputs(rows,[],NOW,out)
            write_outputs(rows,[],NOW,out)
            with (out/"hourly.csv").open() as f:
                self.assertEqual(len(list(csv.DictReader(f))),1)
            daily=json.loads((out/"daily.json").read_text())
            self.assertEqual(daily[0]["value"],40)
            self.assertEqual(daily[0]["hour_count"],1)
if __name__=="__main__":unittest.main()
