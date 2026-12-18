# mini-modem
vibe slop python app. transmit and receieve variable baud rate beeps with webcam mic
# Acoustic FSK Modem (`fsk.py` / `tx_pcm.py` / `rx_pcm.py`)

A zero-dependency Python acoustic Frequency-Shift Keying (FSK) transmitter and real-time decoder built for low-baud audio links—including speaker-to-microphone capture, MP3 recorders, and ChromeOS / Crostini Linux (`parec` + `paplay`) pipelines.

Defaults are tuned for **15 baud** (`1600 Hz` mark, `1200 Hz` space, `48000 Hz` mono `s16le` PCM) with low-latency stepping so live decoding stays responsive without heavy CPU load.

## Files

* **`fsk.py`** — Unified CLI with `tx` and `rx` subcommands and flags for baud rate, frequencies, sample rate, audio device, latency, Goertzel thresholds, and WAV export/playback.
* **`tx_pcm.py`** — Encodes ASCII text into framed 8N1 FSK tones (mark/space sine waves with start/stop bits) as raw `s16le` PCM on `stdout`.
* **`rx_pcm.py`** — Decodes raw `s16le` PCM from `stdin` using fixed-step Goertzel tone detection, start-bit edge synchronization, and bit-center sampling.

## Quick Start

### 1. Start Live Webcam-Mic Decoder

```bash
python3 -u ~/fm/fsk.py rx
