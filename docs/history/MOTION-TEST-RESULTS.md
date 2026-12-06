# In-app motion tests, 2026-10-26

Four guarded tests ran through the in-app browser, using the MacBook camera at
1280 x 720 and the user's 21-view calibration, RMS 0.176 pixels. Chrome's camera
ID differs from the in-app ID; the calibration now has an explicit same-camera
alias, preserving the original ID and intrinsics. No Chrome UI actions were used
to run these tests.

Values tested: +20, +50, -50, +50. Each hold lasted about 4 seconds, followed by
five successful zero writes. No tracking-loss abort occurred. No opposite-sign
command was sent during a hold. Completed nonzero writes numbered 43, 44, 44, 42;
maximum gap was 120 ms. Stop requested at 4.084, 4.074, 4.081, 4.008 seconds.
Tracking was stopped after the trials and optional image saving turned off.

## Findings

The three +/-50 trials reproduce a strong slowdown after about 2.5 seconds,
while the commanded value remains unchanged. A substantial reversal during the
hold is NOT established. The two +50 trials show a small return after the stop.

Saved images were reprocessed with OpenCV subpixel corner refinement to reduce
integer-corner jitter. Pre-movement camera-Y standard deviation was 0.05-0.10
 degrees in these clips, versus roughly 0.7 degrees in the original live poses.
These are camera-coordinate estimates, not encoder readings or a calibration
of raw command units to physical speed.

| Trial | Value | Early slope, 0.5-2.5s | Late slope, 2.5-4s |
| --- | ---: | ---: | ---: |
| 1 | +20 | -0.118 deg/s | -0.002 deg/s |
| 2 | +50 | -2.027 deg/s | -0.131 deg/s |
| 3 | -50 | +3.266 deg/s | +0.448 deg/s |
| 4 | +50 | -1.888 deg/s | -0.405 deg/s |

In trials 2 and 4 the half-second median changed from about -4.9 degrees during
3.5-4s to -3.8 and -3.6 degrees during 5.5-6s, approximately a one-degree return
after stopping. Trial 3's return is less consistent. Small within-hold changes
are not sufficient evidence of a physical reversal. This does not establish
whether firmware, stabilization dynamics, mechanical loading, or command cadence
causes the slowdown. No calibration/recenter commands or parameter changes were
sent as part of these trials.

## Evidence and repeatability

- `runs/20261026T203404.561755Z-status.jsonl`: commands, notifications, poses,
  camera timestamps, server timestamps, and saved image paths.
- `runs/reversal-analysis.csv`: per-frame refined angles and image references.
- `runs/reversal-analysis.json`: per-trial summaries and half-second medians.
- `output/reversal-tests.png`: plotted refined measurements, no smoothing.
- `research/analyze_reversal.py`, `research/plot_reversal.py`: offline reproducer, no motor access.

The new Run 4-second pan test button streams +/-20 or +/-50, keeps the existing
heartbeat, and aborts if the latest pose is invalid or older than 500 ms. The
backend still caps holds at ten seconds. Browser focus loss requests a stop.
Physical stop delivery still depends on the Bluetooth connection.

Next investigation: repeat a controlled command-cadence comparison and compare
with an official-app capture under the same mounting and mode. Do not infer a
fix from the current observational data. Subpixel refinement is used in offline
analysis only; the live tracker remains unchanged for this session.


## Follow-up: mode dependence found

The next investigation isolated All Lock versus Pan Follow. See [INVESTIGATION-2026-10-26.md](INVESTIGATION-2026-10-26.md) for cadence/opcode/mode comparisons and [PROTOCOL.md](../../PROTOCOL.md) for the current protocol map. Pan Follow sustained six-second motion; All Lock reproduced the plateau. Original settings were restored after each temporary mode test.
