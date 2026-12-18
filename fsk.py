#!/usr/bin/env python3
import argparse, math, os, signal, struct, subprocess, sys, wave

signal.signal(signal.SIGPIPE, signal.SIG_DFL)

DEFAULT_DEV = "alsa_input.pci-0000_00_08.0.stereo-fallback"
HERE = os.path.dirname(os.path.abspath(__file__))


def add_common_flags(p):
    p.add_argument("--baud", type=float, default=15.0, help="Baud rate (default: 15)")
    p.add_argument("--mark", type=float, default=1600.0, help="Mark freq in Hz (default: 1600)")
    p.add_argument("--space", type=float, default=1200.0, help="Space freq in Hz (default: 1200)")
    p.add_argument("--rate", type=int, default=48000, help="Sample rate in Hz (default: 48000)")


def generate_pcm(text, baud, mark_hz, space_hz, rate):
    tx_script = os.path.join(HERE, "tx_pcm.py")
    if os.path.exists(tx_script):
        return subprocess.check_output([
            sys.executable, tx_script, str(baud), str(mark_hz), str(space_hz), str(rate), text
        ])

    # Fallback 8N1 FSK generator if tx_pcm.py is not present
    spb = max(16, int(round(rate / baud)))
    out = bytearray()
    phase = 0.0

    def emit_bit(bit_val):
        nonlocal phase
        freq = mark_hz if bit_val else space_hz
        step = 2.0 * math.pi * freq / rate
        for _ in range(spb):
            sample = int(max(-32767, min(32767, math.sin(phase) * 24000)))
            out.extend(struct.pack("<h", sample))
            phase += step
            if phase >= 2.0 * math.pi:
                phase -= 2.0 * math.pi

    for _ in range(4):
        emit_bit(1)

    for ch in text.encode("ascii", errors="replace"):
        emit_bit(0)  # start bit
        for i in range(8):
            emit_bit((ch >> i) & 1)
        emit_bit(1)  # stop bit

    for _ in range(4):
        emit_bit(1)

    return bytes(out)


def cmd_tx(args):
    pcm = generate_pcm(args.text, args.baud, args.mark, args.space, args.rate)
    if args.out:
        with wave.open(args.out, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(args.rate)
            wf.writeframes(pcm)
        print(f"Wrote {args.out} ({len(pcm)} bytes)")
        if not args.play:
            return

    cmd = [
        "paplay", "--raw", "--format=s16le",
        f"--rate={args.rate}", "--channels=1"
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        proc.stdin.write(pcm)
        proc.stdin.close()
        proc.wait()
    except BrokenPipeError:
        pass


def goertzel_coeff(n, freq, rate):
    k = int(0.5 + (n * freq) / rate)
    return 2.0 * math.cos(2.0 * math.pi * k / n)


def goertzel_energy(buf, coeff):
    n = len(buf)
    if n == 0:
        return 0.0
    s1 = s2 = 0.0
    for x in buf:
        s0 = x + coeff * s1 - s2
        s2, s1 = s1, s0
    return (s1 * s1 + s2 * s2 - coeff * s1 * s2) / (n * n)


def decode_stream(stream, baud, mark_hz, space_hz, rate, thresh, ratio):
    spb = max(16, int(round(rate / baud)))
    win = max(16, spb // 2)
    step = max(1, min(32, spb // 32))

    c_mark = goertzel_coeff(win, mark_hz, rate)
    c_space = goertzel_coeff(win, space_hz, rate)

    ring = []
    pending = []
    state = "WAIT_MARK"
    samples_to_next = 0
    bits = []

    while True:
        try:
            chunk = stream.read(4096)
            if not chunk:
                break
            usable = (len(chunk) // 2) * 2
            for (s,) in struct.iter_unpack("<h", chunk[:usable]):
                pending.append(s / 32768.0)
                if len(pending) < step:
                    continue

                ring.extend(pending)
                consumed = len(pending)
                pending.clear()
                if len(ring) > win:
                    del ring[:len(ring) - win]
                if len(ring) < win:
                    continue

                em = goertzel_energy(ring, c_mark)
                es = goertzel_energy(ring, c_space)
                total = em + es
                strong = total > thresh and max(em, es) > ratio * max(min(em, es), 1e-9)
                bit = 1 if em >= es else 0

                if state == "WAIT_MARK":
                    if strong and bit == 1:
                        state = "IDLE"
                elif state == "IDLE":
                    if strong and bit == 0:
                        state = "BITS"
                        bits = []
                        samples_to_next = spb + (spb // 2)
                else:
                    samples_to_next -= consumed
                    if samples_to_next <= 0:
                        bits.append(bit)
                        samples_to_next += spb
                        if len(bits) == 9:
                            val = sum(bits[i] << i for i in range(8))
                            if bits[8] == 1 and (val == 10 or 32 <= val <= 126):
                                sys.stdout.write(chr(val))
                                sys.stdout.flush()
                            state = "WAIT_MARK"
        except (BrokenPipeError, KeyboardInterrupt):
            break

    sys.stdout.write("\n")
    sys.stdout.flush()


def cmd_rx(args):
    if args.wav:
        with wave.open(args.wav, "rb") as wf:
            pcm = wf.readframes(wf.getnframes())
        import io
        decode_stream(io.BytesIO(pcm), args.baud, args.mark, args.space, args.rate, args.thresh, args.ratio)
        return

    parec_cmd = [
        "parec", "-d", args.device,
        "--raw", "--format=s16le",
        f"--rate={args.rate}", "--channels=1",
        f"--latency-msec={args.latency}"
    ]
    proc = subprocess.Popen(parec_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        decode_stream(proc.stdout, args.baud, args.mark, args.space, args.rate, args.thresh, args.ratio)
    finally:
        proc.terminate()
        proc.wait()


def main():
    parser = argparse.ArgumentParser(prog="fsk.py", description="15-baud FSK TX/RX helper")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_tx = sub.add_parser("tx", help="Play FSK tones or save a WAV")
    add_common_flags(p_tx)
    p_tx.add_argument("text", help="Message text to transmit")
    p_tx.add_argument("--out", help="Save to WAV path")
    p_tx.add_argument("--play", action="store_true", help="Also play out loud when using --out")
    p_tx.set_defaults(func=cmd_tx)

    p_rx = sub.add_parser("rx", help="Listen on mic or decode a WAV")
    add_common_flags(p_rx)
    p_rx.add_argument("--device", default=DEFAULT_DEV, help="PulseAudio/PipeWire source")
    p_rx.add_argument("--latency", type=int, default=20, help="parec latency in ms (default: 20)")
    p_rx.add_argument("--thresh", type=float, default=0.0008, help="Energy threshold (default: 0.0008)")
    p_rx.add_argument("--ratio", type=float, default=1.35, help="Mark/space ratio (default: 1.35)")
    p_rx.add_argument("--wav", help="Decode directly from a WAV file instead of live mic")
    p_rx.set_defaults(func=cmd_rx)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
