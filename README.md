# MotionIQ

**Team Numenors · TE Connectivity AI Cup 2027**  
AI-Driven Work Measurements with PMTS

MotionIQ demonstrates one manual assembly task. The left hand holds a connector housing while the right hand reaches for a terminal, grasps it, aligns it, and inserts it.

Moving the bin from 40 cm to 35 cm keeps the reach in the same timing band. Moving it to 25 cm lowers the illustrative reach estimate by 6 TMU, or 0.216 s. The comparison shows the threshold, rule ID, version, and calculation on screen.

## Run on Windows

Extract the ZIP, open PowerShell in the MotionIQ folder, and use Python 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open [MotionIQ on localhost](http://localhost:8501) if the browser does not open automatically. Setup downloads Streamlit. The default demo runs locally without sign-in, API keys, external services, or model training.

## Review and compare

1. **Workstation** opens the simulated sample. Select a motion to inspect its schematic step and time range. The orange dashes mark simultaneous activity on the two hand tracks.
2. **Engineer review** lets you edit the label, timestamps, conditions, evidence reference, and review status. Select M05 to see the missing insertion force. Cite a work instruction when entering the force condition. After confirmation, the missing insertion timing rule and simultaneous-motion rule still appear under full-cycle dependencies.
3. **Layout comparison** keeps the housing fixture and task sequence fixed. Use the presets or slider to change the candidate position. The baseline stays at 40 cm.
4. **Evidence export** downloads a JSON snapshot of the source, motions, per-element results, evidence, unresolved dependencies, review history, and baseline-versus-candidate comparison. Review edits are held in the active session. Download the snapshot before closing or resetting the app.

| Distance | Rule · v1.0.0 | TMU | Seconds | Difference from baseline |
|---|---|---:|---:|---:|
| 40 cm | REACH-GT30 | 18 | 0.648 | 0.000 s |
| 35 cm | REACH-GT30 | 18 | 0.648 | 0.000 s |
| 25 cm | REACH-LE30 | 12 | 0.432 | −0.216 s |
| 30 cm | REACH-LE30 | 12 | 0.432 | −0.216 s |

**Illustrative rules — reach element only.** These synthetic rules are demonstration data. Official PMTS tables, validated work standards, and measured cycle-time savings are outside the scope of the prototype. The 2.400 s simulated timeline is displayed separately. The ruleset contains only reach bands. A full-cycle estimate remains pending while required motion timing or overlap rules are missing.

## Local MP4 and vision

Open **Videos** to play the bundled schematic or use **Upload workstation footage** for a short MP4 up to 30 MB. Select **Open workstation** to inspect the timeline and annotate the source. H.264 MP4 works in most browsers. A new source opens with an empty timeline. Use **Add manual annotation** to enter start and end times, select a hand and action, and record evidence. Duration comes from MP4 movie metadata when available. **Use simulated sample** returns to the bundled source and clears session edits.

Frame extraction is optional. Choose frame extraction only or full vision. Keep one OpenCV distribution in the environment.

```powershell
# Frame extraction only
.\.venv\Scripts\python.exe -m pip install opencv-python-headless
# Or, for full vision in a clean MotionIQ environment
.\.venv\Scripts\python.exe -m pip install mediapipe
```

For full vision, add OpenCV only if MediaPipe does not provide it. Supply a compatible local MediaPipe Hand Landmarker `.task` model in the app. The prototype includes no model weights.

For the controlled overhead clip, define the bin as a rectangle in normalized image coordinates. Enter a known separation in centimeters and corresponding pixel separation measured on the bench plane to enable a distance estimate. The suggestion uses the first continuous right-wrist trace from outside the bin to inside it during the first 15 seconds. The engineer should verify the segment, wrist displacement, handedness, and bench scale before confirming. The app leaves distance blank without calibration. Insertion force requires reviewer evidence.

## Verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Verified on Linux with Python 3.12 and Streamlit 1.68.0. The running Streamlit server returned a healthy response. Seven automated tests passed, including Streamlit widget interaction tests covering sample launch, M05 evidence, force correction, the remaining timing and overlap dependencies, layout presets and boundary, JSON export content, reset, and real MP4 upload with optional vision imports disabled. The tiny MP4 in the tests is a synthetic blank test fixture.

A Chromium smoke test also verified diagram rendering, insertion selection, layout presets, reset, JSON download, and MP4 upload with manual annotation and an OpenCV evidence frame. Full clip playback was outside the verified coverage. The optional landmark path requires suitable hand footage and a local model, so detection and calibration were outside the verified coverage. Windows setup is documented for use on the presentation machine.

## 60-second demo script

- **0–15 s:** Open the connector assembly sample and show the two-hand timeline.
- **15–30 s:** Select the flagged insertion and show the missing condition.
- **30–45 s:** Compare 40 cm with 35 cm. Both use the same timing band.
- **45–60 s:** Select 25 cm. Show the new rule, the 0.216 s reach-element difference, and the evidence record behind it.

### Real camera demo and object tracking

Workstation opens a 25-second fixed camera excerpt showing toy-wheel removal.
The **Show hand and arm tracking** toggle switches between the replay with
MediaPipe hand and pose overlays and the original footage. The slide-side
results report detection coverage and wrist movement in image pixels.
The wheel counts and chapter labels come from manual review.

Regenerate the overlay and coverage report with `python track_wheel_demo.py`
using the local MediaPipe Hand Landmarker and Pose Landmarker Lite models.
The tracked wheel study supports playback and review of visible motions.
Use the simulated sample for the separate illustrative PMTS timing example.

Footage: [Assembly101](https://assembly-101.github.io/), Sener et al., CVPR 2022,
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
Cropped from the public multi-camera preview to a single fixed camera.

## Browser deployment

Vercel serves the dependency-free application in `web/`. It includes the
precomputed tracked replay, synchronized wheel and hand readouts, the study
results, browser-local clip playback and manual annotations, the illustrative
layout calculator, and JSON export. Launch the Python app locally for
MediaPipe inference on new clips.

To preview the Vercel build locally, run `python -m http.server 8515 --bind 127.0.0.1 --directory web`.
