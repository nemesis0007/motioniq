import unittest

from state import evidence_record, new_clip, new_demo, save_motion
from timing import assess, compare, cycle, overlaps, reach


class TimingTests(unittest.TestCase):
    def test_bands_and_boundary(self):
        for cm, rule, tmu, sec in [(40,"REACH-GT30",18,.648), (35,"REACH-GT30",18,.648),
                                   (25,"REACH-LE30",12,.432), (30,"REACH-LE30",12,.432)]:
            with self.subTest(cm=cm):
                value = reach(cm)
                self.assertEqual((value["rule_id"], value["tmu"], value["seconds"]), (rule,tmu,sec))
        self.assertEqual(reach(30.00001)["tmu"], 18)

    def test_layout_change(self):
        self.assertEqual(compare(40, 35)["delta_seconds"], 0)
        change = compare(40, 25)
        self.assertEqual((change["delta_tmu"], change["delta_seconds"]), (-6, -.216))

    def test_insert_confirmation_does_not_supply_rule(self):
        motions = new_demo()["motions"]
        insert = motions[-1]
        self.assertIn("Insertion force condition missing", assess(insert)["unresolved"])
        insert.update(status="Confirmed", conditions={"force": "WI condition A"})
        self.assertEqual(assess(insert)["unresolved"], ["Timing rule missing for Insert"])
        self.assertEqual(cycle(motions)["status"], "Pending")
        self.assertEqual(len(overlaps(motions)), 4)
        self.assertIn("Simultaneous-motion rule missing", " ".join(cycle(motions)["unresolved"]))
        self.assertIsNone(cycle(motions)["result"])
        self.assertEqual(compare(40, 25)["scope"], "Reach element only")

    def test_pending_reach(self):
        motion = new_demo()["motions"][1]
        motion["conditions"] = {}
        self.assertIsNone(assess(motion)["result"])
        self.assertIn("Reach distance missing", assess(motion)["unresolved"])
        motion["conditions"]["distance_cm"] = 25
        motion["status"] = "Pending"
        self.assertIsNone(assess(motion)["result"])

    def test_reset_upload_export_and_audit(self):
        case = new_demo()
        case["candidate_cm"] = 25
        previous = case["motions"][-1]
        save_motion(case, {**previous, "status": "Confirmed", "conditions": {"force": "Condition A"}}, "WI-27 §4")
        record = evidence_record(case)
        self.assertFalse(record["ruleset"]["approved"])
        self.assertEqual(record["motions"][1]["timing"]["result"]["rule_version"], "1.0.0")
        self.assertEqual(record["review_history"][0]["previous"]["status"], "Needs input")
        self.assertEqual(record["review_history"][0]["new"]["conditions"]["force"], "Condition A")
        self.assertTrue(record["full_cycle"]["unresolved"])
        self.assertEqual(record["layout_comparison"]["delta_tmu"], -6)
        self.assertEqual(new_demo()["candidate_cm"], 40)
        self.assertEqual(new_demo()["motions"][-1]["status"], "Needs input")
        self.assertEqual(new_clip(b"clip", "test.mp4")["motions"], [])


if __name__ == "__main__":
    unittest.main()
