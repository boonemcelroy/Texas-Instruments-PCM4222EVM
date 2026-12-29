# The 4222: user manual

Version 1.2.1, by wavRely. Windows 64-bit, VST3.

![The faceplate](images/faceplate.png)

1. [What it is](#what-it-is)
2. [Installing](#installing)
3. [Quick start](#quick-start)
4. [The panel](#the-panel)
5. [The PURE 2 button](#the-pure-2-button)
6. [Controls in the parameter list](#controls-in-the-parameter-list)
7. [Sample rates, latency and CPU](#sample-rates-latency-and-cpu)
8. [Measured performance](#measured-performance)
9. [What is fact and what is modelled](#what-is-fact-and-what-is-modelled)
10. [Troubleshooting](#troubleshooting)
11. [Building from source](#building-from-source)
12. [Version history](#version-history)

## What it is
The 4222 passes your audio through a model of the Texas Instruments PCM4222 converter. It rebuilds the analog signal, feeds it to the chip's input, runs the modulator, and returns what comes out of the output you choose.

The signal goes through these steps:

1. Drive (input level)
2. Juggernaut, if armed
3. Pure 2 input stage and supply, if on
4. The PCM4222: input pins, 6-bit modulator, then one of the PCM, DSD or modulator outputs
5. High-pass filter, clipping and word length (PCM output only)
6. Output level

The real chip is very clean, so at normal levels the change is small. The character comes from pushing the level into it, or from Juggernaut.

## Installing
1. Unzip `The-4222-v1.2.1-Windows-VST3.zip`.
2. Copy the whole `The 4222.vst3` folder to `C:\Program Files\Common Files\VST3`. Replace the old folder if you are updating.
3. Rescan plug-ins in your host. It is listed under the developer name **wavRely**.

**Pyramix:** this is a VST3 plug-in only, so you need a version that loads VST3. The Pyramix 15 release notes list VST3 support; the Pyramix 11 notes say it is not supported.

The processor needs SSE4.2, which nearly every 64-bit PC has.

## Quick start
- **Clean converter:** load it and leave everything as it is. You get 24-bit PCM through the Classic filter.
- **Antelope Pure 2:** press the PURE 2 button.
- **Converter clipping:** raise Drive in the parameter list until the OVF LEDs flash. Turn Link on to compare at the same level.
- **Juggernaut:** set Juggernaut to Armed in the parameter list, then adjust Yield. It gets louder, so match levels when you compare.

## The panel
Point at a working control to see what it does and how it is set. Click to change it. Drag the window edge to resize it, from 60% to 200%.

Up is HI on SW1. On SW3, HI is to the left. Everything is LO when you first load it.

| Switch | Block | LO | HI |
|---|---|---|---|
| HPFDR | SW1 | Right high-pass filter on | Right high-pass filter off |
| HPFDL | SW1 | Left high-pass filter on | Left high-pass filter off |
| DF | SW1 | Classic filter | Low Group Delay filter |
| DSDEN | SW1 | PCM output | DSD output |
| MODEN | SW1 | Normal | Raw 6-bit modulator output. Takes priority over DSDEN |
| DSDMODE | SW1 | DSD at 64x | DSD at 128x |
| OWL0 and OWL1 | SW3 | See below | See below |

**High-pass filter.** It removes DC offset, with a corner at 1 Hz at 48 kHz that rises with the sample rate. With it off, you get the 3 mV offset that the real chip has.

**Word length.** Both switches set it together, with triangular dither below 24 bits:

| OWL1 | OWL0 | Output |
|---|---|---|
| LO | LO | 24-bit |
| LO | HI | 18-bit |
| HI | LO | 20-bit |
| HI | HI | 16-bit |

**Filters.** Classic is linear phase, with a stop band about 100 dB down. Low Group Delay is shorter, with a stop band about 90 dB down.

**DSD and modulator outputs.** These are converted back to PCM so your host can play them. Word length and the HPFDL and HPFDR switches do not apply to them.

**LED1 and LED2** are the left and right overflow lights. They flash when the PCM or modulator output goes over full scale.

The other switches, buttons and connectors are there because the real board has them. They do nothing here. The chip and the switch blocks are drawn larger than life so you can read and click them.

## The PURE 2 button
![The PURE 2 button lit](images/faceplate-pure2-on.png)

One press switches to a model of the Antelope Pure2's A/D side and sets all eight working switches to LO, which is 24-bit PCM. The ring lights up. Press it again to go back to the TI board. The switches stay at LO.

| | TI board | Pure 2 |
|---|---|---|
| Peaks above -1 dBFS | Cut flat at full scale | Rounded off just under full scale |
| THD+N at -1 dBFS | -108 dB | -105 dB |
| Dynamic range (A-weighted) | 123.3 dB | 122 dB |
| Power supply | Ideal | Linear, with ripple estimated at -146 dB |
| Clock | Ideal | Ideal |

Below -1 dBFS, the two sound the same for practical purposes. To hear the difference, push peaks into the top 1 dB. From about 3 dB over, both clip in nearly the same way.

If the host changes the Pure 2 parameter through automation, the switches stay where they are.

## Controls in the parameter list
These have no control on the panel. Use your host's parameter list, generic editor or automation.

| Parameter | Range | Default | What it does |
|---|---|---|---|
| Drive | -12 to +24 dB | 0 dB | Level into the converter |
| Output | -24 to +12 dB | 0 dB | Level after the converter |
| Link | Off, On | Off | Takes the Drive amount back off the output |
| Bypass | Off, On | Off | Passes the untouched signal, delayed to match |
| Juggernaut | Safe, Armed | Safe | Turns the weight stage on |
| Yield | 0 to 100% | 50% | How hard Juggernaut hits. It scales the next three |
| Weight | 0 to 100% | 50% | Lifts the bottom end and clears some low mids |
| Punch | 0 to 100% | 50% | Lifts transients |
| Density | 0 to 100% | 50% | Parallel compression |

The panel switches and the PURE 2 button are in the same list, so they can be automated too. DF appears as "DF Filter" and DSDMODE as "DSD Rate".

## Sample rates, latency and CPU
| Session rate | How the chip runs |
|---|---|
| 44.1 and 48 kHz | 128x oversampling |
| 88.2 and 96 kHz | 64x oversampling |
| 176.4 and 192 kHz | 32x oversampling. Always uses the Low Group Delay filter, because the chip has no other at this speed |
| 352.8 and 384 kHz | Always uses the modulator or DSD output, because the chip has no PCM output above 216 kHz |

Latency is 140 samples at every rate and setting, and is reported to the host. In our tests it used 12 to 25% of one processor core for a stereo track, with the DSD output using the most.

## Measured performance
These come from `test/measure.py`, which measures the engine the way TI characterised the chip.

| Test | Datasheet | Model |
|---|---|---|
| Dynamic range, 48 kHz | 121 dB, 123 dB A-weighted | 121.3 dB, 123.3 dB |
| Dynamic range, 96 kHz | 118 dB, 123 dB A-weighted | 118.2 dB, 123.0 dB |
| Dynamic range, 192 kHz | 112 dB, 123 dB A-weighted | 111.7 dB, 123.0 dB |
| Dynamic range, DSD 64x | 118 dB | 117.7 dB |
| Dynamic range, DSD 128x | 121 dB | 121.2 dB |
| Dynamic range, modulator output | 122 dB, 124 dB A-weighted | 122.3 dB, 124.4 dB |
| THD+N at -1 dB, 48 kHz | -108 dB | -108.0 dB |
| THD+N at -1 dB, 96 kHz | -108 dB | -107.6 dB |
| THD+N at -1 dB, 192 kHz | -106 dB | -106.2 dB |
| Channel separation, 10 kHz | -135 dB | -134.4 dB |
| Classic filter stop band | -100 dB | -100.9 dB |
| Low Group Delay filter stop band | -90 dB | -89.0 dB |

## What is fact and what is modelled
**From TI's datasheet (SBAS399A):** modulator rates and 6-bit output, filter ripple, stop band and delay, noise and distortion figures, channel separation, high-pass corner, DC offset, input clamp voltage, dither type and switch functions.

**Not published by TI, so designed here to land on the published measurements:** the modulator's internal loop, the exact filter coefficients, the DSD engine's loop, and how the chip behaves above full scale.

**From Antelope's brochure and manual:** the Pure2 uses the PCM4222, a multi-stage linear supply, and an analog driver stage that "gently handles overloads". Dynamic range is 122 dB and THD+N is -105 dB.

**Assumed or designed here for the Pure 2:** the weighting and test level behind those two figures, the mix of harmonics, the exact shape of the overload curve, and the supply ripple. We found no public schematic.

**The board artwork** follows TI's product photo and parts list for the PCM4222EVM. The cigar brand is invented.

## Troubleshooting
**The host does not list the plug-in.** Check that the whole `The 4222.vst3` folder is in `C:\Program Files\Common Files\VST3`, that the host supports VST3, and that you have rescanned.

**The old developer name still shows.** Rescan your plug-ins. Versions before 1.2.1 used a different name.

**I hear no difference when I load it.** That is expected at normal levels, because the chip is very clean. Raise Drive or arm Juggernaut.

**PURE 2 changed my switches.** It sets them all to LO. Set them again after pressing it if you want something else.

**The DF switch does nothing at 176.4 or 192 kHz.** The chip only has the Low Group Delay filter at those rates.

**There is a small DC offset.** HPFDL or HPFDR is HI. Set both to LO.

## Building from source
You need Linux or macOS, Python 3 and the Steinberg VST3 SDK.

```
pip install ziglang
git clone --recursive https://github.com/steinbergmedia/vst3sdk
VST3SDK=/path/to/vst3sdk ./build.sh
```

The plug-in is written to `build/The 4222.vst3`. The released build used SDK 3.8.1 and ziglang 0.17.1. The artwork is compiled in with `#embed`, so other compilers need to support that.

- `./build.sh all` also builds Steinberg's validator and the test host.
- `python3 test/measure.py` measures the engine. It needs clang, numpy and scipy.
- To render the box again: `pip install bpy pillow`, run `board.py` and `labels.py` in `art/`, then `python3 art/scene.py OUTDIR` and `python3 tools/layout.py OUTDIR`.

## Version history
| Version | Changes |
|---|---|
| 1.2.1 | Developer name set to wavRely |
| 1.2.0 | PURE 2 button |
| 1.1.1 | Cigars removed, red and white power wires added |
| 1.1.0 | Faceplate redone from TI's photo of the real board, in a splintered Havana box. Drive, Output, Link, Bypass and Juggernaut moved to the parameter list |
| 1.0.0 | First version |
