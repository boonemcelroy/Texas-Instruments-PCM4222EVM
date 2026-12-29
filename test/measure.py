#!/usr/bin/env python3
"""Measures the compiled engine the way TI characterised the chip and prints it beside the datasheet."""
import ctypes, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy import signal
H = os.path.dirname(os.path.abspath(__file__)); LIB = '/tmp/lib4222.so'
subprocess.check_call(['clang++', '-O3', '-msse4.1', '-std=c++17', '-shared', '-fPIC', '-Wall', '-o', LIB, H + '/capi.cpp', H + '/../src/engine.cpp'])
L = ctypes.CDLL(LIB); D = ctypes.c_double; P = ctypes.c_void_p
L.e_new.restype = P; L.e_new.argtypes = [D]; L.e_free.argtypes = [P]; L.e_latency.argtypes = [P]
L.e_ovf.argtypes = [P, ctypes.c_int]; L.e_tap.argtypes = [P]
L.e_run.argtypes = [P, P, P, ctypes.c_int, P, ctypes.c_int]
KEYS = 'drive out link tap filter word hpfl hpfr nuke yield_ weight punch density bypass pure2'.split()

def run(fs, l, r=None, block=512, info=None, **kw):
    v = dict(hpfl=1, hpfr=1, yield_=.5, weight=.5, punch=.5, density=.5); v.update(kw)
    p = np.array([v.get(k, 0) for k in KEYS], float)
    l = np.array(l, float); r = np.array(l if r is None else r, float)
    e = L.e_new(fs); lat = L.e_latency(e)
    L.e_run(e, l.ctypes.data, r.ctypes.data, len(l), p.ctypes.data, block)
    if info is not None: info.update(lat=lat, ovf=(L.e_ovf(e, 0), L.e_ovf(e, 1)), tap=L.e_tap(e))
    L.e_free(e); return l, r, lat

N = 1 << 17
def tone(fs, f, db, n):
    k = round(f * N / fs); f = k * fs / N
    return 10 ** (db / 20) * np.sin(2 * np.pi * f * np.arange(n) / fs), k
def aw(f):
    f = np.maximum(f, 1e-3); a = 12194**2 * f**4 / ((f**2 + 20.6**2) * np.sqrt((f**2 + 107.7**2) * (f**2 + 737.9**2)) * (f**2 + 12194**2))
    return a * 10 ** (2.0 / 20)
def spec(y, fs):
    y = y[-N:]; w = signal.windows.blackmanharris(N, False)
    p = np.abs(np.fft.rfft(y * w)) ** 2 / ((w ** 2).sum() * N / 2) ; p[1:] *= 1   # relative to a full-scale sine
    return np.arange(N // 2 + 1) * fs / N, p * 2
def thdn(fs, f, db, bw, a=False, ch=0, **kw):
    x, k = tone(fs, f, db, N + 24000); y = run(fs, x, **kw)[ch]
    fr, p = spec(y, fs); m = (fr >= 22) & (fr <= bw); m[max(0, k - 6):k + 7] = False
    q = p * aw(fr) ** 2 if a else p
    return 10 * np.log10(q[m].sum() ) - 0.0

def t_noise():
    o = []
    for name, fs, bw, kw, want in (('PCM 48k', 48e3, 20e3, dict(tap=0), (-121, -123)), ('PCM 96k', 96e3, 40e3, dict(tap=0), (-118, -123)),
                                   ('PCM 192k 80k', 192e3, 80e3, dict(tap=0), (-112, -123)), ('PCM 192k 40k', 192e3, 40e3, dict(tap=0), (-118, -123)),
                                   ('DSD64', 44.1e3, 20e3, dict(tap=1), (-118, None)), ('DSD128', 44.1e3, 20e3, dict(tap=2), (-121, None)),
                                   ('MBM', 48e3, 20e3, dict(tap=3), (-122, -124))):
        o.append(f'dynamic range {name:13s} datasheet {-want[0]} / A {-want[1] if want[1] else "-"}   measured {-thdn(fs,997,-60,bw,**kw):.1f} / A {-thdn(fs,997,-60,bw,a=True,**kw):.1f}')
    return o
def t_thd():
    o = []
    for name, fs, bw, tap, w in (('PCM 48k', 48e3, 20e3, 0, -108), ('PCM 96k', 96e3, 40e3, 0, -108), ('PCM 192k', 192e3, 80e3, 0, -106), ('DSD64', 44.1e3, 20e3, 1, -108), ('DSD128', 44.1e3, 20e3, 2, -108), ('MBM', 48e3, 20e3, 3, -108)):
        o.append(f'THD+N -1 dB {name:10s} datasheet {w}   measured {thdn(fs,997,-1,bw,tap=tap)+1:.1f}')
    return o
def t_pure2():
    o = [f'Pure2 dynamic range  Antelope 122   measured A {-thdn(48e3,997,-60,20e3,a=True,pure2=1):.1f} / flat {-thdn(48e3,997,-60,20e3,pure2=1):.1f}',
         f'Pure2 THD+N -1 dB    Antelope -105  measured {thdn(48e3,997,-1,20e3,pure2=1)+1:.1f}   96k {thdn(96e3,997,-1,20e3,pure2=1)+1:.1f}   192k {thdn(192e3,997,-1,20e3,pure2=1)+1:.1f}',
         'Pure2 THD+N vs level, chip alone / Pure2 (dBFS): ' + '  '.join(f'{d}:{thdn(48e3,997,d,20e3):.1f}/{thdn(48e3,997,d,20e3,pure2=1):.1f}' for d in (-3, -6, -12, -20, -40))]
    for db in (0, 1, 3, 6):
        x, k = tone(48e3, 997, 0, N + 24000); r = []
        for q in (0, 1):
            i = {}; y = run(48e3, x, drive=db, pure2=q, info=i)[0]; p = spec(y, 48e3)[1]; h = [10 * np.log10(p[k*n-4:k*n+5].sum() / p[k-4:k+5].sum()) for n in (3, 5, 7, 9, 11)]; r.append(' '.join(f'{v:.0f}' for v in h) + f' ovf {i["ovf"][0]}')
        o.append(f'+{db} dB into the clip, harmonics 3 5 7 9 11 (dBc): chip {r[0]}  |  Pure2 {r[1]}')
    return o
def t_curves():
    o = ['THD+N vs level (fig 8, dBFS): ' + '  '.join(f'{d}:{t}/{thdn(48e3,997,d,20e3):.1f}' for d, t in ((-0.3,-108.2),(-3.2,-109.7),(-7.7,-108.2),(-11.9,-107.5),(-15,-114.3),(-18.2,-119.8),(-40,-120.8)))]
    o.append('THD+N vs freq (fig 7, dBc):   ' + '  '.join(f'{f}:{t}/{thdn(48e3,f,-1,20e3)+1:.1f}' for f, t in ((20,-103.9),(33,-105.6),(56,-107),(997,-108.1),(4000,-109.2),(10000,-113.2))))
    return o
def t_xtalk():
    o = []
    for f, t in ((2000, -140), (10000, -135), (19000, -130)):
        x, k = tone(48e3, f, -1, N + 24000); y = run(48e3, x, np.zeros_like(x))[1]
        o.append(f'{f}: {t}/{10*np.log10(spec(y,48e3)[1][k-4:k+5].sum())+1:.1f}')
    return ['channel separation (fig 9): ' + '  '.join(o)]
def t_filters():
    import re
    src = open(H + '/../src/coeffs.h').read(); c = {m[0]: np.array([float(z) for z in m[1].split(',')]) for m in re.findall(r'(k\w+)\[\d+\] = \{([^}]*)\}', src)}
    o = []
    for name, st, pb, sb, gd, spec_ in (('Classic', ('kClassicA','kClassicB','kClassicC')+('kChipD',)*4, .4535, .5465, 39, '0.00015 dB, -100 dB'), ('Low GD', ('kLowGdA','kLowGdB','kLowGdC')+('kChipD',)*4, .4167, .5833, 21, '0.001 dB, -90 dB')):
        f = np.concatenate([np.linspace(0, pb, 2000), np.linspace(sb, 64, 200001)]); Hh = np.ones_like(f); d = 0
        for i, s in enumerate(st):
            side = c[s]; r = 2 ** (i + 1); w = 2 * np.pi * f / r; g = .5 + 2 * sum(side[k] * np.cos((2 * k + 1) * w) for k in range(len(side))); Hh *= g; d += (2 * len(side) - 1) / r
        h = 20 * np.log10(np.abs(Hh) + 1e-30); o.append(f'{name}: datasheet {spec_}, {gd}/fs   model ripple {h[:2000].max():+.5f}/{h[:2000].min():+.5f} dB, stop {h[2000:].max():.1f} dB, delay {d:.2f}/fs')
    return o
def t_misc():
    o = []
    for fs in (44100, 48000, 96000, 192000, 352800, 384000):
        for tap in range(4):
            x = np.zeros(8000); x[3000:] = 0.0; t = np.arange(8000); x = 0.3 * np.sin(2*np.pi*0.031*t) * np.exp(-((t-4000)/300.)**2); i = {}
            y, _, lat = run(fs, x, tap=tap, info=i); e = y[lat:] - x[:len(x) - lat]
            if tap in (0, 3) or fs < 96000: o.append(f'null {fs:6d} tap{tap}->{i["tap"]} lat {lat}: {20*np.log10(np.sqrt((e[2500:5500]**2).mean())/np.sqrt((x[2500:5500]**2).mean())):.1f} dB')
    a = np.random.default_rng(1).standard_normal(20000) * .1
    ys = [run(48e3, a, block=b)[0] for b in (1, 37, 512, 4096)]
    o.append('block-size independent: ' + str(all(np.array_equal(ys[0], y) for y in ys)))
    y, _, lat = run(48e3, a, bypass=1); o.append('bypass bit-exact: ' + str(np.array_equal(y[lat+400:], a[400:-lat])))
    for tap, db in ((0, 0), (0, 3), (0, 24), (1, 3), (1, 24), (2, 24), (3, 24)):
        x, k = tone(48e3, 997, -.5, 48000); i = {}; y = run(48e3, x, drive=db, tap=tap, info=i)[0]; o.append(f'tap{tap} drive +{db}: peak {np.abs(y[4000:]).max():.6f} ovf {i["ovf"][0]}')
    n = 48000 * 4; 
    for fs in (48000, 96000, 192000, 384000):
        for kw in (dict(), dict(nuke=1), dict(tap=2)):
            x = np.random.default_rng(1).standard_normal(int(fs * 2)) * .1; t = time.time(); run(fs, x, **kw); o.append(f'cpu {fs} {kw}: {(time.time()-t)/2*100:.0f}% of a core')
    return o
if __name__ == '__main__':
    T = [t_noise, t_thd, t_pure2, t_curves, t_xtalk, t_filters]
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(lambda f: f(), T): print('\n'.join(r), flush=True)
    print('\n'.join(t_misc()))
