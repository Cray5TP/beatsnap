<p align="center"><img src="assets/hero.png" alt="beatsnap: cut 2 frames before the beat, frame-exact. 1008 of 1008 picked hits within 25 ms of a true drum onset" width="100%"></p>

<p align="center">
  <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="MIT">
  <img src="https://img.shields.io/badge/python-3.9%2B-3776ab?style=flat-square" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/deps-numpy%20%2B%20scipy%20only-00a888?style=flat-square" alt="numpy + scipy only">
  <img src="https://img.shields.io/badge/tests-26%20passing-00a888?style=flat-square" alt="26 tests passing">
  <img src="https://img.shields.io/badge/measured-synthetic%20audio-e76624?style=flat-square" alt="measured on synthetic audio">
</p>

<h1 align="center">🎬 1,008 of 1,008 picked hits landed<br>within 25 ms of the real drum hit.</h1>

<h3 align="center">beatsnap finds onsets, BPM and the beat grid with numpy and scipy only, picks the 3-5 hits worth cutting on, and snaps your cut frames to them.<br>Measured on 252 synthetic drum tracks with known ground truth, not on a vibe.</h3>

<br>

<table align="center"><tr>
<td align="center" width="33%"><h2>🎯 1,008 / 1,008</h2><b>picked hits within 25 ms of a true onset</b><br><sub>854 on the exact frame at 30 fps, the other 154 one frame late</sub></td>
<td align="center" width="33%"><h2>🎼 220 / 252</h2><b>tracks with the BPM right (within 2%)</b><br><sub>the 32 misses are all 2x errors, all at 83 BPM or slower</sub></td>
<td align="center" width="33%"><h2>⚡ 0.23 s</h2><b>per minute of audio</b><br><sub>about 260x real time, flat from 1 to 5 minute tracks</sub></td>
</tr></table>

<p align="center"><a href="#-install">🚀 Install</a> · <a href="#-results">📊 Results</a> · <a href="#%EF%B8%8F-how-it-works">⚙️ How it works</a> · <a href="#%EF%B8%8F-limits">⚠️ Limits</a> · <a href="README.ko.md">🇰🇷 한국어</a></p>

<p align="center"><img src="assets/results.png" alt="BPM result and onset F1 for 9 conditions on synthetic audio" width="100%"></p>

<p align="center"><img src="assets/flow.gif" alt="onsets appear, the beat grid is laid over them, four hits are picked, the cut sits 2 frames before each hit, JSON comes out" width="88%"></p>

## 🌱 New here?

When you edit a video to music, the picture should change right when a drum hits, or it feels off. Finding those hits by ear and counting frames is slow. beatsnap listens to a song file, finds the strong drum hits and the tempo, and tells your editor which frame to cut on. It is for anyone cutting short videos or Reels to music. The headline "1,008 of 1,008" means every hit the tool picked was within 25 thousandths of a second of a real drum hit in the test songs, which is about the length of one frame. Careful: the test songs were computer-made drum loops, so real music may score lower.

## Before → After

<p align="center"><img src="assets/before-after.png" alt="Before and after" width="100%"></p>

Left: a synthetic 16 s drum loop as a plain waveform. Right: the real `beatsnap plan` picture and text for the same audio (BPM, onsets, chosen cut points). Regenerate with `python analysis/before_after.py`.

## 🤔 Why

When you cut a Reel or a short to music you do not want every cut on the beat. You want 3 to 5 big hits landed frame-exact, with the picture change **1 to 3 frames before** the sound (the usual editing convention: a cut that lands slightly early feels in sync, a late one feels off). Doing that by ear is slow. `librosa` can find the beats, but it is a heavier install and it does not pick the hits or give you frame numbers.

`beatsnap` is one file. It uses numpy and scipy, nothing else, and gives you frame numbers for your editor.

| Output | What it is |
|---|---|
| `tempo` | BPM, grid offset, confidence, up to 3 alternative tempos |
| `beats`, `downbeats` | the beat grid in seconds (downbeat = first beat of the bar) |
| `onsets`, `kicks` | every detected onset and the low-frequency (kick) ones |
| `picks` | the 3-5 hits to cut on: time, `hit_frame`, `cut_frame = hit_frame - lead`, kind (`drop`, `down`, `kick`, `onset`) |
| plot (`--png`) | waveform, onsets, beat grid, picks, with frame ticks |

## 🚀 Install

<p align="center"><img src="assets/terminal.gif" alt="python analysis/make_demo.py, beatsnap.py plan on the demo, pytest, with real output" width="88%"></p>

```sh
git clone https://github.com/Cray5TP/beatsnap
cd beatsnap
pip install numpy scipy pillow        # or: pip install .   (adds a `beatsnap` command)
python beatsnap.py plan song.wav --fps 30 --n 4 --lead 2 --json plan.json --png plan.png
```

`ffmpeg` must be on your PATH for anything that is not a 22.05 kHz 16-bit WAV (mp3, mp4, ...). WAVs in that format are read directly. To try it without any audio:

```sh
python analysis/make_demo.py                       # writes out/demo.wav, a synthetic drum loop
python beatsnap.py plan out/demo.wav --png out/plan.png
```

| Command | Use |
|---|---|
| `plan AUDIO` | analyse, pick hits, write JSON and plot. `--fps` `--t0` `--dur` `--n` `--lead` `--min-gap` `--bpm` `--bpm-min` `--bpm-max` `--prefer T1 T2 ...` |
| `check VIDEO --plan p.json` | re-measure picture changes and audio onsets in a rendered video and compare with the plan |
| `selftest` | synthetic click track, asserts BPM and offset |

From Python: `beatsnap.analyze(y, fps=30, n=4, lead=2)` on a mono float array at 22.05 kHz, or `beatsnap.plan(path)`.

## 📊 Results

Every number is from `python analysis/bench.py` (raw output in [analysis/results.json](analysis/results.json)). The audio is **synthetic**: drum loops generated in code ([analysis/synth.py](analysis/synth.py)) so the true BPM and every hit time are known. 14 tempos from 72.5 to 176 BPM x 2 seeds x 9 conditions = 252 tracks of 24 s (100.8 minutes). BPM counts as right within 2%. An onset counts as found within +-50 ms.

Conditions: clean 4-on-the-floor; half-time (kick on 1, snare on 3, the tempo-octave trap); hi-hats only; white noise at 20, 10 and 0 dB SNR; half-time at 10 dB; triplet swing; 10 ms timing jitter.

<table><tr>
<td width="50%"><img src="assets/fig1.png" alt="Fig. 1 BPM exact rate by true tempo"><br><sub><b>Fig. 1</b> BPM is right on all 18 tracks at every tempo from 94.3 BPM up. 72.5 BPM: 0 of 18. 83 BPM: 4 of 18. Every miss is 2x.</sub></td>
<td width="50%"><img src="assets/fig2.png" alt="Fig. 2 onset lateness and F1 by condition"><br><sub><b>Fig. 2</b> Onset F1 is 0.999 to 1.000 in all 9 conditions. Detected onsets are 5.6 to 8.6 ms later than the true ones (median).</sub></td>
</tr><tr>
<td><img src="assets/fig3.png" alt="Fig. 3 frame offset of picked hits"><br><sub><b>Fig. 3</b> Picked hits vs. the true onset frame at 30 fps: 854 on the same frame, 154 one frame late, none earlier or further off.</sub></td>
<td><img src="assets/fig4.png" alt="Fig. 4 runtime per audio minute"><br><sub><b>Fig. 4</b> 0.21 to 0.23 s of CPU per minute of audio on 1, 2 and 5 minute tracks (median of 3 to 5 runs).</sub></td>
</tr></table>

Machine: AMD64 Family 25 Model 97 (Windows 11), Python 3.12.8, numpy 2.4.6, scipy 1.18.1, run on 2026-12-14. Timing covers the analysis only, not decoding. Halving: no case in 252 was off by 0.5x.

**How to read the numbers:** "hits within 25 ms" and "onset F1" should be as close to all (1,008 / 1,008) and 1.000 as possible; lower means picks that land away from the real hit. For BPM, "right" means within 2% of the real tempo, so 220 / 252 is good but not perfect, and the 32 misses show the tool reporting double speed for slow songs (see Limits). For speed, lower seconds per minute of audio is better; 0.23 s means a 3-minute song is analysed in under a second. One frame at 30 fps is about 33 ms, so "one frame late" is a small, usually acceptable error.

## ⚙️ How it works

1. **Onsets.** STFT (1024 window, hop 128 at 22.05 kHz), spectral flux of the log magnitude, once over all bands and once below 150 Hz (kicks). Peaks above a moving average, with parabolic interpolation for sub-step timing.
2. **Tempo.** Candidates come from the autocorrelation of the onset envelope (FFT-based), each refined over +-3% in 0.05 BPM steps by how well kicks (beats) and all onsets (eighths) sit on the grid. A mild prior toward 120 BPM reduces 2x/0.5x confusion. The three best distinct tempos are reported, so you can override with `--bpm`.
3. **Phase and bars.** The phase is found on the eighth-note grid first, then the beat is told from the off-beat by kick strength. Downbeat = the one of 4 phases with the most onset energy.
4. **Picks.** Each onset is scored: strength x (kick, downbeat, on the eighth grid) plus the loudness jump in dB. The best `n` that are at least `--min-gap` seconds apart are kept. The biggest jump is tagged `drop`. With `--prefer`, it takes the best onset near each time you give it.
5. **Snap.** `hit_frame = round(t * fps)` (flash or hard clip on the same frame as the sound), `cut_frame = hit_frame - lead`.

## ⚠️ Limits

- **Synthetic audio only.** The numbers above are for clean synthetic drums, which are the easy case. I did not measure real music (vocals, pads, compression, tempo changes), so expect lower scores there. No real music clip is bundled because I only ship material whose license I can verify; bring your own audio.
- **Slow tempos get doubled.** At 72.5 and 83 BPM with eighth-note hats the result was 145 and 166 BPM in 32 of 36 cases. The default range is 70-180 BPM with a prior toward 120. Use `--bpm`, or check the `candidates` list.
- **Onsets come out about 6-9 ms late** (more with noise). Hence the 15% of hits that land one frame after the true frame at 30 fps. Use `--lead` to taste.
- Assumes a steady tempo and 4 beats to the bar. No tempo-change tracking.
- `check` (render verification, needs ffmpeg) has no automated test or benchmark here.
- The plot uses Pillow's built-in font.
- Alternatives: for real music with changing tempo, a trained model such as [Beat This!](https://github.com/CPJKU/beat_this) gives better beat tracking; `beatsnap` is for a small dependency footprint and for frame numbers.

## 📖 Words used here

- **Onset:** the moment a new sound starts, such as a drum hit.
- **Beat / downbeat / bar:** a beat is one steady pulse you tap your foot to. A bar is a group of beats (here 4), and the downbeat is the first beat of each bar.
- **BPM:** beats per minute, the tempo. 120 BPM is two beats per second.
- **Beat grid:** the evenly spaced beat times laid over the song.
- **Kick:** the low, deep drum (bass drum). Its hits are usually the best ones to cut on.
- **Frame / fps:** a video is a series of still pictures called frames. 30 fps means 30 per second, so one frame lasts about 33 ms.
- **ms (millisecond):** a thousandth of a second.
- **Hit frame / cut frame / lead:** the hit frame is the frame where the sound happens; the cut frame is where the picture changes, set `lead` frames earlier (2 by default in the examples) because a slightly early cut feels in sync.
- **Half-time / 2x error ("tempo octave"):** when a tool reports double or half of the real tempo, for example 166 instead of 83 BPM.
- **F1:** a score from 0 to 1 that is high only when a tool both finds the real hits and does not invent false ones. 1.000 is perfect.
- **SNR / dB:** how loud the music is compared with the noise. 20 dB is quiet noise, 0 dB means noise as loud as the music. dB is the unit for loudness.
- **Jitter / swing / hi-hat / snare:** jitter is small random timing mistakes; swing is a bouncy, uneven rhythm; hi-hat and snare are parts of a drum kit.
- **Synthetic audio:** sound made by code instead of recorded, so the correct answer is known for sure.
- **Ground truth:** the known right answer used to grade the tool.
- **STFT / spectral flux / autocorrelation:** ways to turn sound into numbers. STFT shows which pitches are present over time, spectral flux measures how fast that changes (a hit is a sudden change), and autocorrelation finds repeating patterns, which gives the tempo.
- **Hz / kHz:** pitch units. Low numbers are deep sounds; 150 Hz and below is where the kick lives. 22.05 kHz is how many sound samples are stored per second.
- **numpy / scipy / librosa / Pillow / ffmpeg:** numpy and scipy are Python maths libraries (the only things beatsnap needs); librosa is a larger music-analysis library; Pillow draws the picture; ffmpeg converts audio and video files such as mp3 and mp4.
- **WAV / JSON / CLI / PATH:** WAV is an uncompressed sound file; JSON is a plain text file of data that other programs can read; a CLI is a tool used by typing commands; PATH is the list of folders where the computer looks for programs.
- **Beat This!:** a trained AI model for beat tracking, mentioned as an alternative for real music.
- **MIT:** a licence that lets you use and change the code freely.

## ⭐ If this helped

Star the repo, and open an issue with the audio type where it failed.

## 📄 License

MIT
