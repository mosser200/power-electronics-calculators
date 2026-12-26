"""Run ngspice in batch mode and read its binary raw file."""
import os, re, shutil, subprocess, tempfile
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CIRCUITS = ROOT / "circuits"
EXE = os.environ.get("NGSPICE") or shutil.which("ngspice") or shutil.which("ngspice_con")


def _read_raw(path):
    b = Path(path).read_bytes()
    plots, pos = [], 0
    while True:
        i = b.find(b"Binary:\n", pos)
        if i < 0:
            return plots
        head = b[pos:i].decode("utf-8", "replace")
        nv = int(re.search(r"No\. Variables:\s*(\d+)", head).group(1))
        npt = int(re.search(r"No\. Points:\s*(\d+)", head).group(1))
        cx = "complex" in re.search(r"Flags:(.*)", head).group(1)
        names = [l.split()[1].lower() for l in head.split("Variables:\n")[1].splitlines()[:nv]]
        n = nv * npt * (2 if cx else 1)
        a = np.frombuffer(b, dtype="<f8", count=n, offset=i + 8)
        pos = i + 8 + 8 * n
        if cx:
            a = a[0::2] + 1j * a[1::2]
        a = a.reshape(npt, nv)
        plots.append({k: a[:, j] for j, k in enumerate(names)})


def run(name, netlist, keep=True, timeout=300):
    """Write circuits/<name>.cir, simulate it, return the last plot as {vector: array}."""
    if not EXE:
        raise SystemExit("ngspice not found. Install it or set the NGSPICE variable.")
    path = CIRCUITS / f"{name}.cir"
    with tempfile.TemporaryDirectory() as tmp:
        if not keep:
            path = Path(tmp) / "run.cir"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(netlist.strip() + "\n", encoding="utf-8")
        raw = os.path.join(tmp, "o.raw")
        r = subprocess.run([EXE, "-b", "-r", raw, str(path)], capture_output=True, text=True, timeout=timeout)
        plots = _read_raw(raw) if os.path.exists(raw) else []
        if not plots or not len(next(iter(plots[-1].values()))):
            raise RuntimeError(f"{name}: ngspice failed\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
        d = plots[-1]
        if "aborted" in (r.stdout + r.stderr).lower() or "timestep too small" in (r.stdout + r.stderr).lower():
            raise RuntimeError(f"{name}: run aborted\n{r.stderr[-800:]}")
        return d


def window(d, t0, t1):
    """Cut every vector to [t0, t1], with interpolated end points."""
    t = d["time"]
    m = (t > t0) & (t < t1)
    tt = np.concatenate(([t0], t[m], [t1]))
    return {k: (tt if k == "time" else np.interp(tt, t, v)) for k, v in d.items()}


def mean(t, y):
    return np.trapezoid(y, t) / (t[-1] - t[0])


def rms(t, y):
    # exact for a piecewise linear waveform
    a, b, h = y[:-1], y[1:], np.diff(t)
    return float(np.sqrt(np.sum(h * (a * a + a * b + b * b) / 3) / (t[-1] - t[0])))


def rms_ac(t, y):
    return rms(t, y - mean(t, y))


def pp(y):
    return float(np.max(y) - np.min(y))


def harmonic(t, y, f):
    """Complex amplitude (peak) of the component at f, exact for a piecewise linear waveform."""
    w = 2 * np.pi * f
    a, b, ya, yb = t[:-1], t[1:], y[:-1], y[1:]
    h = b - a
    ok = h > 0
    a, b, ya, yb, h = a[ok], b[ok], ya[ok], yb[ok], h[ok]
    s = (yb - ya) / h
    ea, eb = np.exp(-1j * w * a), np.exp(-1j * w * b)
    integ = (ya * ea - yb * eb) / (1j * w) + s * (eb - ea) / w**2
    return 2 * np.sum(integ) / (t[-1] - t[0])


def tone(t, y, f):
    """Amplitude at f of a finely sampled waveform, Hann window: insensitive to a slow drift."""
    x = (t - t[0]) / (t[-1] - t[0])
    w = 1 - np.cos(2 * np.pi * x)
    return 2 * abs(np.trapezoid((y - np.mean(y)) * w * np.exp(-2j * np.pi * f * t), t)) / (t[-1] - t[0])
