"""WS12 revision 0.2. Regression checks on reference evidence and algebra only."""
import csv
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import WS12_Complete_Analysis as main
import verify_ws12_complete as v

ROOT=Path(__file__).resolve().parent
ISSUE=ROOT/"inputs"/"issued"/main.FILE
STUDY=ROOT/"results"/"issued"


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=json.loads((STUDY/"run.json").read_text(encoding="utf-8"))
        cls.parts,cls.tree=v.read_tree(ISSUE,False)

    def test_issue_refused_as_local_by_both_programs(self):
        with self.assertRaises(ValueError):
            main.check_source(ISSUE,True)
        with self.assertRaises(ValueError):
            v.read_tree(ISSUE,True)

    def test_missing_and_changed_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/main.FILE
            with self.assertRaises(FileNotFoundError):
                main.check_source(p,True)
            data=bytearray(ISSUE.read_bytes())
            data[-1]^=1
            p.write_bytes(data)
            for mode in (False,True):
                with self.assertRaises(ValueError):
                    main.check_source(p,mode)

    def test_inventory_and_origin(self):
        self.assertEqual(len(self.parts),10)
        self.assertEqual(self.tree["nodes"],13)
        a,b=(self.tree["world_origins_mm"][k] for k in ("C-P1","C-P2"))
        self.assertEqual(a,[-150,-55,0])
        self.assertEqual([y-x for x,y in zip(a,b)],[300,0,0])
        self.assertEqual(self.tree["world_origins_mm"]["C-RL"],[0,138,0])

    def test_reject_bad_or_ambiguous_selection(self):
        for method in "ABC":
            with self.assertRaises(ValueError):
                main.intersect(self.parts["T-TR"],(500,115,4),(0,1,0),30,(0,1,0),method)
            with self.assertRaises(ValueError):
                main.intersect(self.parts["T-TR"],(-180,115,4),(0,1,0),30,(0,0,1),method)

    def test_independent_signs(self):
        self.assertEqual(v.signed("GAP-RL",(0,2,0),(0,1,0)),-1)
        self.assertEqual(v.signed("GAP-RR",(0,-2,0),(0,-1,0)),-1)
        self.assertEqual(v.signed("FLUSH-FR",(0,-126,5),(0,-136,3)),2)
        self.assertEqual(v.signed("FLUSH-RL",(0,126,3),(0,136,5)),-2)

    def test_independent_statistics_with_nonzero_spread(self):
        values=[4.,2.,3.]
        rows=[{"id":k,"run":r,"value_mm":x} for r,x in zip("ABC",values) for k in main.IDS]
        stats=main.summarize(rows)
        for k in v.CODES:
            self.assertEqual(stats[k],v.independent_stats(values,k))
            self.assertEqual(stats[k]["sample_sd"],1)
            self.assertEqual(stats[k]["range"],2)
            self.assertEqual(stats[k]["B_minus_A"],-2)
        with self.assertRaises(ValueError):
            main.summarize(rows[:-1])

    def test_association_and_sign_tamper(self):
        for key,value in (("body","C-RR"),("trim","ON"),("feature","TR-LAND-R"),
                          ("xyz_mm",[-180.,129.,4.]),("normal",[0,-1,0])):
            row=json.loads(json.dumps(self.source["rows"][0]))
            row["tray"][key]=value
            with self.assertRaises(ValueError):
                v.check_points(row,self.parts)
        row=json.loads(json.dumps(self.source["rows"][1]))
        row["value_mm"]*=-1
        with self.assertRaises(ValueError):
            v.check_points(row,self.parts)

    def test_no_cross_configuration_binding(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"out.xlsx"
            with self.assertRaises(ValueError):
                v.bind_observations(ROOT/v.BOOK,target,self.source)
            self.assertFalse(target.exists())

    def test_unpopulated_template(self):
        v.check_workbook(ROOT/v.BOOK)

    def test_data_transfer_in_memory(self):
        # Exercise XML fragments with reference evidence. No workbook is assembled.
        fields=v.observation_fields(self.source)
        with ZipFile(ROOT/v.BOOK) as z:
            for sheet,mapped in fields.items():
                s=z.read(f"xl/worksheets/sheet{sheet}.xml")
                updated=ET.fromstring(v.transfer_fields(s,mapped))
                self.assertEqual([i.text for i in ET.fromstring(s).findall(".//{*}f")],
                                 [i.text for i in updated.findall(".//{*}f")])
                cells={c.attrib["r"]:c for c in updated.findall(".//{*}c")}
                for key,value in mapped.items():
                    self.assertEqual(cells[key].find("{*}v").text,str(value))

    def test_archive_evidence(self):
        outcome=v.verify_run(ISSUE,STUDY,False)
        self.assertEqual(outcome["rechecked_rows"],24)
        self.assertLessEqual(outcome["max_point_difference_mm"],1e-6)
        self.assertEqual(outcome["outside_numerical_comparison"],[])
        self.assertEqual(v.numeric_subset(self.source),json.loads((STUDY/"numerical.json").read_text()))

    def test_predecessor_replay(self):
        d=json.loads((ROOT/"results/stage1_replay.json").read_text())
        self.assertEqual(d["WS11_payloads"]+sum(d["upstream"]["payloads"].values()),296)
        self.assertEqual(d["upstream"]["selected_members"],76)
        self.assertEqual(d["upstream"]["WS09_DA01"],"OPEN")
        self.assertEqual(d["upstream"]["WS10_production_limits"],"OPEN")
        audit={r["id"]:r for r in d["records"]}
        for r in self.source["rows"]:
            q=audit[r["id"]]
            self.assertEqual(r["value_mm"],q["value_mm"])
            for body in ("tray","rail"):
                self.assertEqual(r[body]["xyz_mm"],q[body+"_xyz_mm"])


if __name__=="__main__":
    unittest.main(verbosity=2)
