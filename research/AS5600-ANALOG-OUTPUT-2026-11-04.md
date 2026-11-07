# AS5600 analog output stuck high

## Bench evidence

Recorded in this project on November 4, 2026:

- Supply measured 3.3 V.
- CONF read as 0, selecting full-range analog output. ZPOS, MPOS and MANG were 0.
- With a suitable magnet, I²C reported MD=1, ML=0, MH=0. A short motor move changed RAW ANGLE from 1992 to approximately 2495, with AGC about 39.
- OUT measured approximately 3.3 V directly with a multimeter, including when disconnected from ESP32 D34.
- OUT is now connected to D34 again. Its reported 3145 mV is at the ESP32 ADC ceiling, not evidence that the physical output equals exactly 3.145 V.
- The user reported the requested continuity and supply checks seemed fine; exact resistance readings have not been recorded.

## Leading explanation: programming-mode pin held low

The manufacturer's datasheet, page 23, Figure 25, states that grounding PGO selects OUT-pin programming and an internal resistor holds OUT high until that procedure finishes. Page 24 distinguishes I²C angle reads from output-mode selection. This explains how valid I²C angles and CONF=0 can coexist with a high OUT voltage. Page 3 identifies PGO as chip pin 5, with an internal pull-up. [AS5600 datasheet, v1-06](https://cdn.sparkfun.com/assets/f/a/b/b/a/AS5600_Datasheet.pdf)

The official evaluation-board manual independently identifies a PGO-to-ground connection as the programming-mode selection, and identifies normal analog output as the default when a magnet is present. Its component labels belong to that evaluation board, not Alex's module. [Manufacturer evaluation-board manual, printed pages 4–7](https://look.ams-osram.com/m/4f8342513a447495/original/AS5600_UG000254_2-00.pdf)

Alex's photo shows R4 marked `202`, consistent with a 2 kΩ resistor near the GPO connector. Its connection to PGO and ground remains an inference, not a verified schematic. An externally unconnected GPO pad does not establish that the pin is electrically floating on the board.

## Next reversible checks

1. Stop and disable motor movement. With bench and battery power off, power the sensor from ESP32 USB at 3.3 V. Measure DC voltage between the module's GPO pad and GND. A value near zero supports the programming-mode explanation.
2. Disconnect USB and all sensor wires before resistance measurements. Measure GPO to GND and report the actual resistance. Approximately 2 kΩ would support the suspected R4 connection; approximately zero would instead indicate a direct connection or short.
3. If needed, use unpowered continuity checks to establish which ends of R4 connect to GPO and GND before modifying anything.
4. Do not blindly jumper GPO to 3.3 V before checking its connection to ground. Do not pulse or ground OUT as a diagnostic: the documented programming sequence can permanently alter calibration.

## Other explanations and their current status

- **Weak magnet:** normal loss-of-magnet handling drives OUT low, not high, according to datasheet page 31. Current valid detection also argues against this explanation.
- **Supply arrangement:** both supply pins must connect to 3.3 V in 3.3 V operation; compare page 32. User reports these connections passed, but actual measurements should be retained if troubleshooting continues.
- **PWM or narrowed range:** the recorded configuration argues against both. No settings or OTP should be written merely to test this hypothesis.
- **External load or short:** D34 alone cannot explain the output remaining high when disconnected. An onboard pull-up, solder bridge, or incorrect pad connection remains possible.
- **Damaged output stage:** possible, but not established by the current evidence. Verify PGO before replacing or modifying the chip.

All datasheet-dependent claims above refer to the [manufacturer datasheet](https://cdn.sparkfun.com/assets/f/a/b/b/a/AS5600_Datasheet.pdf). The module diagnosis and test ordering are engineering inferences from those specifications and the recorded bench observations.

## Two-revolution bench test

Executed after the research on November 4, 2026. Firmware `motor_encoder_bench` commanded 6400 STEP pulses at nominal 200 pulses/second, with the existing 16-microstep setup and 200-full-step motor. Motor disabled automatically at completion. No sensor settings were changed.

- 136 baseline/movement/final I²C samples, with consecutive sample numbers.
- Two forward angle wraparounds; accumulated rotation 719.824 degrees.
- Initial RAW 2496; final RAW 2494, a return difference of -0.176 degrees.
- All sampled field flags valid; AGC 37–39 and magnitude 2068–2141.
- Largest observed difference between accumulated encoder rotation and commanded pulse angle: 0.896 degrees. This includes timing, microstep position, alignment and other effects; it is not a calibrated sensor accuracy measurement.
- Connected D34 read 3145 mV throughout.
- These results establish operation over two turns under this bench setup, not loaded-rig accuracy or long-cable reliability.

Data: `../diagnostics/as5600/two-revolutions.csv`; summary: `../diagnostics/as5600/two-revolutions-summary.json`.
