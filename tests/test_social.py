import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from scripts import social

class SocialTest(unittest.TestCase):
    def test_snapshot_coverage(self):
        data=json.loads((social.OUT/'social.json').read_text())
        ids={p['id'] for p in json.loads((social.OUT/'provinces.json').read_text())}|{'tr'}
        for key in ('labor','health','schools','rent_regions'):
            self.assertEqual(set(data[key]['rows']),ids,key)
        self.assertEqual(set(data['rent_levels']['rows']),{'tr','istanbul','ankara','izmir'})
        for key in ('hospitals','hospital_beds'):
            rows=data['health']['rows']
            self.assertEqual(rows['tr'][key],sum(v[key] for i,v in rows.items() if i!='tr'))
        rows=data['schools']['rows']
        for key in ('primary_schools','middle_schools','basic_schools'):
            self.assertEqual(rows['tr'][key],sum(v[key] for i,v in rows.items() if i!='tr'))
        self.assertEqual(len({v['rent_region'] for v in data['rent_regions']['rows'].values()}),20)

    def test_skip_and_failure_retains(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            (out/'provinces.json').write_text('[{"id":"izmir"}]')
            old={'demo':{'checked_at':datetime.now(timezone.utc).isoformat(),'period':'2025','ok':True,'rows':{'tr':{'x':1}}}}
            (out/'social.json').write_text(json.dumps(old))
            def boom(ids): raise RuntimeError('source offline')
            with patch.object(social,'OUT',out),patch.object(social,'SOURCES',{'demo':(boom,7,'demo','annual')}):
                self.assertEqual(social.collect(),old)
                result=social.collect(force=True)['demo']
                self.assertFalse(result['ok'])
                self.assertEqual(result['rows'],old['demo']['rows'])
                self.assertEqual(result['period'],'2025')

if __name__=='__main__': unittest.main()
