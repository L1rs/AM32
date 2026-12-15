#!/usr/bin/env python3
"""Load tests of the eFoil drive in AM32 SITL, as run on the bench.

  bench.py load ELF RPM NM[,NM...]  hold RPM (erpm) by throttle, then step up the
                                    load torque; reports battery power, phase
                                    current and the commutation angle
  bench.py steps ELF US[,US...]     throttle steps from 1150 us with a
                                    propeller load, 5 s up, 2.5 s down

Options: --model JSON (default motor_65161_120kv.json next to this file),
--prop K (propeller load in Nm/(rad/s)^2 for steps), --timing, --demag, --ramp
(AM32 settings bytes). Needs the model's stuck_torque for the load command.
"""
import argparse, json, math, os, socket, struct, subprocess, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
# settings of the bench ESC (AM32 2.22 eeprom layout, Inc/eeprom.h), rest erased
SETTINGS = [1, 4, 1, 2, 22, 3, 3, 1, 10, 100, 0, 100, 0, 0, 2, 0, 0, 0, 0, 0, 1, 0, 1, 22, 16, 100, 2, 6,
            0, 0, 0, 1, 145, 105, 126, 50, 0, 50, 0, 0, 10, 10, 10, 95, 102, 4, 1, 0]

a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('mode', choices=['load', 'steps'])
a.add_argument('elf')
a.add_argument('args', nargs='+')
a.add_argument('--model', default=os.path.join(HERE, 'motor_65161_120kv.json'))
a.add_argument('--prop', type=float, default=9.11e-5, help='3.42e-5: 60 A, 9.11e-5: 160 A brake current')
a.add_argument('--timing', type=int, default=22, help='advance_level, 22 = 11.25 degrees')
a.add_argument('--demag', type=int, default=2)
a.add_argument('--ramp', type=int, default=1, help='max_ramp in 0.1 %%/ms')
a.add_argument('--speed', type=float, default=0.5, help='simulation speed')
o = a.parse_args()

tmp = tempfile.mkdtemp(prefix='am32_efoil_')
model = json.load(open(o.model))
if o.mode == 'steps':
    model['motor']['load_k_omega2'] = o.prop
json.dump(model, open(os.path.join(tmp, 'model.json'), 'w'))
pp = model['motor']['poles'] // 2
ee = bytearray(SETTINGS) + b'\xff' * (192 - len(SETTINGS))
ee[23], ee[14], ee[5] = o.timing, o.demag, o.ramp
open(os.path.join(tmp, 'eeprom.bin'), 'wb').write(ee)

port = 20000 + 2 * (os.getpid() % 20000)
log = os.path.join(tmp, 'sitl.log')
sim = subprocess.Popen([o.elf, '-c', os.path.join(tmp, 'model.json'), '-e', os.path.join(tmp, 'eeprom.bin'),
                        '-p', str(port), '-P', str(port + 1), '-s', str(o.speed), '-u', 'mcast:%d' % (port % 8)],
                       stderr=open(log, 'w'), stdout=subprocess.DEVNULL)
u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
u.setblocking(False)
INPUT, CTRL = ('127.0.0.1', port), ('127.0.0.1', port + 1)
us, t_sub, t_tx, t_start = 1000.0, 0, 0, time.time()
state = dict(t=0, erpm=0, desync=0)
hist = []  # (t, erpm, battery A, battery V, max phase A, desyncs)


def set_load(nm):
    u.sendto(struct.pack('<HBBf', 0x5353, 7, 0, min(nm / model['motor']['stuck_torque'], .99)), CTRL)


def tick():
    global t_sub, t_tx
    now = time.time()
    try:
        if now - t_sub > .5:  # subscribe to the state stream
            u.sendto(struct.pack('<HBBI', 0x5353, 0, 2, 100000), CTRL)
            t_sub = now
        if now - t_tx > .008:  # throttle as DShot
            x = 0 if us < 1048 else int(48 + (us - 1048) * 1999 / 952)
            x <<= 1
            u.sendto(struct.pack('<HBBHH', 0x4453, 2, 4, 0, x << 4 | ((x ^ x >> 4 ^ x >> 8) & 15)), INPUT)
            t_tx = now
    except OSError:
        pass
    try:
        while True:
            d = u.recv(2000)
            if struct.unpack('<H', d[:2])[0] != 0x5354:
                continue
            for k in range(d[3]):
                r = d[4 + k * 100:4 + k * 100 + 100]
                q = struct.unpack('<Q11f4B4x', r[:60])
                des = struct.unpack('<fI', r[92:100])[1]
                state.update(t=q[0] / 1e9, erpm=abs(q[1]) * pp * 60 / 2 / math.pi, desync=des)
                hist.append((state['t'], state['erpm'], q[11], q[10], max(map(abs, q[4:7])), des))
    except (BlockingIOError, ConnectionRefusedError):
        pass
    time.sleep(.001)


integ, t_reg, target = 0, 0, 0


def run_until(t_end, regulate=False):
    global us, integ, t_reg
    while state['t'] < t_end and sim.poll() is None and time.time() - t_start < 240:
        tick()
        if regulate and state['t'] - t_reg >= .005:  # PI speed control by throttle
            t_reg = state['t']
            m = [h[1] for h in hist[-50:]]
            err = target - sum(m) / len(m)
            integ = max(0, min(900, integ + err * .0006))
            us = max(1100, min(1950, 1050 + integ + err * .02))


def wait(s, regulate=False):
    run_until(state['t'] + s, regulate)


def summary(h):
    n = len(h)
    return '%5.0f erpm (%.0f-%.0f), throttle %.0f us, battery %.1f A %.0f W, phase max %.0f A, desyncs %d' % (
        sum(x[1] for x in h) / n, min(x[1] for x in h), max(x[1] for x in h), us,
        sum(x[2] for x in h) / n, sum(x[2] * x[3] for x in h) / n, max(x[4] for x in h), h[-1][5])


def angle(t0, t1):
    """mean commutation angle within the 60 degree step and its spread"""
    x = []
    for line in open(log):
        if line.startswith('COMM '):
            t, deg = map(float, line.split()[1:3])
            if t0 <= t <= t1:
                x.append(deg * math.pi / 30)
    if len(x) < 6:
        return 'no commutations'
    c = sum(map(math.cos, x)) / len(x)
    s = sum(map(math.sin, x)) / len(x)
    spread = math.sqrt(max(0, -2 * math.log(max(1e-9, math.hypot(c, s))))) * 30 / math.pi
    return 'angle %4.1f +-%.1f deg' % (math.atan2(s, c) * 30 / math.pi % 60, spread)


try:
    if o.mode == 'load':
        target, torques = float(o.args[0]), [float(x) for x in o.args[1].split(',')]
        run_until(4)
        us = 1150
        wait(1.5)
        while us < 1580 and state['erpm'] < target:
            us += 5
            wait(.04)
        integ, t_reg = us - 1050, state['t']
        n0 = len(hist)
        wait(2.5, True)
        h = hist[n0:]
        print('no load   ', summary(h[len(h) // 2:]), flush=True)
        prev = 0
        for nm in torques:
            for i in range(20):  # 0.5 s load ramp
                set_load(prev + (nm - prev) * (i + 1) / 20)
                wait(.025, True)
            wait(.5, True)
            n0 = len(hist)
            wait(1.0, True)
            h, prev = hist[n0:], nm
            print('%5.1f Nm  ' % nm, (summary(h) + ', ' + angle(h[0][0], h[-1][0])) if h else 'no signal', flush=True)
    else:
        run_until(4)
        us = 1150
        wait(2)
        for g in [float(x) for x in o.args[0].split(',')]:
            before, d0, n0 = state['erpm'], state['desync'], len(hist)
            us = g
            wait(5)
            up, n1 = hist[n0:], len(hist)
            us = 1150
            wait(2.5)
            down = hist[n1:]
            if not up or not down:
                print('step %.0f: no signal' % g)
                break
            top = sum(x[1] for x in up[-300:]) / len(up[-300:])
            t90 = next((x[0] - up[0][0] for x in up if x[1] >= .9 * top), -1)
            ok = before > 1000 and top > (g - 1000) * 9 and state['erpm'] > 1000 and up[-1][5] == d0
            print('step %.0f us: %s, %.0f -> %.0f erpm, 90%% after %.2f s, battery max %.0f A, '
                  'phase max up %.0f / down %.0f A, back at %.0f erpm' % (
                      g, 'ok' if ok else 'FAILED', before, top, t90, max(x[2] for x in up),
                      max(x[4] for x in up), max(x[4] for x in down), state['erpm']), flush=True)
finally:
    sim.kill()
    print('log:', log)
