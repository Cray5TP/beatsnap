<p align="center"><img src="assets/hero.ko.png" alt="beatsnap: 비트보다 2프레임 앞에서 컷, 프레임 단위로 정확하게. 고른 히트 1008개 중 1008개가 실제 드럼 온셋과 25 ms 안" width="100%"></p>

<p align="center">
  <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="MIT">
  <img src="https://img.shields.io/badge/python-3.9%2B-3776ab?style=flat-square" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/deps-numpy%20%2B%20scipy%20only-00a888?style=flat-square" alt="numpy + scipy only">
  <img src="https://img.shields.io/badge/tests-26%20passing-00a888?style=flat-square" alt="26 tests passing">
  <img src="https://img.shields.io/badge/measured-synthetic%20audio-e76624?style=flat-square" alt="합성 음원으로 측정">
</p>

<h1 align="center">🎬 고른 히트 1,008개 중 1,008개가<br>실제 드럼 소리와 25 ms 안에 맞았어요.</h1>

<h3 align="center">beatsnap은 numpy와 scipy만으로 온셋·BPM·박 격자를 찾고, 컷으로 살릴 만한 3~5개 히트를 골라 컷 프레임을 거기에 맞춰 줘요.<br>정답을 아는 합성 드럼 252곡으로 쟀어요. 느낌이 아니라 숫자예요.</h3>

<br>

<table align="center"><tr>
<td align="center" width="33%"><h2>🎯 1,008 / 1,008</h2><b>고른 히트가 실제 온셋과 25 ms 안</b><br><sub>30 fps에서 854개는 정확히 같은 프레임, 나머지 154개는 한 프레임 늦음</sub></td>
<td align="center" width="33%"><h2>🎼 220 / 252</h2><b>BPM이 맞은 곡 (오차 2% 이내)</b><br><sub>틀린 32곡은 전부 2배 오류, 전부 83 BPM 이하</sub></td>
<td align="center" width="33%"><h2>⚡ 0.23 s</h2><b>음원 1분당</b><br><sub>실시간의 약 260배, 1~5분 곡에서 거의 같아요</sub></td>
</tr></table>

<p align="center"><a href="README.md#-install">🚀 설치</a> · <a href="#-결과">📊 결과</a> · <a href="#%EF%B8%8F-동작-방식">⚙️ 동작 방식</a> · <a href="#%EF%B8%8F-한계">⚠️ 한계</a> · <a href="README.md">🇺🇸 English</a></p>

<p align="center"><img src="assets/results.ko.png" alt="합성 음원 9가지 조건의 BPM 결과와 온셋 F1" width="100%"></p>

<p align="center"><img src="assets/flow.gif" alt="온셋이 나타나고, 박 격자가 깔리고, 히트 4개를 고르고, 컷이 히트보다 2프레임 앞에 놓이고, JSON이 나와요" width="88%"></p>

## 🌱 처음이라면

영상을 음악에 맞춰 편집할 때는 드럼이 "쿵" 하는 순간에 화면이 바뀌어야 자연스러워요. 귀로 그 순간을 찾고 프레임을 세는 건 오래 걸려요. beatsnap은 노래 파일을 듣고, 센 드럼 소리와 빠르기를 찾아서 "이 프레임에서 자르세요"라고 알려 줘요. 음악에 맞춰 쇼츠나 릴스를 자르는 분께 맞아요. 맨 위의 "1,008 / 1,008"은 시험 곡에서 도구가 고른 소리가 전부 진짜 드럼 소리와 1000분의 25초 안에 있었다는 뜻이고, 이는 프레임 하나 길이쯤이에요. 다만 시험 곡은 컴퓨터로 만든 드럼 루프라서, 실제 음악에서는 점수가 더 낮을 수 있어요.

## 전후 비교

<p align="center"><img src="assets/before-after.ko.png" alt="Before and after" width="100%"></p>

왼쪽은 가상의 16초 드럼 루프를 그냥 파형으로 본 모습, 오른쪽은 같은 소리에 `beatsnap plan`을 돌린 실제 그림과 글(BPM, 타격 지점, 고른 컷 위치)이에요. `python analysis/before_after.py`로 다시 만들 수 있어요.

## 🤔 왜 만들었나요

릴스나 쇼츠를 음악에 맞춰 자를 때 모든 컷을 박에 맞출 필요는 없어요. 큰 히트 3~5개만 프레임 단위로 맞추고, 화면 전환은 소리보다 **1~3프레임 앞**에 두는 게 편집 관례예요(조금 일찍 오는 컷은 맞게 느껴지고, 늦으면 어긋나 보여요). 귀로 하면 느려요. `librosa`가 박을 찾아 주지만 설치가 더 무겁고, 히트를 골라 주거나 프레임 번호를 주지는 않아요.

`beatsnap`은 파일 하나예요. numpy와 scipy만 쓰고, 편집기에 넣을 프레임 번호를 줘요.

| 출력 | 내용 |
|---|---|
| `tempo` | BPM, 격자 오프셋, 신뢰도, 대안 템포 최대 3개 |
| `beats`, `downbeats` | 초 단위 박 격자 (downbeat = 마디 첫 박) |
| `onsets`, `kicks` | 찾은 모든 온셋과 저음(킥) 온셋 |
| `picks` | 컷으로 쓸 3~5개 히트: 시각, `hit_frame`, `cut_frame = hit_frame - lead`, 종류(`drop`, `down`, `kick`, `onset`) |
| 그림 (`--png`) | 파형, 온셋, 박 격자, 고른 히트, 프레임 눈금 |

## 🚀 설치

<p align="center"><img src="assets/terminal.gif" alt="make_demo.py, beatsnap.py plan, pytest를 실제로 돌린 출력" width="88%"></p>

```sh
git clone https://github.com/Cray5TP/beatsnap
cd beatsnap
pip install numpy scipy pillow        # 또는: pip install .   (`beatsnap` 명령이 생겨요)
python beatsnap.py plan song.wav --fps 30 --n 4 --lead 2 --json plan.json --png plan.png
```

22.05 kHz 16비트 WAV가 아닌 파일(mp3, mp4 등)은 `ffmpeg`가 PATH에 있어야 해요. 그 형식의 WAV는 바로 읽어요. 음원 없이 시험해 보려면:

```sh
python analysis/make_demo.py                       # out/demo.wav (합성 드럼 루프) 생성
python beatsnap.py plan out/demo.wav --png out/plan.png
```

| 명령 | 용도 |
|---|---|
| `plan AUDIO` | 분석하고 히트를 골라 JSON과 그림을 써요. `--fps` `--t0` `--dur` `--n` `--lead` `--min-gap` `--bpm` `--bpm-min` `--bpm-max` `--prefer T1 T2 ...` |
| `check VIDEO --plan p.json` | 렌더한 영상에서 화면 변화와 소리 온셋을 다시 재서 계획과 비교해요 |
| `selftest` | 합성 클릭 트랙으로 BPM과 오프셋을 확인해요 |

파이썬에서는 22.05 kHz 모노 float 배열에 `beatsnap.analyze(y, fps=30, n=4, lead=2)`, 또는 `beatsnap.plan(path)`를 써요.

## 📊 결과

모든 숫자는 `python analysis/bench.py`에서 나왔어요(원본은 [analysis/results.json](analysis/results.json)). 음원은 **합성**이에요. 코드로 만든 드럼 루프([analysis/synth.py](analysis/synth.py))라서 정답 BPM과 모든 히트 시각을 알아요. 72.5~176 BPM 14개 템포 x 시드 2 x 조건 9 = 24초짜리 252곡(100.8분)이에요. BPM은 2% 이내면 맞은 걸로, 온셋은 +-50 ms 안이면 찾은 걸로 셌어요.

조건: 깨끗한 4분 킥, 하프타임(킥 1박·스네어 3박, 템포 옥타브 함정), 하이햇만, 백색 잡음 SNR 20·10·0 dB, 10 dB 하프타임, 트리플릿 스윙, 10 ms 타이밍 흔들림.

<table><tr>
<td width="50%"><img src="assets/fig1.ko.png" alt="Fig. 1 실제 템포별 BPM 정답률"><br><sub><b>Fig. 1</b> 94.3 BPM 이상은 모든 템포에서 18곡 전부 맞았어요. 72.5 BPM은 0/18, 83 BPM은 4/18. 틀린 건 전부 2배예요.</sub></td>
<td width="50%"><img src="assets/fig2.ko.png" alt="Fig. 2 조건별 온셋 지연과 F1"><br><sub><b>Fig. 2</b> 9개 조건 모두 온셋 F1이 0.999~1.000이에요. 찾은 온셋은 실제보다 (중앙값) 5.6~8.6 ms 늦어요.</sub></td>
</tr><tr>
<td><img src="assets/fig3.ko.png" alt="Fig. 3 고른 히트의 프레임 차이"><br><sub><b>Fig. 3</b> 30 fps에서 실제 온셋 프레임과 비교: 854개 같은 프레임, 154개 한 프레임 늦음, 더 이르거나 더 어긋난 건 없어요.</sub></td>
<td><img src="assets/fig4.ko.png" alt="Fig. 4 음원 1분당 실행 시간"><br><sub><b>Fig. 4</b> 1·2·5분 곡에서 음원 1분당 CPU 0.21~0.23초예요 (3~5회 중앙값).</sub></td>
</tr></table>

환경: AMD64 Family 25 Model 97 (Windows 11), Python 3.12.8, numpy 2.4.6, scipy 1.18.1, 2026-12-14 실행. 시간은 분석만 잰 값이고 디코딩은 빠져 있어요. 252곡 중 0.5배로 틀린 경우는 없었어요.

**숫자 읽는 법:** "25 ms 안의 히트"와 "온셋 F1"은 전부(1,008 / 1,008), 1.000에 가까울수록 좋아요. 낮으면 고른 소리가 진짜 소리에서 벗어난다는 뜻이에요. BPM은 진짜 빠르기의 2% 안이면 "맞음"이라서 220 / 252는 좋지만 완벽하진 않아요. 틀린 32개는 느린 곡을 두 배 빠르게 읽은 경우예요(한계 참고). 속도는 오디오 1분당 초가 낮을수록 좋아요. 0.23초면 3분짜리 곡도 1초 안에 분석해요. 30 fps에서 프레임 하나는 약 33 ms라서 "한 프레임 늦음"은 작은 오차이고 보통 괜찮아요.

## ⚙️ 동작 방식

1. **온셋.** STFT(창 1024, hop 128, 22.05 kHz)에서 로그 크기의 스펙트럼 플럭스를 전 대역과 150 Hz 아래(킥) 두 번 구해요. 이동 평균 위의 봉우리를 잡고 포물선 보간으로 한 칸보다 세밀한 시각을 얻어요.
2. **템포.** 온셋 포락선의 자기상관(FFT 계산)에서 후보를 뽑고, 후보마다 +-3%를 0.05 BPM 간격으로 다듬어요. 킥(박)과 전체 온셋(8분)이 격자에 붙는 정도로 점수를 매기고, 120 BPM 쪽을 약하게 선호해 2배·절반 혼동을 줄여요. 서로 다른 상위 3개 템포를 같이 알려 주니 `--bpm`으로 직접 정할 수 있어요.
3. **위상과 마디.** 8분 격자에서 위상을 먼저 잡고, 킥 세기로 박과 뒷박을 가려요. 마디 첫 박은 4가지 위상 중 온셋 에너지가 가장 큰 것이에요.
4. **히트 고르기.** 온셋마다 세기 x (킥, 마디 첫 박, 8분 격자 위) + 음량 변화(dB)로 점수를 매겨요. 서로 `--min-gap`초 이상 떨어진 상위 `n`개를 남기고, 가장 크게 뛴 곳은 `drop`으로 표시해요. `--prefer`를 주면 준 시각 근처에서 가장 좋은 온셋을 골라요.
5. **스냅.** `hit_frame = round(t * fps)`(플래시·하드 클립은 소리와 같은 프레임), `cut_frame = hit_frame - lead`예요.

## ⚠️ 한계

- **합성 음원만 재 봤어요.** 위 숫자는 깨끗한 합성 드럼, 즉 쉬운 경우예요. 보컬·패드·압축·템포 변화가 있는 실제 음악은 재지 않았으니 점수가 더 낮을 거예요. 라이선스를 확인할 수 있는 자료만 넣기 때문에 실제 음악 클립은 넣지 않았어요. 직접 가진 음원을 써 보세요.
- **느린 템포는 2배로 나와요.** 72.5·83 BPM에 8분 하이햇이 있으면 36곡 중 32곡이 145·166 BPM으로 나왔어요. 기본 범위는 70~180 BPM이고 120 쪽을 선호해요. `--bpm`을 쓰거나 `candidates` 목록을 확인하세요.
- **온셋이 약 6~9 ms 늦게 나와요**(잡음이 많을수록 더). 그래서 30 fps에서 15%의 히트가 실제 프레임보다 한 프레임 뒤에 놓여요. `--lead`로 조절하세요.
- 일정한 템포와 4/4박을 가정해요. 템포 변화는 따라가지 않아요.
- `check`(렌더 검증, ffmpeg 필요)는 여기서 자동 테스트나 벤치를 하지 않았어요.
- 그림은 Pillow 기본 글꼴을 써요.
- 대안: 템포가 바뀌는 실제 음악에는 [Beat This!](https://github.com/CPJKU/beat_this) 같은 학습 모델이 박 추적이 더 좋아요. `beatsnap`은 의존성이 작고 프레임 번호를 주는 게 장점이에요.

## 📖 용어 풀이

- **온셋(onset):** 드럼을 치는 것처럼 새 소리가 시작되는 순간이에요.
- **박 / 첫 박 / 마디:** 박은 발로 맞추는 일정한 박자 하나예요. 마디는 박 묶음(여기서는 4박)이고, 첫 박(downbeat)은 마디의 첫 번째 박이에요.
- **BPM:** 1분에 몇 박인지, 곧 빠르기예요. 120 BPM이면 1초에 2박이에요.
- **박 격자(beat grid):** 곡 위에 깐, 같은 간격의 박 시각들이에요.
- **킥(kick):** 낮고 깊은 큰북 소리예요. 이 소리가 컷하기 가장 좋은 때가 많아요.
- **프레임 / fps:** 영상은 프레임이라는 정지 그림이 이어진 거예요. 30 fps는 1초에 30장이라 프레임 하나가 약 33 ms예요.
- **ms(밀리초):** 1초의 1000분의 1이에요.
- **히트 프레임 / 컷 프레임 / lead:** 히트 프레임은 소리가 나는 프레임이고, 컷 프레임은 화면이 바뀌는 프레임이에요. 조금 일찍 자르면 맞게 느껴져서 `lead` 프레임만큼 앞에 둬요(예시에서는 2).
- **반속 / 2배 오류(템포 옥타브):** 진짜 빠르기의 두 배나 절반으로 읽는 실수예요. 예를 들어 83 BPM인데 166으로 읽어요.
- **F1:** 0~1 점수로, 진짜 소리를 찾으면서 가짜를 지어내지도 않을 때만 높아요. 1.000이 완벽이에요.
- **SNR / dB:** 음악이 잡음보다 얼마나 큰지를 나타내요. 20 dB는 잡음이 작은 상태이고 0 dB는 잡음이 음악만큼 큰 상태예요. dB는 소리 크기 단위예요.
- **지터 / 스윙 / 하이햇 / 스네어:** 지터는 박자가 조금씩 어긋나는 것이고, 스윙은 통통 튀는 불균일한 리듬이에요. 하이햇과 스네어는 드럼 세트의 부분이에요.
- **합성 음원:** 녹음이 아니라 코드로 만든 소리예요. 그래서 정답을 확실히 알아요.
- **정답(ground truth):** 도구를 채점하려고 쓰는, 확실히 아는 올바른 값이에요.
- **STFT / 스펙트럴 플럭스 / 자기상관:** 소리를 숫자로 바꾸는 방법이에요. STFT는 시간에 따라 어떤 높이의 소리가 있는지 보여 주고, 스펙트럴 플럭스는 그게 얼마나 빨리 변하는지 재요(타격은 갑작스런 변화예요). 자기상관은 반복되는 무늬를 찾아서 빠르기를 알려 줘요.
- **Hz / kHz:** 소리 높이 단위예요. 숫자가 작을수록 낮은 소리이고, 킥은 150 Hz 아래에 있어요. 22.05 kHz는 1초에 소리를 몇 번 저장하는지를 뜻해요.
- **numpy / scipy / librosa / Pillow / ffmpeg:** numpy·scipy는 파이썬 수학 라이브러리로 beatsnap이 필요로 하는 전부예요. librosa는 더 큰 음악 분석 라이브러리, Pillow는 그림을 그리는 라이브러리, ffmpeg는 mp3·mp4 같은 소리·영상 파일을 바꿔 줘요.
- **WAV / JSON / CLI / PATH:** WAV는 압축하지 않은 소리 파일, JSON은 다른 프로그램이 읽을 수 있는 글자 데이터 파일, CLI는 명령을 쳐서 쓰는 도구, PATH는 컴퓨터가 프로그램을 찾는 폴더 목록이에요.
- **Beat This!:** 박 추적용으로 학습한 AI 모델로, 실제 음악에 쓸 대안으로 적어 뒀어요.
- **MIT:** 코드를 자유롭게 쓰고 고쳐도 된다는 라이선스예요.

## ⭐ 도움이 됐다면

저장소에 별을 눌러 주세요. 잘 안 된 음원 종류는 이슈로 알려 주세요.

## 📄 라이선스

MIT
