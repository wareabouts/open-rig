# Base remote OLED corruption, November 28, 2026

The operator reported scrambled pixels after joining Wi-Fi. Corruption persisted
on USB power. USB status frames showed healthy encoders, joined Wi-Fi and no
motion. The supplied video and photos showed display corruption, not a printed
firmware error. A later photo during the probe showed readable but shifted text.

## Reproduction on the real ESP32

A temporary copy of base_remote added checked writes of the same framebuffer
using either 127 or 16 data bytes per transaction. Bus stayed at 50 kHz with the
existing 5 ms timeout. No motion commands were sent.

```
[DEBUG-oled] data_bytes=127 failed=8 last_error=4 elapsed_ms=42
[DEBUG-oled] data_bytes=16 failed=0 last_error=0 elapsed_ms=221
```

All eight full-size transfers failed; the final shorter remainder succeeded.
All 64 small transfers succeeded. The ESP32 Wire API reported code 4, not its
specific timeout code 5. The timing mismatch is independently visible in the
installed source: Adafruit_SSD1306 uses I2C_BUFFER_LENGTH=128, including one
control byte. With address and ACK bits, a full transaction takes at least
23.22 ms at 50 kHz, exceeding the configured 5 ms timeout. The library's display()
method discards endTransmission() results.

The previous stop_push_followup diagnostic already used checked 16-byte writes.
The base_remote implementation regressed to oled.display(). Wi-Fi was present
when discovered but is not required to reproduce the transfer failures.

Local raw evidence is in runs/oled-diagnosis-20261128/, including the temporary
probe source and serial capture. These files are excluded from Git.

## Fix and regression coverage

OledFrameWriter sends 16-byte chunks, explicitly sets horizontal addressing and
the column/page range for each chunk, checks transaction results, and skips
unchanged chunks. A failed frame invalidates the cache so the next attempt
repaints the entire screen. Display errors disarm the base and are reported
through the existing error message and new OLED telemetry fields. Arming
requires a successful display update. No temporary probe code remains in the
production sketch. Wi-Fi credentials and previous diagnostic files are retained.

`python -m unittest tests.test_base_oled` compiles the actual screen() call site
against a bus fake enforcing the 50 kHz / 5 ms budget. Before the fix it failed
on `buses[1].errors==0`. After the fix it passes, including complete frame
coverage, unchanged-frame caching and full redraw after an injected bus failure.
The test models the transfer budget; physical readability still requires the
operator's visual check. Timer stop and drive-lease tests also pass.

## Installed firmware check

Build `oled-chunks-v2` compiled and uploaded with flash verification. A 15-second
USB capture contained 104 valid revised status frames, 16 successful display
updates and zero OLED errors. Wi-Fi was joined and both encoders were healthy;
armed and moving remained false. The operator confirmed upright, correctly aligned text and the Wi-Fi address.
A second capture reached 46 display updates with zero errors and healthy sensors.
