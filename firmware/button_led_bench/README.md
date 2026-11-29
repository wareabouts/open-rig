# Button indicator test

Standalone test for the transistor-controlled button LED. Both leg assemblies stay
disconnected. GPIO25 starts LOW; each debounced press toggles it. Holding the button
does not repeat. A held button at boot must be released before it can toggle.
The rotated OLED shows ON/OFF command state and press count with no border.
This is a commanded state, not optical or current feedback.

Wiring:
- GPIO25 -> 1 kohm -> transistor base.
- Base -> 100 kohm -> emitter.
- Emitter -> actual common GND. GPIO32 is NOT the LED power return.
- Collector -> LED minus. LED plus -> 5 V supply.
- Switch C -> GPIO32, NO -> GPIO33. C can alternatively use real GND.
- OLED SDA15/SCL4, 3V3/GND as before.

The isolated solder pads alongside GPIO34/35/VN/VP are not connections to those GPIOs.
Use the verified transistor manufacturer pinout. Preserve the unbridged pads shown
in the user's diagram. Moving the emitter return to GND must not short GPIO32 to
another signal or inadvertently connect the base to the button C contact.

For bench power, unplug USB and isolate buck OUT+ first. Use regulated 5.0 V to
VIN and supply negative to actual GND, with LED+ on the same 5 V rail. Never put
12 V on VIN. A 12 V-rated indicator may be dim or dark at 5 V; ON on the screen
only confirms the command. Power off before changing wiring.

No LittleFS/NVS writes or motor pulses. Uses the same default partition table,
retaining the offline powered-test records. This temporarily replaces the powered
guide; restore that firmware before running the motor/battery diagnostic.
