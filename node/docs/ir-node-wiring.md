# IR blaster node wiring (`chiggy-room-climate`)

How the AC node's IR driver was wired on its breadboard. Written down on
2026-12-13, the day chiggy took the node off the wall for winter and removed
the IR LED so the board could be reused as a staircase PIR node.

This page covers the **hardware**. The firmware that drives it is
`node/lib/ir/` (see `ir.c` for the carrier timing) and `node/boards/ir.overlay`
(the pin).

![Connections as read from the photo](img/ir-node-connections.png)

The diagram above was drawn from the photo below and reviewed by chiggy, who
said it matches. Solid lines are what the photo shows; red dashed lines are
inferred (see [What is certain](#what-is-certain)).

![The breadboard as it was when taken down, IR LED already removed](img/ir-node-breadboard.png)

## How it works

A low-side NPN switch drives the IR LED:

- The XIAO's **D0 (P0.02)** outputs a 38 kHz PWM carrier (`ir.overlay` maps
  `PWM_OUT0` to P0.02; `ir.c` sets the period to 26316 ns).
- D0 goes through a **base resistor** to the transistor's base.
- The transistor's emitter goes to **GND**, its collector to the IR LED's
  cathode.
- The LED's anode goes to 3V3 through a **current-limiting resistor**, with a
  **capacitor** next to it to cover the current pulses so they don't sag the
  coin cell.

The microcontroller pin can't source LED-level current, which is why the
transistor is there.

## Parts

| Part | Role | Value |
|---|---|---|
| XIAO nRF52840 | MCU, USB-C powered on the bench | n/a |
| Q1, NPN, TO-92 | LED switch | **unknown** (marking not readable in the photo) |
| R_base (green body, red band) | D0 to Q1 base | **unknown** (1 kΩ is typical, not verified) |
| R_led (tan body, bands look like blue/black/black/gold) | LED current limit | **unknown** (about 60 Ω by the bands, low confidence) |
| C (electrolytic) | supply decoupling for LED pulses | **unknown** (value and polarity) |
| IR LED | transmitter | removed; **unknown** model |

Fill the unknowns in here once someone reads the parts.

## Pins used

| XIAO pin | Net |
|---|---|
| D0 (P0.02), bottom-right with USB-C pointing down | PWM out, to R_base |
| 3V3 | breadboard "+" rail |
| GND | breadboard "−" rail |

Nothing else on the XIAO is used by this circuit, so D1 and the rest are free.
(The photo has the board USB-down: `TX` silkscreen at the top right means the
top-right pin is D6 and the bottom-right is D0.)

## What is certain

- The "+" rail is tied to 3V3 and the "−" rail to GND, by short straps beside
  the XIAO's lower-left pins.
- D0 → R_base → Q1 (a long wire down the right side of the board).
- A gray jumper runs from the GND rail to one Q1 lead, presumably the emitter.
- R_led's and C's top legs share one breadboard row.

## What is inferred

- Which Q1 lead is base, collector and emitter. The diagram assumes the usual
  E-B-C order for a TO-92 part, which depends on the transistor type.
- The IR LED sat between Q1's collector and the R_led/C row. It was already
  removed in the photo.
- R_led runs to 3V3 and C to GND. Their far legs go under the XIAO and can't be
  seen.
