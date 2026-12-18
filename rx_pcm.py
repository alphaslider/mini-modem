import math, signal, struct, sys

signal.signal(signal.SIGPIPE, signal.SIG_DFL)

baud = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
mark_hz = float(sys.argv[2]) if len(sys.argv) > 2 else 1600.0
space_hz = float(sys.argv[3]) if len(sys.argv) > 3 else 1200.0
rate = int(sys.argv[4]) if len(sys.argv) > 4 else 48000

spb = max(16, int(round(rate / baud)))
win = max(16, spb // 2)
step = max(1, min(32, spb // 32))

def goertzel_coeff(n, freq):
    k = int(0.5 + (n * freq) / rate)
    return 2.0 * math.cos(2.0 * math.pi * k / n)

c_mark = goertzel_coeff(win, mark_hz)
c_space = goertzel_coeff(win, space_hz)

def energy(buf, coeff):
    n = len(buf)
    if n == 0:
        return 0.0
    s1 = s2 = 0.0
    for x in buf:
        s0 = x + coeff * s1 - s2
        s2, s1 = s1, s0
    return (s1 * s1 + s2 * s2 - coeff * s1 * s2) / (n * n)

ring = []
pending = []
state = "WAIT_MARK"
samples_to_next = 0
bits = []

while True:
    try:
        chunk = sys.stdin.buffer.read(4096)
        if not chunk:
            break
        usable = (len(chunk) // 2) * 2
        for item in struct.iter_unpack("<h", chunk[:usable]):
            s = item[0]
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

            em = energy(ring, c_mark)
            es = energy(ring, c_space)
            total = em + es
            strong = total > 0.0008 and max(em, es) > 1.35 * max(min(em, es), 1e-9)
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
