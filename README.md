# The 4222

![The 4222 faceplate: a PCM4222 evaluation module in a splintered Havana cigar box, with the PURE 2 button on the right](docs/images/faceplate.png)

A mastering plug-in by **wavRely** for 64-bit Windows (VST3). It models the Texas Instruments PCM4222 analog-to-digital converter, running from an ideal power supply, inside a cigar box from Havana.

**[Download version 1.2.1](release/The-4222-v1.2.1-Windows-VST3.zip)** · **[Read the full manual](docs/MANUAL.md)**

## What it does
- Models the whole conversion: the input pins, a 6-bit delta-sigma modulator running at 5.6 to 6.1 MHz, the chip's decimation filters, its DSD outputs and its raw modulator output.
- Measures close to TI's published noise and distortion figures (table below).
- The switches on the board are named after the real ones, and eight of them work.
- **PURE 2** button: one press switches to a model of the Antelope Pure2's A/D side, which uses the same chip.
- **Juggernaut**: an optional weight stage in front of the converter. It is not part of the chip and is off by default.
- Works from 44.1 to 384 kHz, with a constant latency of 140 samples.

| At 48 kHz | Published | This model |
|---|---|---|
| Chip, dynamic range (A-weighted) | 123 dB | 123.3 dB |
| Chip, THD+N at -1 dBFS | -108 dB | -108.0 dB |
| Pure 2, dynamic range | 122 dB | 122.0 dB (A-weighted) |
| Pure 2, THD+N | -105 dB | -105.2 dB (at -1 dBFS) |

Antelope does not state the weighting or test level for its two figures, so the ones shown are assumptions.

## Install
1. Unzip the download and copy the whole `The 4222.vst3` folder to `C:\Program Files\Common Files\VST3`.
2. Rescan plug-ins in your host.

It passes Steinberg's VST3 validator (47 of 47 tests) and this repo's own host test, both run under Wine. It has not yet been confirmed in Pyramix or on a physical Windows machine, so try it on a copy of a session first.

## What is in this repo
| Folder | Contents |
|---|---|
| `release/` | The Windows build, ready to install |
| `docs/` | The manual and faceplate pictures |
| `src/` | Plug-in source: converter engine, panel, VST3 wrapper |
| `art/` | 3D scene, board layout, labels and rendered artwork |
| `test/` | Measurements against the datasheet, and a small Windows test host |
| `tools/` | Filter design and artwork packing |
| `third_party/`, `licenses/` | Libraries and license texts |

Build steps are in [the manual](docs/MANUAL.md#building-from-source).

## Legal
This is an independent project. It is not made, endorsed or supported by Texas Instruments, Antelope Audio or Steinberg. Product and company names are used only to say what is being modelled, and belong to their owners. VST is a registered trademark of Steinberg Media Technologies GmbH.

No license has been chosen yet for the project's own code and artwork. Third-party parts keep their own licenses, listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
