"""Three-phase LCL grid filter. Port of the calculator's own code (closed-form PWM edges, exact Fourier series)."""
import math
import numpy as np

TAU = 2 * math.pi
SH = [0, -TAU / 3, TAU / 3]


def limit(h):
    if h in (2, 4, 6):
        return {2: 1, 4: 2, 6: 3}[h]
    return 4 if h < 11 else 2 if h < 17 else 1.5 if h < 23 else 0.6 if h < 35 else 0.3


def edges(m, phi, mf, mod, upd, td, fg):
    """Start and end of the high state of each leg, one pair per carrier period, in fractions of the grid period."""
    Tc, tdn, out = 1 / mf, td * 1e-6 * fg, []

    def ref(t):
        r = np.array([m * np.cos(TAU * t + s) for s in SH])
        if mod == "svpwm":
            r = r - (r.max(0) + r.min(0)) / 2
        return np.clip(r, -1, 1)

    t0 = np.arange(mf) * Tc
    r1 = ref(t0)
    r2 = ref(t0 + Tc / 2) if upd == "double" else r1
    for k in range(3):
        a, b = t0 + (r1[k] + 1) * Tc / 4, t0 + Tc / 2 + (1 - r2[k]) * Tc / 4
        a = a + np.where(np.cos(TAU * a + SH[k] + phi) < 0, tdn, 0)
        b = np.minimum(b + np.where(np.cos(TAU * b + SH[k] + phi) > 0, tdn, 0), t0 + Tc)
        ok = b - a > 1e-12
        out.append((a[ok], b[ok]))
    return out


CARRIERS = 4  # the page keeps the harmonics up to 4 fsw


def spectrum(m, phi, mf, mod, upd, Vdc, td, fg):
    H = mf * CARRIERS + 10
    h = np.arange(1, H + 1)
    legs = []
    for a, b in edges(m, phi, mf, mod, upd, td, fg):
        # leg = +1 outside [a, b] shifted to the calculator's sign convention, zero-mean harmonics only
        e = np.exp(-1j * TAU * np.outer(h, b)) - np.exp(-1j * TAU * np.outer(h, a))
        legs.append(-2 * e.sum(1) / (-1j * TAU * h))
    p = np.zeros(H + 1, complex)
    p[1:] = Vdc * (2 * legs[0] - legs[1] - legs[2]) / 3
    return p


def filt(w, L1, Cf, L2, Rd, Rv):
    s = 1j * w
    zc = Rd + 1 / (s * Cf)
    if Rv > 0:
        zc = zc * Rv / (zc + Rv)
    z2 = s * L2
    y1 = 1 / (s * L1 + zc * z2 / (zc + z2))
    return y1, y1 * zc / (zc + z2), y1 * z2 / (zc + z2)


def analyse(p, L1, Cf, L2, Rd, S=None, light=False):
    w, En, Pn = TAU * p["fg"], p["Vll"] / math.sqrt(3), p["P"] * 1e3
    In = Pn / (3 * En)
    Ipk, fsw = math.sqrt(2) * In, p["fsw"] * 1e3
    mf = max(9, round(fsw / p["fg"]))
    Lg = p["Vll"] ** 2 / (p["scr"] * Pn * w) if p["scr"] > 0 else 0
    Vg = En * math.sqrt(2)
    Vc = Vg + 1j * w * L2 * Ipk
    Ic = Vc / (Rd - 1j / (w * Cf))
    I1 = Ipk + Ic
    Vi = Vc + 1j * w * L1 * I1
    m = abs(Vi) / (p["Vdc"] / 2)
    phI, phV = np.angle(I1), np.angle(Vi)
    if S is None:
        S = spectrum(m, phI - phV, mf, p["mod"], p["upd"], p["Vdc"], p["td"], p["fg"])
    H = len(S) - 1
    Rv = 3 * math.sqrt(L1 * L2 * Cf / (L1 + L2)) / Cf if p["damp"] == "none" else 0
    h = np.arange(2, H + 1)
    lim = np.array([limit(int(k)) if k <= 50 else p["hlim"] for k in h])
    res, sw, low = {}, (0, 0, 0), (0, 0, 0)
    for g, lg in (("stiff", 0),) + ((("weak", Lg),) if Lg > 0 else ()):
        y1, yg, yc = filt(w * h, L1, Cf, L2 + lg, Rd, Rv)
        pct = np.abs(S[2:] * yg) / Ipk * 100
        res[g] = pct
        r = pct / lim
        i, j = int(np.argmax(np.where(h <= 50, r, 0))), int(np.argmax(np.where(h > 50, r, 0)))
        low = max(low, (float(r[i]), float(pct[i]), int(h[i])))
        sw = max(sw, (float(r[j]), float(pct[j]), int(h[j])))
        if g == "stiff":
            i1h, ich = S[2:] * y1, S[2:] * yc
    fres = lambda l2: math.sqrt((L1 + l2) / (L1 * l2 * Cf)) / TAU
    out = dict(fres=fres(L2), fres_weak=fres(L2 + Lg), sw=sw, low=low, S=S, L1=L1, Cf=Cf, L2=L2, Rd=Rd, m=m, Ipk=Ipk, Lg=Lg, mf=mf)
    if light:
        return out
    N = 1
    while N < max(mf * 64, 2 * H + 2):
        N *= 2
    X = np.zeros(N, complex)
    X[2:H + 1] = i1h * N / 2
    X[N - np.arange(2, H + 1)] = np.conj(X[2:H + 1])
    y = np.fft.ifft(X).real
    k = np.round(np.arange(mf + 1) * N / mf).astype(int)
    ripple = max(np.ptp(y[k[i]:k[i + 1]]) for i in range(mf))
    icf, ich2 = abs(Ic) / math.sqrt(2), float(np.sum(np.abs(ich) ** 2) / 2)
    tdd = lambda g: float(np.sqrt(np.sum(res[g][:49] ** 2)))
    out.update(ripple=float(ripple), ripple_rms=float(np.sqrt(np.mean(y * y))), i1_pk=abs(I1) + ripple / 2,
               i1_rms=math.hypot(abs(I1) / math.sqrt(2), float(np.sqrt(np.mean(y * y)))), ic_rms=math.sqrt(icf**2 + ich2),
               pd=3 * Rd * (icf**2 + ich2), vc_rms=abs(Vc) / math.sqrt(2), tdd=tdd("stiff"), res=res,
               tdd_weak=tdd("weak") if Lg > 0 else None, phi=phI - phV)
    return out


def corners(p, a):
    kl, t, worst = min(1, max(.3, p["lroll"] / 100)), abs(p["ctol"]) / 100, (0, 0, 0)
    for l in (1, kl):
        for c in (1 - t, 1, 1 + t):
            worst = max(worst, analyse(p, a["L1"] * l, a["Cf"] * c, a["L2"] * l, a["Rd"], a["S"], True)["sw"])
    return worst


def compute(p):
    w, Pn = TAU * p["fg"], p["P"] * 1e3
    if p["mode"] == "manual":
        return analyse(p, p["L1"] * 1e-6, p["Cf"] * 1e-6, p["L2"] * 1e-6, p["Rd"] if p["damp"] == "rd" else 0)
    Ipk = math.sqrt(2) * Pn / (math.sqrt(3) * p["Vll"])
    fsw, dI = p["fsw"] * 1e3, p["ripple"] / 100 * Ipk
    L1, Cf = p["Vdc"] / (6 * fsw * dI), p["xc"] / 100 * Pn / (w * p["Vll"] ** 2)
    L2 = (1 + 100 / p["ka"]) / (Cf * (TAU * fsw) ** 2)
    Lg = p["Vll"] ** 2 / (p["scr"] * Pn * w) if p["scr"] > 0 else 0
    rd = lambda: 1 / (3 * math.sqrt((L1 + L2 + Lg) / (L1 * (L2 + Lg) * Cf)) * Cf) if p["damp"] == "rd" else 0
    Rd = rd()
    for _ in range(8):
        a = analyse(p, L1, Cf, L2, Rd)
        rr, sw, ch = a["ripple"] / dI, max(a["sw"][0], corners(p, a)[0]), False
        if rr > 1.02 or rr < .92:
            L1, ch = L1 * rr, True
        if sw > .98:
            L2, ch = L2 * max(1.04, sw / .92), True
        Rd = rd()
        if not ch:
            break
    return analyse(p, L1, Cf, L2, Rd)
