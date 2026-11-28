"""Generate the SIMULATED example patterns shipped with the app (not real measurements).

    python examples/make_examples.py path/to/DIF.zip

Each example is built from RRUFF DIF peak lists (calculated from crystal structures): Cu Kα1 + Kα2 lines with
Lorentzian peak shapes, a falling background and Poisson counting noise.
"""
import os
import sys
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import xrd_core as xc  # noqa: E402

KA1, KA2 = 1.540562, 1.544390


def dif_peaks(zf, prefix):
    name = next(n for n in zf.namelist() if n.startswith(prefix) and n.endswith(".txt"))
    d = xc.parse_dif(xc.decode(zf.read(name)))
    tt, I = np.array(d["peaks"]).T
    return xc.to_cu_2theta(tt, d["wavelength"]), I, name.split("__")[1]


def simulate(components, seed, x=np.round(np.arange(10, 80.0001, 0.02), 2), fwhm=0.09):
    rng = np.random.default_rng(seed)
    y = 150 + 2500 * np.exp(-x / 9) + 0.8 * x
    for tt, I, frac in components:
        for t, a in zip(tt, I):
            if not np.isfinite(t):
                continue
            t2 = 2 * np.degrees(np.arcsin(KA2 / KA1 * np.sin(np.radians(t / 2))))
            for pos, f in ((t, 1.0), (t2, 0.5)):
                y += frac * 40 * a * f / 1.5 / (1 + ((x - pos) / (fwhm / 2)) ** 2)
    return x, rng.poisson(np.clip(y, 0, None)).astype(float)


def write(path, x, y, lines):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for l in lines:
            f.write(f"# {l}\n")
        f.write("# 2theta(deg)  intensity(counts)\n")
        for a, b in zip(x, y):
            f.write(f"{a:.2f}\t{b:.0f}\n")


def main(dif_zip):
    zf = zipfile.ZipFile(dif_zip)
    cal = dif_peaks(zf, "Calcite__R050048")
    qtz = dif_peaks(zf, "Quartz__R040031")
    x, y = simulate([(cal[0], cal[1], 1.0)], seed=7)
    write(os.path.join(HERE, "example_pattern.xy"), x, y,
          ["SIMULATED Cu K-alpha powder pattern of calcite, for trying the app only (not a real measurement).",
           f"Generated from the RRUFF DIF peak list {cal[2]} with K-alpha2, background and counting noise."])
    x, y = simulate([(cal[0], cal[1], 0.6), (qtz[0], qtz[1], 0.4)], seed=11)
    write(os.path.join(HERE, "example_mixture.xy"), x, y,
          ["SIMULATED Cu K-alpha powder pattern of a calcite + quartz mixture (about 60:40 by peak scale),",
           "for trying the app only (not a real measurement).",
           f"Generated from the RRUFF DIF peak lists {cal[2]} (calcite) and {qtz[2]} (quartz)."])
    print("wrote example_pattern.xy and example_mixture.xy")


if __name__ == "__main__":
    main(sys.argv[1])
