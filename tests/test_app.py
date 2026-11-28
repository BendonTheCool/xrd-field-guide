"""Headless app checks with Streamlit's AppTest. Run:  python tests/test_app.py  (needs data/ built)."""
import os
import sys

import numpy as np
from streamlit.testing.v1 import AppTest

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP_DIR)
import xrd_core as xc  # noqa: E402

EXAMPLE = open(os.path.join(APP_DIR, "examples", "example_pattern.xy"), encoding="utf-8").read()


def run_with(text, x_kind=None, wavelength=None):
    at = AppTest.from_file(os.path.join(APP_DIR, "app.py"), default_timeout=120)
    at.run()
    at.text_area[0].set_value(text)
    at.run()
    if x_kind:
        at.radio[0].set_value(x_kind)
        at.run()
    if wavelength:
        at.selectbox(key=None) if False else None
        [s for s in at.selectbox if s.label == "X-ray wavelength"][0].set_value(wavelength)
        at.run()
    assert not at.exception, at.exception
    return at


def top_names(at):
    return [m.value for m in at.metric if m.label == "Top candidate"]


def errors(at):
    return [e.value for e in at.error]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    # 1. default page: library example (Calcite, own sample hidden)
    at = AppTest.from_file(os.path.join(APP_DIR, "app.py"), default_timeout=120).run()
    assert not at.exception, at.exception
    print("default example ->", top_names(at))

    # 2. simulated calcite scan pasted as text (Cu)
    at = run_with(EXAMPLE)
    print("pasted simulated calcite (Cu) ->", top_names(at), errors(at))
    assert top_names(at) and top_names(at)[0] == "Calcite"

    # 3. same pattern expressed as d-spacings
    lines = [l.split() for l in EXAMPLE.splitlines() if l and not l.startswith("#")]
    tt = np.array([float(a) for a, _ in lines]); I = [b for _, b in lines]
    d = xc.CU_KA / (2 * np.sin(np.radians(tt / 2)))
    at = run_with("\n".join(f"{a:.5f}, {b}" for a, b in zip(d, I)), x_kind="d-spacing (Å)")
    print("as d-spacing ->", top_names(at), errors(at))
    assert top_names(at)[0] == "Calcite"

    # 4. same pattern as if measured with Mo radiation
    mo = 2 * np.degrees(np.arcsin(xc.MO_KA / (2 * d)))
    at = run_with("\n".join(f"{a:.4f} {b}" for a, b in zip(mo, I)), wavelength="Mo Kα (0.7107 Å)")
    print("as Mo 2θ with Mo selected ->", top_names(at), errors(at))
    assert top_names(at)[0] == "Calcite"

    # 5. bad input gives a friendly error, no exception
    for bad in ("hello world", "1,2\n3,4\n", "<script>alert(1)</script>\n" * 60):
        at = run_with(bad)
        print("bad input ->", errors(at))
        assert errors(at) and not top_names(at)
    print("all app checks passed")


if __name__ == "__main__":
    main()
