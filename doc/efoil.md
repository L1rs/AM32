# eFoil branch

This branch collects changes to polling mode for high current eFoil drives. `main` stays identical to upstream.
Every change lives in its own branch so it can go back to AM32 on its own:

| Branch | Switch | What it does |
|---|---|---|
| `polling-blanking` | `POLLING_BLANKING` | Ignores the comparator until half an interval after the last zero cross, as interrupt mode already does |
| `bemf-sample-pwm-on` | `BEMF_SAMPLE_PWM_ON` | Samples the comparator once per PWM cycle, 3 us before the phase switches off |
| `polling-demag-detect` | `POLLING_DEMAG_DETECT` | Waits until the freewheeling current has ended before looking for the zero cross |
| `target-atlas-sink-16s160a` | - | Target for the Atlas Sink 16S160A G1 (AT32F421, 64 KB flash) |

The first three build on each other in this order. All switches are off by default and set per target in
`Inc/targets.h`. Targets that do not use them build to the same binary as before.

## Why

In polling mode AM32 reads the comparator every 50 us, at any point of the PWM cycle. Two things go wrong at high current:

- While PWM is off, the comparator of this ESC reads the floating phase wrong. Zero crossings are found too early or too late.
- After a commutation the phase that was switched off still carries current. Until it has decayed, the comparator
  reads as if the zero cross had already passed. The higher the current, the longer this takes.

## Bench results

Two 65161 motors (6 poles) coupled by a belt, one driven by the Atlas Sink, the other one braking. 14S battery, 16 kHz PWM.
"Load" is the motor current of the brake. The changes were added one after the other.

| Firmware | Result |
|---|---|
| AM32 2.22 | Desync at 40 A load (15 degrees timing) |
| + blanking | 40 A clean, 60 A with speed dips |
| + sampling before PWM off | 80 A: 1483 W instead of 2148 W, clean up to 140 A |
| + demag detection | 160 A and 180 A for 2 s without desync |
| + `POLLING_MODE_THRESHOLD` 800 | Clean at 10500 erpm up to 140 A and at 13000 erpm with 65 A |

Between the second and third row two intermediate measures were active (averaging two zero crossings, and restarting the
count on every wrong sample). They made no difference in simulation once the sampling point was right and were removed.

## Limits

- The bench results above are from an earlier version with the same method. This version has had a short bench run only:
  no load at 6000 and 10500 erpm, 100 A at 6000 erpm, 60, 100 and 140 A at 10500 erpm for 2 s each, and five throttle steps
  from 2000 to 10500 erpm (three at 60 A, two at 100 A held for 4 s). All clean, power draw at 100 A and 140 A steady load within 1 % of the earlier version.
  160 A steps were only checked in SITL with a model of the comparator error. Load below 6000 erpm and continuous use are untested.
- Tested on one ESC and one motor type only.
- The throttle ramp has to stay slow (`max_ramp` 0.1 %/ms). Faster ramps can desync in simulation.
- The purpose of pin PB8 on this ESC is unknown. The branch drives it like the stock firmware.
