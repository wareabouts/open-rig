# USB harness observations, November 28

Original raw run: `runs/usb-guided-20261128-140422/serial.jsonl` and summary.json.
Firmware V1, USB powered; battery, buck OUT+ and button LED− disconnected.
The raw files remain local and excluded from Git.

All nine guide stages completed without skips. 2,470 combined encoder readings,
zero read errors, zero magnet-health warnings, zero detected angle discontinuities,
and one boot only. OLED at 0x3c acknowledged writes without reported failure.
Eleven button presses were accepted. Operator reported missed quick taps, delayed
counter updates and an upside-down OLED. Accepted events cannot prove that other
physical taps did not occur.

Left forward net -3693 counts, backward +4057. Right forward +5682, backward -5641.
Opposite signs are an observation under operator direction labels; confirm mounting
and wheel-forward meaning before applying calibration. Left-only motion left the
right sensor stationary. Right-only motion changed the left by at most one count.
Stationary span: left 0.088 degrees, right zero. Cable-flex span: left 0.176 degrees,
right 0.088 degrees. These describe encoder variation, not absolute accuracy.

A deterministic native timing test reproduced a missed 80 ms tap inside the V1
blocking OLED transfer. Polling between transfer chunks fixed that reproduction.
V2 additionally uses a 15 ms debounce and changed-section redraws, and rotates the
display. Thirty and eighty millisecond synthetic taps pass; a five millisecond
bounce is rejected. Physical button retest remains to be observed.

No powered motor, driver-current, 20 V supply, voltage-drop, load, stopping or
motor-interference conclusions can be drawn from this USB run.

## Follow-up confirmed

The operator confirmed the V2 button presses and display updates worked well.
The short retest `runs/usb-guided-20261128-141041` completed with four accepted
presses and one boot. Dark bands in the OLED photograph were a camera shutter
artifact, not missing pixels. For subsequent firmware, use padded, larger headings
and fewer words per screen. Tabletop direction labels are not mounting calibration.

The next diagnostic is `firmware/powered_guided_bench`: offline flash logging,
explicit per-step physical button starts, lifted-wheel motor bursts, and retained
logs for USB collection after removing battery power. Prior power/driver checks
were confirmed by the operator; this change does not alter driver current settings.
