# Stop and push follow-up

Standalone diagnostic derived from the tested powered guide, frozen for this
hardware run. Same pins, default flash partitions and 50 kHz encoder buses.
No BLE, floor motor driving or playback. Never formats storage.

Previous /powered.jsonl and its markers are untouched. New records use
/followup.jsonl and /followup-{prepared,active,complete}. PREPARE is accepted only
before this follow-up has started. EXPORT works with diagnostics/powered_bench.py
and exports this sketch's follow-up log. Completed or interrupted runs lock on
reboot and cannot be overwritten. STATUS and VERIFY_STORAGE remain available.

## Operator sequence

Disconnect USB before connecting the existing 5 V buck and battery. LED supply
stays at regulated 5 V with the extra 1 kΩ LED-series resistor and the existing
1 kΩ base resistor. GPIO32 remains LOW for this tested harness.

1. LIFT RIG: both driven wheels off the floor. Hold button two seconds, release.
2. STOP TEST: tap and release to start both motors at nominal 100 pulses/s.
3. PRESS NOW: press again while they move. LED flashes quickly. Motors stop on
   raw contact closure. Maximum 800 pulses, with a bounded deadline. No OLED or
   flash writes occur with motors enabled. A missed press shows TRY STOP and
   allows an explicit retry; sensor and storage faults still lock the guide.
4. STOP OK: tap to reach ON FLOOR. Lower the rig with drivers disabled, then tap.
5. PUSH NOW: gently push forward/back and turn for up to 30 seconds; LED blinks
   slowly. Tap to save early. Do not force resistant wheels. Both encoders must
   span at least 32 unwrapped raw counts each, rejecting small stationary jitter.
   This is a basic movement check, not calibrated travel.
   NO PUSH offers an explicit retry if motion was insufficient. Health faults lock.
6. PUSH OK: tap to ALL SAVED. LED off. Disconnect battery and buck OUT+ before USB.

Solid LED means input expected; fast flashing means press NOW to stop; slow
flashing means manual recording. Screen text remains the primary instruction.
All stage attempts, including retries, remain in the journal. A retry is not a
pass. observed_travel records per-attempt travel; report aggregates by stage may
combine attempts. No XY pose, distance, slip or playback accuracy is inferred.
Both encoders sample about 20 Hz. RAM buffers are saved after each attempt;
a power cut during an attempt loses its pending samples, but its start remains.
