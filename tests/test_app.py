"""Exercise actual Streamlit interactions with no optional vision dependencies."""
import builtins
import json
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def button(app, label):
    return next(b for b in app.button if b.label == label)


def text_input(app, label):
    return next(t for t in app.text_input if t.label == label)


class AppTests(unittest.TestCase):
    def test_sample_workflow(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        self.assertFalse(app.exception)
        if (ROOT / "data" / "assembly101-wheel-demo.mp4").is_file():
            self.assertEqual(app.title[0].value, "Wheel removal study")
            self.assertTrue(app.get("video"))
            button(app, "Use simulated sample").click().run()
        self.assertEqual(app.subheader[0].value, "Simulated sample")
        app.radio[0].set_value("02 Engineer review").run()
        app.selectbox(key="motion_picker").set_value("M05").run()
        self.assertIn("Insertion force condition missing", app.warning[0].value)
        self.assertTrue(any("Right hand seats" in m.value for m in app.text))
        text_input(app, "Insertion force condition").set_value("Condition A")
        text_input(app, "Review evidence source").set_value("WI-27 section 4")
        app.selectbox[-1].set_value("Confirmed")
        button(app, "Save review").click().run()
        self.assertIn("Timing rule missing for Insert", app.warning[0].value)
        self.assertTrue(any("Simultaneous-motion rule missing" in m.value for m in app.markdown))
        app.radio[0].set_value("03 Layout comparison").run()
        for distance, value in [(40, "0.000 s"), (35, "0.000 s"), (25, "-0.216 s")]:
            button(app, f"{distance} cm").click().run()
            self.assertEqual(app.metric[2].value, value)
        app.slider[0].set_value(30).run()
        self.assertEqual(app.metric[1].value, "0.432 s")
        button(app, "25 cm").click().run()
        app.radio[0].set_value("04 Evidence export").run()
        self.assertTrue(app.get("download_button"))
        record = json.loads(app.json[0].value)
        self.assertEqual(record["motions"][1]["timing"]["result"]["rule_version"], "1.0.0")
        self.assertEqual(record["full_cycle"]["status"], "Pending")
        self.assertEqual(record["review_history"][0]["evidence_source"], "WI-27 section 4")
        self.assertEqual(record["layout_comparison"]["delta_seconds"], -.216)
        button(app, "Reset demo").click().run()
        self.assertEqual(app.session_state["case"]["candidate_cm"], 40)
        self.assertEqual(app.session_state["case"]["motions"][-1]["status"], "Needs input")
        self.assertFalse(app.session_state["case"]["audit"])
        self.assertFalse(app.exception)

    def test_mp4_upload_and_manual_annotation_without_vision(self):
        original_import = builtins.__import__

        def import_without_vision(name, *args, **kwargs):
            if name in ("cv2", "mediapipe"):
                raise ImportError(f"{name} disabled for test")
            return original_import(name, *args, **kwargs)

        with patch("builtins.__import__", import_without_vision):
            app = AppTest.from_file(str(ROOT / "app.py")).run()
            app.radio[0].set_value("05 Videos").run()
            self.assertTrue(app.get("video"))
            data = (ROOT / "tests" / "fixture.mp4").read_bytes()
            upload = SimpleNamespace(name="fixture.mp4", getvalue=lambda: data)
            with patch("streamlit.file_uploader", return_value=upload):
                app.run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["case"]["motions"], [])
            self.assertAlmostEqual(app.session_state["case"]["duration_s"], 2.0)
            self.assertTrue(any("Vision unavailable" in i.value for i in app.info))
            button(app, "Open workstation").click().run()
            app.radio[0].set_value("05 Videos").run()
            self.assertEqual(app.session_state["case"]["filename"], "fixture.mp4")
            self.assertTrue(app.get("video"))
            button(app, "Open workstation").click().run()
            text_input(app, "Reach distance (cm)").set_value("25")
            button(app, "Add motion").click().run()
            self.assertFalse(app.exception)
            app.radio[0].set_value("04 Evidence export").run()
            record = json.loads(app.json[0].value)
            self.assertEqual(len(record["motions"]), 1)
            self.assertEqual(record["motions"][0]["source"], "User annotation")
            self.assertEqual(record["motions"][0]["status"], "Pending")
            self.assertIsNone(record["layout_comparison"])


if __name__ == "__main__":
    unittest.main()
