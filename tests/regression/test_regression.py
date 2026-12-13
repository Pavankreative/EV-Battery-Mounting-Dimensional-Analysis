"""Regression including adverse cases. Internal tolerances are software checks in mm."""
from pathlib import Path
import math
import sys
import unittest
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from WS13_Model import (ROOT, SOURCES, designs, geom, lower, slot_debit, rows,
                         TRANSFER, validate)
from WS13_Statistical_Comparison import fixed_pose_interval,project

class Regression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.budget,cls.defs=designs()

    def test_01_sources_and_scope(self):
        self.assertEqual(validate(),37)
        tr=rows(SOURCES/"12/control/Master_Project_Tracker.csv")
        self.assertEqual(tr[11]["delivery"],"CLOSED WITH LIMITATIONS")
        self.assertEqual(geom.NOM["bolt_min"],.2)

    def test_02_zero_run_recovers_circle(self):
        p=geom.Parts({})
        q=geom.anchored(p)
        for h in (0.,.27):
            lo,hi=fixed_pose_interval({},q,h)
            self.assertLessEqual(lo,.5)
            self.assertGreaterEqual(hi,.5)

    def test_03_reachable_original_failure(self):
        v={"C-B3-X":-.135,"T-B3-X":.135}
        p=geom.Parts(v)
        q=geom.anchored(p,.09)
        self.assertTrue(all(geom.passage(p,q,k)["lo"]>0 for k in geom.GUIDES))
        for half,target in ((0.,.14),(.27,.41)):
            lo,hi=fixed_pose_interval(v,q,half)
            self.assertLessEqual(lo,target)
            self.assertGreaterEqual(hi,target)

    def test_04_slot_keeps_transverse_limit(self):
        p=geom.Parts({})
        q=geom.anchored(p,0.,.09)
        self.assertAlmostEqual(fixed_pose_interval({},q,.27)[0],.41,places=9)

    def test_05_insufficient_or_invalid_relief(self):
        self.assertLess(lower(self.budget,slot_debit(.2),TRANSFER),.2)
        for h in (-.01,.30,float("nan")):
            with self.assertRaises(ValueError):
                slot_debit(h)

    def test_06_synthetic_control_mapping(self):
        full={k:0. for k in geom.SCHEDULE}
        full.update({"C-B3-X":.135,"T-B3-X":-.135,"C-B3-Y":.006,"T-B3-Y":-.006})
        for code,definition in self.defs.items():
            v=project(full,code,definition)
            distance=math.hypot(v["C-B3-X"]-v["T-B3-X"],v["C-B3-Y"]-v["T-B3-Y"])
            if code=="E":
                self.assertEqual(v,full)
            else:
                self.assertAlmostEqual(distance,.062 if code=="A" else .063,places=12)

    def test_07_transfer_sensitivity(self):
        self.assertEqual([k for k,v in self.defs.items() if lower(self.budget,v["debit"],.012)>=.20],["E"])
        with self.assertRaises(ValueError):
            lower(self.budget,.05,-.001)

    def test_08_side_sign(self):
        p=geom.Parts({})
        q=geom.anchored(p,0.,.05)
        gap,flush=geom.readings(p,q)
        for k in geom.STATIONS:
            self.assertAlmostEqual(gap[k],1.95 if k.endswith("L") else 2.05)
            self.assertAlmostEqual(flush[k],0.)

    def test_09_inadmissible_part(self):
        for t in ({"T-B3-D":.018},{"not_a_feature":0}):
            with self.assertRaises(ValueError):
                geom.Parts(t)

    def test_10_legacy_evidence(self):
        p=rows(ROOT/"simulations/prior_unresolved.csv")
        self.assertEqual(len({r["trial"] for r in p}),110)
        self.assertTrue(all(r["state"]=="UNRESOLVED" for r in p))

if __name__=="__main__":
    unittest.main(verbosity=2)

