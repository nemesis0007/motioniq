"""MotionIQ interactive review."""
from base64 import b64encode
from html import escape
from pathlib import Path
import json
import subprocess

import streamlit as st

from state import SAMPLE, evidence_record, new_clip, new_demo, save_motion
from timing import REQUIRED, RULES, assess, compare, cycle, overlaps
from visuals import bench, timeline
import video

st.set_page_config(page_title="MotionIQ | Connector assembly", layout="wide")
theme = Path(__file__).with_name("theme.css").read_text(encoding="utf-8")
st.html(f"<style>{theme}</style>")

WORKSTATION = "01 Workstation"
REVIEW = "02 Engineer review"
LAYOUT = "03 Layout comparison"
EXPORT = "04 Evidence export"
VIDEOS = "05 Videos"
WHEEL_STEPS = (
    (0, "Set down", "The operator positions the toy with two loose wheels already on the bench."),
    (7, "First wheel", "The right hand carries a detached wheel toward the loose parts."),
    (17, "Second wheel", "The right hand moves another wheel to the parts area while the left steadies the body."),
    (21, "Reposition", "The operator turns the toy upright and reaches for the tool."),
)
PAGES = {
    WORKSTATION: "Workstation",
    VIDEOS: "Videos",
    REVIEW: "Engineer review",
    LAYOUT: "Layout comparison",
    EXPORT: "Evidence",
}
SAMPLE_VIDEO = Path(__file__).parent / "data" / "connector-sample.webm"
CAMERA_DEMO = SAMPLE_VIDEO.with_name("assembly101-wheel-demo.mp4")
CAMERA_PREVIEW = CAMERA_DEMO.with_suffix(".webm")
TRACKED_PREVIEW = CAMERA_DEMO.with_name("assembly101-wheel-tracked.webm")
PLAY_BY_PLAY = CAMERA_DEMO.with_name("assembly101-wheel-play-by-play.webm")
OBSERVATIONS = json.loads(CAMERA_DEMO.with_name("wheel-observations.json").read_text(encoding="utf-8"))
WHEEL_ACTIVITY = [
    (f'{step["start"]}–{step["end"]} s', step["right"], step["left"], step["left_role"])
    for step in OBSERVATIONS["phases"]
]
TRACKING_REPORT = CAMERA_DEMO.with_name("assembly101-wheel-metrics.json")
DEMO_MODEL = SAMPLE_VIDEO.with_name("hand_landmarker.task")
CAMERA_CREDIT = "Assembly101, Sener et al. (CVPR 2022), CC BY-NC 4.0. Excerpt cropped to a single camera view."

first_visit = "case" not in st.session_state
if first_visit:
    st.session_state.update(case=new_demo(), selected="M02", upload_epoch=0, screen=WORKSTATION)


def reset(page=WORKSTATION):
    st.session_state.update(case=new_demo(), selected="M02", screen=page)
    st.session_state.upload_epoch += 1
    for key in ("motion_picker", "candidate", "vision_result", "clip_bytes", "clip_preview", "demo_landmarks"):
        st.session_state.pop(key, None)


def navigate(page, motion_id=None):
    st.session_state.screen = page
    if motion_id is not None:
        st.session_state.selected = motion_id
        st.session_state.pop("motion_picker", None)


def load_video(data, filename, *, preview=None, attribution=None):
    uploaded_case = new_clip(data, filename)
    if uploaded_case["id"] == st.session_state.case["id"]:
        return
    try:
        uploaded_case["duration_s"] = video.duration(data)
    except (ImportError, RuntimeError, ValueError, OSError):
        pass
    if attribution:
        uploaded_case["source_attribution"] = attribution
    if preview is None:
        try:
            preview = video.browser_preview(data)
        except (ImportError, OSError, ValueError, subprocess.SubprocessError):
            preview = None
    st.session_state.update(case=uploaded_case, clip_bytes=data, clip_preview=preview, selected=None)
    for key in ("motion_picker", "vision_result", "demo_landmarks", "candidate"):
        st.session_state.pop(key, None)


def load_camera_demo(page=VIDEOS):
    reset(page)
    st.session_state.wheel_start = 0
    load_video(CAMERA_DEMO.read_bytes(), "Wheel removal study",
               preview=CAMERA_PREVIEW.read_bytes(), attribution=CAMERA_CREDIT)


if first_visit and CAMERA_DEMO.is_file() and CAMERA_PREVIEW.is_file():
    load_camera_demo(WORKSTATION)


st.html("""
<div class="brandline"><span><i aria-hidden="true"></i> MOTIONIQ</span>
<span>TEAM NUMENORS / TE AI CUP 2027</span></div>
""")
screen = st.radio("Dashboard sections", PAGES, format_func=PAGES.get, horizontal=True,
                  key="screen", label_visibility="collapsed")

if screen == VIDEOS:
    st.subheader("Workstation videos")
    video_column, source_column = st.columns([1.7, 1], gap="medium")
    with source_column:
        upload = st.file_uploader("Upload workstation footage", type=["mp4"],
                                  key=f'upload_{st.session_state.upload_epoch}',
                                  help="Use a fixed overhead recording of one assembly cycle.")
    if upload is not None:
        load_video(upload.getvalue(), upload.name)

case = st.session_state.case
motions = case["motions"]
simulated = case["filename"] is None
clip = st.session_state.get("clip_bytes")
selected = next((m for m in motions if m["id"] == st.session_state.selected), None)
conflicts = overlaps(motions)
cycle_result = cycle(motions)

if screen == WORKSTATION and not case.get("source_attribution"):
    intro, summary = st.columns([1.55, 1], gap="small")
    with intro:
        st.html("""
        <section class="hero"><div class="kicker">Connector terminal assembly</div>
        <h1>MotionIQ</h1><p>Review assembly motions and see how a workstation change affects the estimated work time.</p>
        </section>""")
        a, b = st.columns(2, gap="small")
        a.button("Open videos", on_click=navigate, args=(VIDEOS,), type="primary", use_container_width=True)
        b.button("Compare bin layouts", on_click=navigate, args=(LAYOUT,), use_container_width=True)
    with summary:
        source = "Simulated sample" if simulated else case["filename"]
        st.html(f"""
        <aside class="run-summary"><div class="kicker">Active work study</div>
        <strong>{escape(source)}</strong>
        <dl><dt>Motion segments</dt><dd>{len(motions)}</dd>
        <dt>Basic cycle time</dt><dd>{cycle_result["status"]}</dd>
        <dt>Timing rules</dt><dd>Illustrative v{RULES["version"]}</dd></dl></aside>""")


def play_uploaded_clip():
    if case.get("source_attribution") and TRACKED_PREVIEW.is_file():
        overlay = st.toggle("Show hand and arm tracking", value=True, key=f"tracking_{screen}")
        annotated = PLAY_BY_PLAY if PLAY_BY_PLAY.is_file() else TRACKED_PREVIEW
        st.video(annotated if overlay else CAMERA_PREVIEW, format="video/webm",
                 start_time=st.session_state.get("wheel_start", 0))
        if overlay:
            st.caption("Play to see the loose-wheel count and each hand’s action change. Cyan is left and pink is right. Action labels come from manual review.")
            st.caption("Use full screen to enlarge the in-video labels.")
        return

    preview = st.session_state.get("clip_preview")
    st.video(preview or clip, format="video/webm" if preview else "video/mp4")
    if preview is None:
        st.caption("Playing the original MP4. Playback depends on your browser’s codec support.")


def seek_wheel_clip(seconds):
    st.session_state.wheel_start = seconds


def wheel_results():
    st.subheader("Study results")
    conclusion, activity, changes = st.tabs(["Conclusion", "Hand activity", "Setup changes"])

    with conclusion:
        a, b = st.columns(2)
        initial = OBSERVATIONS["counts"][0]["wheels"]
        final = OBSERVATIONS["counts"][-1]["wheels"]
        a.metric("Loose wheels", f"{initial} → {final}")
        b.metric("Wheels removed", final - initial)
        st.markdown("**Right hand handles the wheels. Left hand stabilizes the body.**")
        st.write("Both hands help position and turn the toy. During wheel work, the right hand usually handles or transfers the part while the left supports the body.")
        st.caption("The wheel count comes from manual review of this 25-second clip. Fastener count and PMTS basic time remain open.")

    with activity:
        right_count = len(WHEEL_ACTIVITY)
        left_handling = sum(role == "Handling" for _, _, _, role in WHEEL_ACTIVITY)
        left_support = sum(role == "Support" for _, _, _, role in WHEEL_ACTIVITY)
        a, b = st.columns(2)
        a.metric("Right-hand phases", right_count)
        b.metric("Left-hand phases", left_handling + left_support)
        st.caption(f"Left hand: {left_handling} handling, {left_support} support, 1 unclear. These are manually coded phases, with one action label per hand per phase.")
        for interval, right, left, _ in WHEEL_ACTIVITY:
            st.markdown(f"**{interval}**  ·  Right: {right}  ·  Left: {left}")
        if TRACKING_REPORT.is_file():
            with st.expander("Model tracking coverage"):
                report = json.loads(TRACKING_REPORT.read_text(encoding="utf-8"))
                frames = report["frames"]
                rows = [
                    {"Model output": label, "Left": value("Left"), "Right": value("Right")}
                    for label, value in (
                        ("Hand coverage", lambda side: f'{report["hand_frames"][side] / frames:.0%}'),
                        ("Forearm coverage", lambda side: f'{report["forearm_frames"][side] / frames:.0%}'),
                        ("Wrist path in image", lambda side: f'{report["wrist_travel_px"][side]:,} px'),
                    )
                ]
                st.dataframe(rows, hide_index=True, use_container_width=True)
                st.caption(f'Both hands detected in {report["both_hands_frames"] / frames:.0%} of {frames} analyzed frames. Wrist paths exclude large tracking jumps.')

    with changes:
        st.markdown("**Start and end of the observed setup**")
        st.markdown("- **Parts:** Two loose wheels at the start, four at the end.")
        st.markdown("- **Toy position:** The operator turns the body upright around 20–22 s.")
        st.markdown("- **Tool:** The right hand reaches for the tabletop tool near the end.")
        st.markdown("- **Camera:** One fixed camera view throughout.")
        st.caption("No controlled bin or fixture change is shown in the clip. Use the simulated layout comparison to test a bin distance change.")
        st.button("Open simulated layout comparison", on_click=reset, args=(LAYOUT,), use_container_width=True)


def wheel_chapters():
    st.markdown("**Observed steps**")
    for seconds, label, detail in WHEEL_STEPS:
        action, description = st.columns([1, 2], vertical_alignment="center")
        action.button(f"{seconds:02d}s · {label}", on_click=seek_wheel_clip, args=(seconds,),
                      key=f"chapter_{screen}_{seconds}", use_container_width=True)
        description.caption(detail)


def show_diagram(svg, description):
    encoded = b64encode(svg.encode()).decode()
    st.html(f'<img src="data:image/svg+xml;base64,{encoded}" alt="{escape(description)}" style="width:100%;display:block">')


def pick_motion():
    if motions:
        ids = [m["id"] for m in motions]
        choice = st.selectbox("Select motion", ids, index=ids.index(selected["id"]) if selected else 0,
                              format_func=lambda mid: next(f'{m["id"]} · {m["hand"]} · {m["action"]}' for m in motions if m["id"] == mid),
                              key="motion_picker")
        if choice != st.session_state.selected:
            st.session_state.selected = choice
            st.rerun()


def show_evidence(motion):
    if motion is None:
        return
    start, end = motion["start"], motion["end"]
    st.markdown(f'**{motion["id"]} · {motion["action"]}**   |   {start:.3f}–{end:.3f} s')
    st.text(motion["evidence"])
    if not simulated:
        try:
            st.image(video.frame_at(clip, (start + end) / 2), caption=f"Evidence frame at about {(start + end) / 2:.3f} s", width=320)
        except (ImportError, RuntimeError, ValueError, OSError):
            st.caption("Frame extraction unavailable. Use the playback controls and the time range above.")
    assessment = assess(motion)
    if assessment["unresolved"]:
        st.warning(" · ".join(assessment["unresolved"]))


def annotation_editor(motion=None):
    old = motion or {"hand": "Right", "action": "Reach", "start": 0., "end": .5,
                     "conditions": {}, "evidence": "", "status": "Pending"}
    condition = old["conditions"]
    with st.form(f'edit_{motion["id"] if motion else "new"}_{len(case["audit"])}'):
        a, b, c, d = st.columns(4)
        hand = a.selectbox("Hand", ["Left", "Right"], index=["Left", "Right"].index(old["hand"]))
        action = b.selectbox("Action", REQUIRED, index=REQUIRED.index(old["action"]))
        start = c.number_input("Start (s)", min_value=0., value=old["start"], step=.05, format="%.3f")
        end = d.number_input("End (s)", min_value=0., value=old["end"], step=.05, format="%.3f")
        a, b, c = st.columns(3)
        distance = a.text_input("Reach distance (cm)", value=str(condition.get("distance_cm", "")),
                                help="Enter a measured or calibrated distance. Leave blank if unknown.")
        bin_position = b.text_input("Bin position", value=condition.get("bin_position", ""))
        force = c.text_input("Insertion force condition", value=condition.get("force", ""),
                             help="Use a confirmed condition from a work instruction or other documented source.")
        reference = st.text_input("Motion evidence reference", value=old["evidence"],
                                  placeholder="Clip timestamp or schematic step")
        review_ref = st.text_input("Review evidence source", placeholder="e.g. WI-27 rev B, section 4")
        options = ["Pending", "Confirmed", "Needs input"]
        status = st.selectbox("Review status", options, index=options.index(old["status"]))
        submitted = st.form_submit_button("Save review" if motion else "Add motion", type="primary")
    if not submitted:
        return
    if end <= start or (case["duration_s"] is not None and end > case["duration_s"] + .000001):
        st.error("Enter a positive interval within the source duration.")
        return
    conditions = {}
    if action == "Reach":
        if distance.strip():
            try:
                value = float(distance)
                compare(value, value)
                conditions["distance_cm"] = value
            except ValueError:
                st.error("Enter a valid reach distance in centimeters.")
                return
        if bin_position.strip():
            conditions["bin_position"] = bin_position.strip()
    if action == "Insert" and force.strip():
        if not review_ref.strip() and force.strip() != condition.get("force"):
            st.error("Cite the evidence source for the insertion force condition.")
            return
        conditions["force"] = force.strip()
    if (action == "Insert" and "force" not in conditions) or (action == "Reach" and "distance_cm" not in conditions):
        status = "Needs input"
    mid = motion["id"] if motion else f"M{len(motions)+1:02d}"
    updated = {"id": mid, "hand": hand, "action": action, "start": start, "end": end,
               "conditions": conditions, "evidence": reference.strip() or f"{start:.3f}–{end:.3f} s",
               "source": "User annotation", "status": status}
    save_motion(case, updated, review_ref.strip() or updated["evidence"])
    st.session_state.update(selected=mid)
    st.session_state.pop("motion_picker", None)
    st.rerun()


def vision_panel():
    with st.expander("Optional vision assistance"):
        try:
            import cv2
            import mediapipe
            if not hasattr(mediapipe, "tasks"):
                raise ImportError("MediaPipe Tasks API unavailable.")
        except (ImportError, OSError) as exc:
            st.info(f"Vision unavailable ({exc}). Manual annotation is ready.")
            return
        st.caption("Use an unmirrored overhead clip. Enter the terminal-bin rectangle as fractions of the image. Review MediaPipe’s handedness and all proposed intervals.")
        model = st.file_uploader("Local MediaPipe Hand Landmarker model (.task)", type=["task"])
        coordinates = st.columns(4)
        region = tuple(col.number_input(label, 0., 1., value, step=.05) for col, label, value in zip(
            coordinates, ["Bin left", "Bin top", "Bin right", "Bin bottom"], [.65, .15, .95, .55]))
        a, b = st.columns(2)
        cm = a.number_input("Bench marker separation (cm)", min_value=0., value=0.)
        pixels = b.number_input("Same separation (pixels)", min_value=0., value=0.)
        if not cm or not pixels:
            st.caption("Work-plane scale missing. Suggestions will have no distance in centimeters.")
        if model is None:
            st.info("Supply a local Hand Landmarker model to enable landmark analysis.")
        if st.button("Analyze first 15 seconds", disabled=model is None):
            st.session_state.pop("vision_result", None)
            if region[0] >= region[2] or region[1] >= region[3]:
                st.error("Enter a bin rectangle with positive width and height.")
            else:
                try:
                    with st.spinner("Analyzing on this machine…"):
                        st.session_state.vision_result = video.suggest(clip, model.getvalue(), region, (cm, pixels))
                except (ImportError, RuntimeError, OSError, ValueError) as exc:
                    st.error(f"Vision unavailable. {exc}")
        if "vision_result" in st.session_state:
            frame, proposed = st.session_state.vision_result
            if frame is not None:
                st.image(frame, caption="Detected landmarks and reviewer-defined bin region", width=420)
            if not proposed:
                st.info("No continuous right-wrist track entering the bin was detected.")
            else:
                start, end, distance = proposed
                st.write(f"Right-hand reach suggestion · {start:.3f}–{end:.3f} s")
                if distance is not None:
                    st.write(f"Calibrated wrist displacement · {distance:g} cm")
                if st.button("Add suggestion for review"):
                    mid = f"M{len(motions)+1:02d}"
                    conditions = {"bin_position": "Reviewer-defined image region"}
                    if distance is not None:
                        conditions["distance_cm"] = distance
                    evidence = f"{start:.3f}–{end:.3f} s · MediaPipe right wrist enters terminal-bin region"
                    save_motion(case, {"id": mid, "hand": "Right", "action": "Reach", "start": start,
                                       "end": end, "conditions": conditions, "evidence": evidence,
                                       "source": "Vision-assisted suggestion", "status": "Pending"}, evidence)
                    st.session_state.update(selected=mid)
                    st.session_state.pop("motion_picker", None)
                    st.session_state.pop("vision_result", None)
                    st.rerun()


if screen == VIDEOS:
    with video_column:
        if simulated:
            st.markdown("**Connector terminal assembly · Simulated sample**")
            st.video(SAMPLE_VIDEO, format="video/webm")
            st.caption("Schematic replay of the bundled sample annotations.")
        else:
            st.markdown(f'**{escape(case["filename"])}**')
            play_uploaded_clip()
            if case.get("source_attribution"):
                st.caption("Real fixed-camera footage of toy-wheel removal. Use the chapter buttons to revisit the observed actions.")
                wheel_chapters()
                st.caption("[Assembly101](https://assembly-101.github.io/) · Sener et al., CVPR 2022 · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) · Cropped and trimmed.")
            else:
                st.caption("Uploaded footage is processed locally.")
    with source_column:
        st.markdown("**Next step**")
        st.write("Open the workstation to inspect the two-hand timeline and annotate the clip.")
        st.button("Open workstation", on_click=navigate, args=(WORKSTATION,),
                  type="primary", use_container_width=True)
        if CAMERA_DEMO.is_file() and CAMERA_PREVIEW.is_file() and not case.get("source_attribution"):
            st.button("Load real camera demo", on_click=load_camera_demo, use_container_width=True)
        if simulated:
            st.caption("A new clip starts with an empty timeline for annotation.")
        else:
            st.button("Use simulated sample", on_click=reset, args=(VIDEOS,), use_container_width=True)
    if case.get("source_attribution") and DEMO_MODEL.is_file():
        st.subheader("Check hand tracking")
        st.caption("Compare model landmarks with the original frame. This checks visible hand tracking on the selected frame.")
        at = st.slider("Camera frame time (s)", 0.0, 24.5, 1.0, step=0.5)
        if st.button("Detect hands in frame", type="primary"):
            try:
                st.session_state.demo_landmarks = (at, *video.check_landmarks(clip, DEMO_MODEL, at))
            except (ImportError, OSError, RuntimeError, ValueError) as exc:
                st.session_state.pop("demo_landmarks", None)
                st.info(f"Hand tracking unavailable: {exc}")
        result = st.session_state.get("demo_landmarks")
        if result and result[0] == at:
            _, original, annotated, count = result
            original_col, marked_col = st.columns(2)
            original_col.image(original, caption=f"Source frame at {at:.1f} s")
            marked_col.image(annotated, caption=f"Model overlay · {count} detected hand(s)")
            st.caption("Accuracy requires comparing model output with annotated ground truth. This preview does not assign PMTS codes.")
    if not simulated:
        vision_panel()

elif screen == WORKSTATION:
    if case.get("source_attribution"):
        st.title("Wheel removal study")
        st.caption("Real camera demo · 25 seconds · Assembly101")
    left, right = st.columns([1.45, 1], gap="medium") if case.get("source_attribution") else st.columns([1.18, 1], gap="medium")
    with left:
        if not case.get("source_attribution"):
            st.subheader("Simulated sample" if simulated else case["filename"])
        if simulated:
            show_diagram(bench(SAMPLE["baseline_cm"], selected["action"] if selected else "Reach"), "Simulated overhead workstation")
            st.caption("L · Left hand holds housing | R · Right hand handles terminal")
        else:
            play_uploaded_clip()
            if case.get("source_attribution"):
                st.caption("Real overhead camera footage · [Assembly101](https://assembly-101.github.io/) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) · Cropped and trimmed.")
                st.button("Use simulated sample", on_click=reset)
                wheel_chapters()
        duration = case["duration_s"]
        st.caption(f'{"Simulated clip" if simulated else "Observed clip"} duration · {duration:.3f} s'
                   if duration is not None else "Observed clip duration · metadata unavailable")
        show_evidence(selected)
    with right:
        if case.get("source_attribution"):
            wheel_results()
        else:
            st.subheader("Two-hand timeline")
            if motions:
                show_diagram(timeline(motions, case["duration_s"], st.session_state.selected, conflicts), "Two-hand timeline")
                if conflicts:
                    st.caption("Orange dashes mark overlapping hand motions. Axis in seconds.")
                pick_motion()
            else:
                st.info("Timeline is empty. Add a manual annotation to begin.")
            st.html(f'<div class="card flag"><strong>Estimated basic cycle time · {cycle_result["status"]}</strong>'
                    '<div class="small">See Engineer review for open dependencies.</div></div>')
    if case.get("source_attribution") and motions:
        st.subheader("Two-hand annotation timeline")
        show_diagram(timeline(motions, case["duration_s"], st.session_state.selected, conflicts), "Two-hand timeline")
        pick_motion()
    if any(m["status"] == "Needs input" for m in motions):
        flagged = next(m for m in motions if m["status"] == "Needs input")
        st.button("Review flagged motion", on_click=navigate, args=(REVIEW, flagged["id"]))
    if motions:
        rows = []
        for m in sorted(motions, key=lambda row: (row["start"], row["hand"])):
            timing = assess(m)
            result = timing["result"]
            rows.append({"ID": m["id"], "Hand": m["hand"], "Action": m["action"],
                         "Start (s)": m["start"], "End (s)": m["end"],
                         "Conditions": ", ".join(f"{k} = {v}" for k, v in m["conditions"].items()) or "—",
                         "Evidence": m["evidence"], "Source": m["source"], "Review": m["status"],
                         "Timing": timing["status"],
                         "Rule": f'{result["rule_id"]} · {result["rule_version"]}' if result else "—",
                         "TMU": result["tmu"] if result else None, "Seconds": result["seconds"] if result else None})
        st.dataframe(rows, hide_index=True, use_container_width=True)
    if selected:
        with st.expander("Edit selected motion"):
            annotation_editor(selected)
    if not simulated:
        with st.expander("Add manual annotation", expanded=not motions):
            annotation_editor()

elif screen == REVIEW:
    left, right = st.columns([1, 1])
    with left:
        st.subheader("Motion review")
        pick_motion()
        show_evidence(selected)
        if selected:
            annotation_editor(selected)
        elif not simulated:
            annotation_editor()
    with right:
        st.subheader(f'Full-cycle estimate · {cycle_result["status"]}')
        for flag in cycle_result["unresolved"]:
            st.markdown(f"- {flag}")
        st.caption("Observed timestamps are evidence. Estimated basic time comes from timing rules.")
        if case["audit"]:
            with st.expander("Review history"):
                st.json(case["audit"])

elif screen == LAYOUT:
    st.subheader("Move the terminal bin")
    st.caption("Illustrative rules — reach element only")
    if not simulated:
        st.info("Layout comparison uses the bundled workstation geometry.")
        st.button("Use sample for layout comparison", on_click=reset, args=(LAYOUT,))
    else:
        controls, results = st.columns([1, 2])
        with controls:
            def set_candidate(value):
                case["candidate_cm"] = value
                st.session_state.candidate = value

            for col, value in zip(st.columns(3), (40, 35, 25)):
                col.button(f"{value} cm", on_click=set_candidate, args=(value,), use_container_width=True)
            candidate = st.slider("Candidate distance (cm)", 15, 75, value=case["candidate_cm"], key="candidate")
            case["candidate_cm"] = candidate
            st.caption("The housing fixture, reach origin, and task sequence stay fixed.")
        result = compare(SAMPLE["baseline_cm"], candidate)
        with results:
            b, c, d = st.columns(3)
            b.metric("Baseline", f'{result["baseline"]["seconds"]:.3f} s')
            c.metric("Candidate", f'{result["candidate"]["seconds"]:.3f} s')
            d.metric("Candidate − baseline", f'{result["delta_seconds"]:+.3f} s' if result["delta_tmu"] else "0.000 s")
            if result["delta_tmu"]:
                st.success("The candidate crosses the 30 cm threshold into a lower timing band. The reach element is 6 TMU (0.216 s) lower.")
            elif candidate < 40:
                st.info("The reach is shorter, but it stays in the same timing band.")
            else:
                st.info("Both distances use the same timing band.")
        for col, label, row in zip(st.columns(2), ["Baseline", "Candidate"], [result["baseline"], result["candidate"]]):
            with col:
                st.markdown(f'**{label} · {row["distance_cm"]} cm**')
                show_diagram(bench(row["distance_cm"], caption=f"{label} bin position"), f"{label} bin position")
                st.markdown(f'**{row["band"]}** · {row["rule_id"]} v{row["rule_version"]}')
                st.write(f'{row["tmu"]} TMU × {RULES["seconds_per_tmu"]} s/TMU = {row["seconds"]:.3f} s')
        st.caption("Full-cycle estimate pending. This comparison applies to the reach element only.")

else:
    st.subheader("Evidence export")
    st.write("Download the motion annotations, review history, open dependencies, and layout comparison.")
    record = evidence_record(case)
    st.download_button("Download evidence JSON", data=json.dumps(record, indent=2, ensure_ascii=False),
                       file_name=f'MotionIQ-{case["id"]}.json', mime="application/json", type="primary")
    if simulated:
        st.button("Reset demo", on_click=reset)
    with st.expander("Inspect evidence record", expanded=True):
        st.json(record, expanded=2)
