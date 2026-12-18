Acoustic FSK Modem (fsk.py, tx_pcm.py, rx_pcm.py)

A zero-dependency Python acoustic Frequency-Shift Keying (FSK) transmitter and real-time decoder built for low-baud audio links, MP3 recorders, and webcam microphone capture on Linux and ChromeOS (Crostini).

Default settings target 15 baud with 1600 Hz (Mark / 1) and 1200 Hz (Space / 0) at 48000 Hz mono 16-bit little-endian (s16le) PCM.

Repository Files

Put only the source code, documentation, and ignore rules into your GitHub repository—keep temporary .wav/.mp3 recordings and __pycache__/ out of version control:

fsk.py — Unified CLI combining tx and rx subcommands, flags (--baud, --mark, --space, --rate, --device, --latency, --thresh, --ratio, --wav, --out, --play), WAV export/playback, and live parec capture.

tx_pcm.py — Standalone FSK transmitter that writes raw s16le PCM tones to stdout.

rx_pcm.py — Standalone low-latency Goertzel FSK decoder that reads raw s16le PCM from stdin.

README.md — Full documentation, examples, Linux microphone discovery notes, and lessons learned.

.gitignore — Ignores __pycache__/, *.py[cod], *.wav, *.mp3, and editor temp files.

Finding the Webcam Microphone in Linux

fsk.py includes a default --device (alsa_input.pci-0000_00_08.0.stereo-fallback) so you can run rx quickly on your setup, while still allowing you to pass any PulseAudio or PipeWire source via --device. rx_pcm.py takes no device argument because it reads raw PCM directly from stdin.

1. List Available PulseAudio / PipeWire Sources

pactl list short sources


Look for your webcam, USB, or onboard input source (for example alsa_input.pci-0000_00_08.0.stereo-fallback).

2. Verify Audio Capture With parec

Test that the selected source streams raw mono 48000 Hz s16le audio cleanly:

parec -d "alsa_input.pci-0000_00_08.0.stereo-fallback" --raw --format=s16le --rate=48000 --channels=1 --latency-msec=20 | head -c 96000 | wc -c


Quick Start & CLI Examples

1. Start the Live Webcam-Mic Decoder

Run Python unbuffered (-u) so decoded ASCII characters appear immediately as audio arrives:

python3 -u ~/fm/fsk.py rx


2. Play Beeps From the Terminal

Play 15-baud FSK tones directly out of your speaker/audio output:

python3 ~/fm/fsk.py tx "hello 123"


3. Export a WAV File for an MP3 Recorder or Replay

Write a .wav file so you can record it onto an MP3 recorder or replay it on demand (and optionally play it out loud):

python3 ~/fm/fsk.py tx "hello 123" --out ~/fm/msg15.wav --play


4. Decode a Saved WAV File Directly

Test decoding against a .wav file without using the microphone:

python3 ~/fm/fsk.py rx --wav ~/fm/msg15.wav


5. Custom Baud Rate, Frequencies, and Sensitivity Flags

python3 ~/fm/fsk.py tx "custom test" --baud 15 --mark 1600 --space 1200 --rate 48000
python3 -u ~/fm/fsk.py rx --thresh 0.0008 --ratio 1.35 --latency 20


6. Direct Pipelines Using tx_pcm.py and rx_pcm.py

# Transmit raw PCM to PulseAudio playback
python3 ~/fm/tx_pcm.py 15 1600 1200 48000 "hello 123" | paplay --raw --format=s16le --rate=48000 --channels=1

# Capture low-latency mic audio and decode
parec -d "alsa_input.pci-0000_00_08.0.stereo-fallback" --raw --format=s16le --rate=48000 --channels=1 --latency-msec=20 2>/dev/null | python3 -u ~/fm/rx_pcm.py 15 1600 1200 48000


What We Built, Debugged, and Learned

Acoustic MP3 Recorder + Webcam Mic Path

Weak acoustic signal energy: Speaker-to-webcam-mic capture and MP3 recording attenuate tone amplitude compared to direct digital playback. A strict energy gate (total > 0.02) rejected real acoustic signals; lowering --thresh to 0.0008 and requiring a mark/space dominance --ratio of 1.35 let weak tones through while filtering out low-level noise.

Playback distance and volume: Holding the MP3 recorder speaker a few inches from the webcam mic at moderate volume—without clipping—produced reliable character decoding.

Eliminating Decoding Lag

Per-sample Goertzel overhead: Running two Goertzel evaluations on every sample at 48000 Hz created heavy CPU load and noticeable output lag.

Fixed-step processing and low-latency capture: Stepping Goertzel evaluation every 32 samples (~0.67 ms at 48000 Hz), adding --latency-msec=20 to parec, and running python3 -u made decoding real-time.

Python & Shell Pitfalls Solved

Paste corruption (SyntaxError and IndentationError): Stray pasted characters or broken indentation caused SyntaxError and IndentationError. Writing files via heredocs (cat << 'EOF') or base64 -d and validating with python3 -m py_compile prevented corrupted writes.

Tuple unpacking (TypeError and NameError): struct.iter_unpack("<h", ...) yields 1-element tuples (sample,). Dividing a tuple by 32768.0 triggered TypeError: unsupported operand type(s) for /: 'tuple' and 'float', and partial string replacements left mismatched variable names (NameError). Unpacking each sample cleanly (s = item[0]) fixed it reliably.

Broken pipes (BrokenPipeError): Ignoring SIGPIPE and catching BrokenPipeError prevented noisy tracebacks when downstream pipeline commands exited early.
