# Camera tracking setup

Print `output/pdf/gimbal-tracking-targets.pdf` at Actual size / 100%, without fit.
Page 1: ID 0 from DICT_4X4_50, black outer edge 50 mm, on a 70 x 140 mm outline.
Page 2: 10 x 7 checkerboard squares, each 20 mm, yielding 9 x 6 inner corners.
Measure the print with a ruler. Mount both flat. Keep the marker's white margin.
Use a balanced rigid dummy that securely fits the gimbal clamp, not a heavy block.

1. Open http://127.0.0.1:8765 and enable the camera. If the in-app browser's camera
   permission stays pending, use Chrome or Safari. Camera access requires consent.
2. With the gimbal stationary, hold the calibration board in at least 15 different
   poses. Cover image edges and center, vary distance and tilt, keep all corners
   visible and sharp. Click Capture board view for each. Similar views are rejected.
3. Click Solve calibration. RMS must be <= 1 pixel, each view <= 2 pixels, with
   plausible intrinsics. These checks do not guarantee physical accuracy. Bad
   results preserve the last good calibration; reset samples and collect better
   views. Camera ID and exact resolution must match during tracking. Recalibrate
   after lens/zoom/resolution changes; device ID alone cannot detect all changes.
4. Mount the marker, leave the camera fixed, and start tracking. A modest oblique
   view helps avoid planar pose ambiguity. Set reference while stationary.
5. Hold one axis for 4-5 seconds and release. Enable Save tracking images locally
   beforehand if you want visual evidence. Mark observed reversal after seeing it.
   The mark is your observation time, not automatically the reversal instant.

The graph shows a rotation-vector change about camera X/Y/Z, relative to the
reference, in degrees. These are NOT encoder angles, gimbal-axis pan/tilt angles,
or absolute world coordinates. Large combined rotations are not additive Euler
angles. Translation assumes the black marker edge is 50 mm. No smoothing or
continuity choice is used to disguise jumps. IPPE returns planar alternatives;
frames with alternatives separated by <0.15px reprojection error are marked
ambiguous. High-error, tiny/edge-on, missing, and ambiguous observations leave gaps.
Quality thresholds are initial heuristics, not a confidence guarantee.

Capture epoch milliseconds are browser frame-sampling time, not sensor exposure
metadata. Server receipt and processing timestamps, raw corners, rotation matrix,
translation, reprojection error and command state are saved in the same session
JSONL as actual BLE writes. Compare these timestamps with actual write events;
processing-end control state alone is not a synchronized camera/command sample.
Inference is intentionally observational: vision never sends motor commands.

Frames travel only to the loopback Python backend. Images are not saved unless
Save tracking images locally is checked; then both valid and rejected tracking
frames are saved under runs/vision. Measurement logs always persist locally.
Calibration is stored in runs/vision/calibration.json, sample corners in
calibration-samples.json. Export measurements downloads this page's latest 10000
tracking results; the complete session JSONL remains on disk. No videos uploaded
or sent to an external service. Camera processing uses a separate worker thread
and single-threaded OpenCV; the motion timeout stays on the main asyncio loop.

Validation: 22 tests pass including synthetic intrinsic recovery, known relative
rotation and translation, camera mismatch, lost marker, insufficient calibration,
rendered PDF detection and motor-stop tests. Real camera calibration and the
reported physical reversal await the printed targets and a captured run.

References:
https://docs.opencv.org/4.12.0/d9/d0c/group__calib3d.html
https://github.com/opencv/opencv/blob/5.x/doc/tutorials/objdetect/aruco_detection/aruco_detection.markdown

## Calibration capture fix and guided workflow

OpenCV 5 returns checkerboard corners as N x 2 on the live detector path.
The initial duplicate check assumed N x 1 x 2 and raised AxisError after the
first view. Detection, duplicate comparison and reprojection comparison now
normalize to N x 2. A regression test using the actual printed board render
reproduced the exact error before the fix and passes afterward. Saved sample
corners reload across restarts; existing user capture was preserved. Live Chrome
capture advanced from 1 to 2 accepted samples after the fix.

The UI shows 15 progress circles, per-view positioning suggestions, Undo last
view, and prerequisites for Capture, Solve, Start tracking, Set reference and
Export. Solve stays disabled below 15 views; tracking requires a matching
calibration and live video. The manual reversal marker was removed at the user's
request. The user is collecting remaining calibration views. Subsequent motion
experiments are authorized once calibration succeeds and the mounted target is
visible; automated tests must stop on loss of tracking and log all commands and
poses. Reversal remains unresolved, with no physical-camera repro yet.
