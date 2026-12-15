# Simulating the eFoil drive

This folder reproduces the bench tests of the [efoil branch](../../../README.md) in AM32 SITL: a model of the
65161 120KV bench motor, a model of the comparator error of the Atlas Sink, and a script for the two kinds of
bench runs. In upstream AM32 the models and scripts would belong in [ESCSim](https://github.com/am32-firmware/ESCSim),
they are kept here so the branch is self-contained.

## What the simulator adds

All of it is off unless the model file sets it, so the AM32 test suite and other models are unaffected.

| Model option | Meaning | Value here |
|---|---|---|
| `motor.saliency` | Lq - Ld in henry. Adds the position-dependent inductance and reluctance torque of the outrunner. | 37e-6 |
| `motor.sine_bemf` | Sinusoidal instead of trapezoidal back-EMF, as measured on the motor. | true |
| `sim.pwm_off_error_v`, `sim.pwm_off_error_v_per_a` | While PWM is off, the comparator sees the floating phase this many volts off, plus volts per amp of phase current. Faded in up to 6000 erpm, otherwise the motor cannot start. | -3 V, -0.0625 V/A |
| `sim.log_commutation` | Prints the rotor angle at every commutation (`COMM time angle erpm`) to stderr. | true |

The comparator error is an assumption, not a measurement. -3 V fits the no-load behaviour above 10000 erpm, the
current-dependent part fits the step durations and early zero crosses logged on the bench at 60 A. With it, stock
AM32 stalls at 12 Nm as it lost sync on the bench. Which error the real comparator has is still open.

`Src/sitl_timers.c` also fixes a race in the interval timer: an interrupt that reset the timer between reading the
time and the base made the count wrap around to about 2.5e9. It happens in upstream SITL as well, 34 times in one run
of the ESCSim CI tests, and is prepared as a separate contribution (branch `sitl-interval-timer-race`).

Target `AM32_SITL_EFOIL_CAN` is the SITL build with the three polling mode changes and threshold 800, as in the Atlas
Sink target.

## Run

```
make AM32_SITL_EFOIL_CAN AM32_SITL_CAN
python3 Mcu/SITL/efoil/bench.py load obj/AM32_AM32_SITL_EFOIL_CAN_2.22.elf 6000 12,18.5
python3 Mcu/SITL/efoil/bench.py load obj/AM32_AM32_SITL_EFOIL_CAN_2.22.elf 10500 7.65,10.6
python3 Mcu/SITL/efoil/bench.py steps obj/AM32_AM32_SITL_EFOIL_CAN_2.22.elf 1720,1720,1720 --prop 3.42e-5
python3 Mcu/SITL/efoil/bench.py steps obj/AM32_AM32_SITL_EFOIL_CAN_2.22.elf 1880,1880
python3 Mcu/SITL/efoil/bench.py load obj/AM32_AM32_SITL_CAN_2.22.elf 6000 12
```

- `load`: holds the speed by throttle, then raises the load torque in steps (0.5 s ramp, 0.5 s settle, 1 s
  measured). 12 Nm at 6000 erpm is about 100 A brake current on the bench, 18.5 Nm about 160 A.
- `steps`: throttle steps from 1150 us, 5 s up and 2.5 s down, with a propeller load. `--prop 3.42e-5` gives about
  60 A at the top, the default `9.11e-5` about 160 A.

Each run takes 1 to 2 minutes (simulation at half real time), several can run in parallel. Python 3 without extra
packages. Tested on macOS (clang) and should run wherever the AM32 SITL builds.

The angle is the rotor position at commutation within the 60 degree step, measured from the peak of the back-EMF.
Larger means later. Its spread shows how evenly the motor is commutated.

## Expected results

With the changes:

```
 12.0 Nm    5073 erpm (4478-5478), throttle 1640 us, battery 74.9 A 3650 W, phase max 162 A, desyncs 0, angle 41.4 +-0.6 deg
 18.5 Nm    5351 erpm (4939-5616), throttle 1823 us, battery 143.0 A 6651 W, phase max 239 A, desyncs 0, angle 34.4 +-4.2 deg
  7.7 Nm    9725 erpm (9202-10080), throttle 1839 us, battery 67.7 A 3324 W, phase max 111 A, desyncs 0, angle 46.6 +-1.3 deg
 10.6 Nm   10084 erpm (9839-10203), throttle 1950 us, battery 103.6 A 4962 W, phase max 145 A, desyncs 0, angle 41.5 +-2.8 deg
step 1720 us: ok, 1991 -> 10082 erpm, 90% after 0.73 s, battery max 68 A, phase max up 68 / down 65 A, back at 1993 erpm
step 1880 us: ok, 1898 -> 9515 erpm, 90% after 0.90 s, battery max 137 A, phase max up 137 / down 136 A, back at 1905 erpm
```

Stock AM32 at 12 Nm stalls:

```
 12.0 Nm       5 erpm (0-183), throttle 1950 us, battery 20.8 A 969 W, phase max 353 A, desyncs 6, angle 46.5 +-6.6 deg
```

To see what one change does, remove its define from the `AM32_SITL_EFOIL_CAN` block in `Inc/targets.h` and rebuild.
The results of doing that for each change are in the [main README](../../../README.md#effect-of-each-change).

## Limits

R, L, saliency and KV of the motor model were measured with the VESC motor detection. The comparator error is fitted to bench logs, not
measured directly, and only for this ESC. Bench and simulation agree on where stock AM32 fails and on
the phase current, not to the watt.
