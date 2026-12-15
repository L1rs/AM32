# AM32 for high-current eFoil drives

This branch of [AM32](https://github.com/am32-firmware/AM32) makes polling mode hold sync at high current on large
outrunners. It was developed for an eFoil: a 65161 120KV motor on a WBPTech Atlas Sink 16S160A G1 ESC (AT32F421), 14S.

Stock AM32 lost sync at 40 A in the speed range where the board gets up on the foil. With three changes to polling
mode the same setup ran clean with 180 A brake current on the bench, and it draws about the same battery power as
BLHeli_32 (0 to 3 % more).

The goal is to give these changes back to AM32. Each one lives in its own branch and is off by default.
`main` is unchanged upstream AM32. The original AM32 README is [here](https://github.com/am32-firmware/AM32#readme).

## Could this help your setup?

Probably, if most of these apply:

- A large, low-KV motor that pulls high current below about 10000 erpm (eFoil, boat, heavy propeller).
- In that range the motor stops abruptly or stutters under load, while it runs fine without load.
- More timing helps a bit, `demag_comp` does not.
- Your ESC is in polling mode there. Stock AM32 polls below `POLLING_MODE_THRESHOLD` 2000, about 10000 erpm.

The blanking window (change 1) works on every MCU. Reading before PWM off (change 2) needs a compare channel on the PWM
timer and is only implemented for **F421** and the simulator so far. Change 3 needs change 2.

## What was changed

![One commutation step in polling mode](doc/polling-sector.svg)

Between two commutations AM32 looks for the moment the floating phase crosses zero. Below the polling threshold it
reads the comparator every 50 us and accepts the zero cross after a few matching readings. The upper half of the
picture shows how this went wrong at high current on this ESC, the lower half what the three changes do, numbered as
in the table:

| # | Problem | Change | Switch |
|---|---|---|---|
| 1 | Right after commutation the phase that was switched off keeps conducting and looks like a zero cross. Interrupt mode ignores this window, polling mode did not. | Ignore the comparator until half an interval after the last zero cross, as interrupt mode does. | `POLLING_BLANKING` |
| 2 | While PWM is off, the comparator of this ESC reads the floating phase wrong, and the readings land on any point of the PWM cycle. | Read once per PWM cycle, 3 us before the phase switches off. Short on-times keep the old readings. | `BEMF_SAMPLE_PWM_ON` |
| 3 | The freewheeling current lasts longer with more current. Above about 150 A it outlasted the fixed window. | After each commutation, wait for one reading before the zero cross, at most half an interval. Same idea as `Flag_Demag_Detected` in Bluejay. | `POLLING_DEMAG_DETECT` |

In addition `POLLING_MODE_THRESHOLD` is 800 for this ESC, so polling mode stays active up to about 25000 erpm.
Interrupt mode does not use changes 2 and 3, and under load above 10000 erpm it commutated at the wrong point.

All switches are set per target in `Inc/targets.h`. Targets that do not set them build to the same binary as before.

## Results

Bench: two 65161 120KV motors coupled 1:1 by a belt. The Atlas Sink drives one of them from a 14S Li-ion pack. The
other one brakes on a VESC in current control and stands in for the propeller. "Load" is the brake current. Battery
current comes from the pack's BMS. Timing 11.25 degrees unless noted, 16 kHz PWM.

### Where stock AM32 failed

| Operating point | AM32 2.22 | With the changes |
|---|---|---|
| 6000 erpm, 40 A load | desync in every try (2.19 and 2.22, also with `demag_comp` 2) | clean |
| 6000 erpm, 100 A | - | clean |
| 6000 erpm, 160 and 180 A | - | clean, 2 s each |
| 10500 erpm, 60 / 100 / 140 A | - | clean |
| 13000 erpm, 65 A | - | clean |
| Throttle steps from 2000 to 10500 erpm, load rising like a propeller | - | 30 steps up to 180 A, no desync |

### Effect of each change

The changes were added one at a time on the bench (15 degrees timing, last step 11.25), then each one was removed again in simulation.

| Bench, step by step | Result |
|---|---|
| AM32 2.22 | desync at 40 A, 6000 erpm |
| + 1 blanking window | 40 A clean, 60 A holds with short speed dips |
| + 2 reading before PWM off | 80 A: 1483 W instead of 2148 W battery power, clean up to 140 A |
| + 3 wait for the end of the freewheeling current | 160 A and 180 A clean |
| + threshold 800 | clean at 10500 erpm up to 140 A and at 13000 erpm with 65 A |

| Simulation, one change removed | Result |
|---|---|
| without 2 (and therefore 3) | desync at 6000 erpm under load and on a 160 A throttle step |
| without 3 | desync at 18.5 Nm |
| without 1 | no desync, but phase current peaks of 247 A instead of 162 A at 12 Nm, commutation point scatters by 9 degrees instead of about 1 |
| threshold 2000 instead of 800 | no desync, 4 to 5 % more battery power at 10000 erpm |

### Compared with BLHeli_32

Same motor and bench, SEQURE ESC with BLHeli_32. Battery power from BMS current and voltage, 2 s at each point:

| Operating point | AM32 with the changes | BLHeli_32 | Difference |
|---|---|---|---|
| 4000 erpm, 100 A | 1806 W | 1754 W | +2.9 % |
| 6000 erpm, 160 A (battery current, clamp meter) | 79.0 A | 78.7 A | +0.4 % |
| 10500 erpm, 60 A | 2052 W | 2048 W | +0.2 % |
| 10500 erpm, 100 A | 3480 W | 3458 W | +0.6 % |
| 10500 erpm, 140 A | 5125 W | 5064 W | +1.2 % |
| 13000 erpm, 65 A | 2723 W | 2693 W | +1.1 % |

Differences of about 1 % are within the scatter of single runs.

## How it was tested

- **Bench.** 85 runs with AM32, including the failing ones. Load points: 2 s ramp, 2 s hold. Throttle steps: from 1150
  us to the target throttle at once, brake current rising with erpm squared, held up to 4 s. Every run stops by itself
  on a speed drop, a speed mismatch between the two motors (belt slip) or a battery limit.
- **This branch as it is.** On the bench at no load, 100 A at 6000 erpm, 60, 100 and 140 A at 10500 erpm and five
  throttle steps up to 100 A: all clean, within 1 % of the earlier builds. The 160 A, 180 A and 13000 erpm results
  above come from earlier builds with the same three changes plus two measures that were removed afterwards because
  they made no difference in simulation (averaging two zero crosses, restarting the count on a wrong reading).
- **Simulation.** AM32's own SITL with a model of the bench motor (R, L, saliency and KV measured), plus an assumed
  comparator error while PWM is off. Model, simulator changes and the script for the bench runs are in
  [`Mcu/SITL/efoil`](Mcu/SITL/efoil/README.md), so the results here can be reproduced and the changes developed
  further without the hardware.
- **AM32 test suite.** ESCSim `run_ci_tests.py` with all switches on for the SITL target: 59 of 59, same as `main`.
  Calibration tests (gt2215, nano2216) pass, AddressSanitizer finds nothing. Targets without the switches build to
  identical binaries (12 targets on 11 MCU families checked), all 117 F421 targets build.

## Limits

- One ESC type, one motor type, bench only. Not yet run on the water.
- Longest loads: 10 s at 60 A, 5 s at 100 A, 2 s at 140 to 180 A. No continuous load yet.
- Below 6000 erpm only tested up to 100 A at 4000 erpm.
- Keep the throttle ramp slow (`max_ramp` 0.1 %/ms). Faster ramps can lose sync in simulation.
- The motors of the AM32 test suite are small (up to about 12 A). They show that nothing else broke, not the
  high-current behaviour.

## Atlas Sink 16S160A G1 target

Target `WBPTECH_AT16160G1_F421`: pins, dead time (1.5 us) and voltage divider match the stock AM32 2.19 build of this
ESC. It has 64 KB flash, so the settings sit at 0x0800F800. Current sense (2.9 mV/A, offset 649 mV) was calibrated
with a DC clamp meter. Pin PB8 is driven as in the stock build, its purpose is unknown.

Settings used on the bench:

| Setting | Value |
|---|---|
| Timing (`advance_level`) | 22 = 11.25 degrees |
| `max_ramp` | 1 = 0.1 %/ms |
| PWM frequency | 16 kHz |
| Motor KV setting | 100 (higher values limit throttle at low speed) |
| Motor poles | 6 |
| Complementary PWM | on |
| `demag_comp` | 2 |

Build with `make WBPTECH_AT16160G1_F421` and flash with the AM32 configurator like any other AM32 build.
Use at your own risk: a desync at high current can damage the ESC, the motor or the drive train.

## Status

| Branch | Content | Status |
|---|---|---|
| [`polling-blanking`](https://github.com/L1rs/AM32/tree/polling-blanking) | change 1 | [AM32 pull request #490](https://github.com/am32-firmware/AM32/pull/490) |
| `bemf-sample-pwm-on` | change 2 | next |
| `polling-demag-detect` | change 3 | after that |
| `target-atlas-sink-16s160a` | ESC target | independent |
| `sitl-interval-timer-race` | simulator fix: the SITL interval timer could return a count of about 2.5e9 | prepared, independent |
| `efoil` | all of the above, enabled for the Atlas Sink, plus the simulation | this branch |

License: GPL-3.0, as AM32.
