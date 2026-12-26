// Time stepping of the live battery-life page (functions O, z, Q, w, k copied from the page on 25 December 2026,
// reduced to a lithium battery with a voltage curve), with the line that mishandles the end of each period.
// node runtime_profile.js  ->  runtime before and after the fix, against the exact count of ampere-hours.
function run(fix, prof, unit, cap, R, vcurve, vcut, eff) {
  var V = [], S = prof[prof.length - 1][0], H = R, T = cap, B = vcut, N = eff;
  for (var i = 0; i < prof.length - 1; i++) V.push([prof[i + 1][0] - prof[i][0], prof[i][1]]);
  var q = function (x) { var e = 100 * x, h = vcurve; if (e <= h[0][0]) return h[0][1]; for (var t = 1; t < h.length; t++) if (e <= h[t][0]) return h[t - 1][1] + (h[t][1] - h[t - 1][1]) * (e - h[t - 1][0]) / (h[t][0] - h[t - 1][0]); return h[h.length - 1][1]; };
  function O(e) { var t = e % S; if (fix && S - t < 1e-9 * (1 + 1e-6 * e)) t = 0; for (var n = 0, r = 0; r < V.length; r++) if (t < (n += V[r][0]) - 1e-9) return [unit, V[r][1]]; return [unit, V[V.length - 1][1]]; }
  function z(e) { for (var t = Math.floor(e / S + 1e-12) * S, n = t, r = 0; r < V.length; r++) if ((n += V[r][0]) > e + 1e-9) return n; return t + S + V[0][0]; }
  function w(e, t) { var n = O(e), r = q(Math.min(t, 1)); if ("a" === n[0]) return [n[1], r - n[1] * H]; var a = n[1] / N; if (0 === a) return [0, r]; if (0 === H) return [a / r, r]; var i = r * r - 4 * H * a; if (i < 0) return [NaN, NaN]; var l = (r - Math.sqrt(i)) / (2 * H); return [l, r - l * H]; }
  function k(t) { return t > 0 ? t / (T * 3600) : 0; }
  var f = 0, p = 0, m = 0, u = 1;
  for (var E = u / 1500; ;) {
    var A = w(f, p), F = k(A[0]), P = z(f), M = F > 0 ? E / F : P - f; if (f + M > P) M = P - f; if (M < 1e-6) M = 1e-6;
    var X = w(f + .999999 * M, p + M * F), s = p + M / 2 * (F + (isFinite(X[0]) ? k(X[0]) : F)), I = w(f + .999999 * M, s), G = 1, L = "";
    if (s >= u) { G = (u - p) / (s - p); L = "empty"; }
    if (isFinite(I[0]) && I[1] < B && (I[0] > 0 || A[0] > 0)) { var U = A[1] - I[1] > 0 ? Math.max(0, Math.min(1, (A[1] - B) / (A[1] - I[1]))) : 0; if (!L || U < G) { G = U; L = "cutoff"; } }
    m += (A[0] + I[0]) / 2 * M * G / 3600; f += M * G; p += (s - p) * G; if (L || f > 36e7) break;
  }
  return f / 3600;
}
var VC = [[0, 13.6], [5, 13.32], [20, 13.24], [40, 13.16], [60, 13.08], [80, 12.88], [90, 12.68], [95, 12.2], [100, 10.4]];
var cases = [["8 A for 10 min, 1 A for 50 min, 50 Ah", [[0, 8], [600, 1], [3600, 1]], 50], ["20 A for 5 min, 0.2 A for 55 min, 100 Ah", [[0, 20], [300, .2], [3600, .2]], 100],
  ["5 A for 1 min, 0.05 A for 9 min, 20 Ah", [[0, 5], [60, .05], [600, .05]], 20], ["2 A for 6 h, 6 A for 18 h, 200 Ah", [[0, 2], [21600, 6], [86400, 6]], 200]];
console.log("case,page_h,corrected_h,exact_h,page_gap_pct,corrected_gap_pct");
function exact(c) { // count ampere-seconds segment by segment
  var left = c[2] * 3600, t = 0;
  for (; ;) { var done = false; for (var i = 0; i < c[1].length - 1; i++) { var d = c[1][i + 1][0] - c[1][i][0], a = c[1][i][1]; if (a * d >= left) { t += left / a; done = true; break; } left -= a * d; t += d; } if (done) break; }
  return t / 3600;
}
cases.forEach(function (c) {
  var t = exact(c), a0 = run(false, c[1], "a", c[2], .015, VC, 0, 1), a1 = run(true, c[1], "a", c[2], .015, VC, 0, 1);
  console.log(['"' + c[0] + '"', a0.toFixed(4), a1.toFixed(4), t.toFixed(4), ((a0 / t - 1) * 100).toFixed(2), ((a1 / t - 1) * 100).toFixed(2)].join(","));
});
// 3000 random two-level cycles: period 10 min to 24 h, duty 5 to 50 %, light load 2 to 20 % of the heavy one, runtime 10 to 200 h
var seed = 12345; function rnd() { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; }
var bad = 0, worst = 0, worstFixed = 0, n = 3000;
for (var i = 0; i < n; i++) {
  var T = [600, 900, 1800, 3600, 7200, 21600, 86400][Math.floor(rnd() * 7)], on = Math.max(10, Math.round(T * (.05 + .45 * rnd()) / 10) * 10), I = 1 + Math.round(rnd() * 190) / 10, lo = Math.round(I * (.02 + .18 * rnd()) * 100) / 100;
  var c = ["", [[0, I], [on, lo], [T, lo]], Math.round((I * on + lo * (T - on)) / T * (10 + 190 * rnd()))]; if (c[2] < 1) continue;
  var t = exact(c), g0 = run(false, c[1], "a", c[2], .015, VC, 0, 1) / t - 1, g1 = run(true, c[1], "a", c[2], .015, VC, 0, 1) / t - 1;
  if (Math.abs(g0) > .01) bad++; worst = Math.max(worst, Math.abs(g0)); worstFixed = Math.max(worstFixed, Math.abs(g1));
}
console.log("random profiles," + n + ",more than 1 % off," + (100 * bad / n).toFixed(1) + " %,worst," + (100 * worst).toFixed(1) + " %,worst after the fix," + (100 * worstFixed).toFixed(4) + " %");
// round numbers, the ones people type: the time step (2.4 C / I seconds) then divides the segment exactly, and the fault appears
var tot = 0, off = 0, w0 = 0, w1 = 0, wc = "";
[10, 20, 50, 100, 200].forEach(function (C) { [2, 5, 8, 10, 20].forEach(function (I) { [.1, .5, 1].forEach(function (lo) { [600, 900, 1800].forEach(function (on) {
  var c = ["", [[0, I], [on, lo], [3600, lo]], C], t = exact(c), g0 = run(false, c[1], "a", C, .015, VC, 0, 1) / t - 1, g1 = run(true, c[1], "a", C, .015, VC, 0, 1) / t - 1;
  tot++; if (Math.abs(g0) > .01) off++; if (Math.abs(g0) > w0) { w0 = Math.abs(g0); wc = C + " Ah, " + I + " A for " + on / 60 + " min then " + lo + " A"; } w1 = Math.max(w1, Math.abs(g1));
}); }); }); });
console.log("round profiles," + tot + ",more than 1 % off," + off + ",worst," + (100 * w0).toFixed(1) + " % (" + wc + "),worst after the fix," + (100 * w1).toFixed(4) + " %");
