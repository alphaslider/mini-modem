import math, signal, struct, sys

signal.signal(signal.SIGPIPE, signal.SIG_DFL)

baud = float(sys.argv[1]) if len(sys.argv) > 1 else 25.0
mark_hz = float(sys.argv[2]) if len(sys.argv) > 2 else 1600.0
space_hz = float(sys.argv[3]) if len(sys.argv) > 3 else 1200.0
rate = int(sys.argv[4]) if len(sys.argv) > 4 else 48000
text = sys.argv[5] if len(sys.argv) > 5 else "test"

data = text.encode("ascii", errors="replace")
spb = max(32, int(round(rate / baud)))
phase = 0.0
out = bytearray()

def tone(freq, count):
    global phase
    step = 2.0 * math.pi * freq / rate
    for _ in range(count):
        val = int(max(-32767, min(32767, math.sin(phase) * 24000)))
        out.extend(struct.pack("<h", val))
        phase = (phase + step) % (2.0 * math.pi)

tone(mark_hz, spb * 8)
for b in data:
    tone(space_hz, spb)
    for i in range(8):
        tone(mark_hz if ((b >> i) & 1) else space_hz, spb)
    tone(mark_hz, spb * 2)

try:
    sys.stdout.buffer.write(out)
    sys.stdout.buffer.flush()
except BrokenPipeError:
    pass
