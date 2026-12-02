"""Headless app checks with Streamlit's AppTest. Run:  python tests/test_app.py  (needs data/ built)."""
import os
import sys

import numpy as np
from streamlit.testing.v1 import AppTest

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP_DIR)
import xrd_core as xc  # noqa: E402

APP = os.path.join(APP_DIR, "views", "identify.py")      # the matching tool page
HOME = os.path.join(APP_DIR, "views", "home.py")         # the Overview page
ROUTER = os.path.join(APP_DIR, "app.py")                 # entry point with top navigation
EXAMPLE = open(os.path.join(APP_DIR, "examples", "example_pattern.xy"), encoding="utf-8").read()


def new_app(source):
    at = AppTest.from_file(APP, default_timeout=180)
    at.session_state["source"] = source
    return at.run()


def paste(text, x_kind=None, wavelength=None):
    at = new_app("Paste")
    at.text_area[0].set_value(text).run()
    if x_kind:
        [r for r in at.radio if r.label == "First column"][0].set_value(x_kind).run()
    if wavelength:
        [s for s in at.selectbox if s.label == "X-ray tube (wavelength)"][0].set_value(wavelength).run()
    assert not at.exception, at.exception
    return at


def top(at):
    t = at.session_state["_top"] if "_top" in at.session_state else {}
    return {k: v[:2] for k, v in t.items()}


def notes(at, label):
    return [m.value for m in at.markdown if label in m.value]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    # 0. the site entry point and the Overview page render without errors
    at = AppTest.from_file(ROUTER, default_timeout=180).run()
    assert not at.exception, at.exception
    at = AppTest.from_file(HOME, default_timeout=180).run()
    assert not at.exception, at.exception
    text = " ".join(m.value for m in at.markdown)
    frames = at.get("iframe")
    if frames:   # the built hero (web/hero.js): headline and stats travel in window.HERO_DATA inside the frame
        hero = frames[0].proto.srcdoc
        assert "Every crystal has a fingerprint." in hero and "reference patterns" in hero
        assert "window.HERO_DATA" in hero and "</script" not in hero.split("<script>", 2)[2][:-len("</script></body></html>")]
    else:        # no bundle: the static HTML hero
        assert "Every crystal has a fingerprint." in text and "reference patterns" in text
    assert "identify?mineral=Calcite" in text and "Wikimedia Commons" in text
    print("overview page ->", len(at.markdown), "blocks,", len(at.expander), "FAQ items")
    # 0b. a gallery link preselects that mineral in the tool
    at = AppTest.from_file(APP, default_timeout=180)
    at.query_params["mineral"] = "Quartz"
    at.run()
    assert not at.exception, at.exception
    assert [s for s in at.selectbox if s.label == "Mineral"][0].value == "Quartz"
    print("?mineral=Quartz ->", top(at))

    # 1. default page: a real RRUFF calcite scan with its own sample hidden
    at = AppTest.from_file(APP, default_timeout=180).run()
    assert not at.exception, at.exception
    print("default RRUFF scan ->", top(at))
    assert top(at)["exp"][0] == "Calcite"

    # 2. simulated examples (pure calcite; calcite + quartz mixture)
    at = new_app("Simulated")
    assert not at.exception, at.exception
    print("simulated calcite ->", top(at))
    assert top(at)["exp"][0] == "Calcite"
    at.radio[0].set_value("Calcite + quartz mixture").run()
    assert not at.exception, at.exception
    pair = [m.value for m in at.markdown if "best fit using" in m.value]
    print("simulated mixture ->", top(at), "| two-mineral check mentions quartz:", any("Quartz" in p for p in pair))
    assert any("Quartz" in p and "Calcite" in p for p in pair)

    # 3. pasted text, d-spacings, Mo radiation
    at = paste(EXAMPLE)
    print("pasted (Cu 2θ) ->", top(at))
    assert top(at)["exp"][0] == "Calcite"
    lines = [l.split() for l in EXAMPLE.splitlines() if l and not l.startswith("#")]
    tt = np.array([float(a) for a, _ in lines]); inten = [b for _, b in lines]
    d = xc.CU_KA / (2 * np.sin(np.radians(tt / 2)))
    at = paste("\n".join(f"{a:.5f}, {b}" for a, b in zip(d, inten)), x_kind="d-spacing (Å)")
    print("pasted d-spacings ->", top(at))
    assert top(at)["exp"][0] == "Calcite"
    mo = 2 * np.degrees(np.arcsin(xc.MO_KA / (2 * d)))
    at = paste("\n".join(f"{a:.4f} {b}" for a, b in zip(mo, inten)), wavelength="Mo Kα (0.7107 Å)")
    print("pasted Mo 2θ ->", top(at))
    assert top(at)["exp"][0] == "Calcite"

    # 3b. Mo data left on the Cu setting triggers the wavelength warning; correct Cu data does not
    at = paste("\n".join(f"{a:.4f} {b}" for a, b in zip(mo, inten)))
    print("Mo data, Cu setting -> wavelength note:", bool(notes(at, "Wavelength?")))
    assert notes(at, "Wavelength?") and "Mo" in notes(at, "Wavelength?")[0]
    assert not notes(paste(EXAMPLE), "Wavelength?")

    # 3c. a textbook-style calcite peak list (d-spacings, intensities)
    at = new_app("Peak list")
    at.text_area[0].set_value("d, I\n3.035, 100\n3.86, 12\n2.495, 14\n2.285, 18\n2.095, 18\n1.913, 17\n1.875, 17\n"
                              "1.604, 8\n1.525, 5\n1.518, 4\n1.440, 5\n1.422, 3").run()
    assert not at.exception, at.exception
    full = at.session_state["_top"]
    print("calcite peak list ->", top(at))
    assert "Calcite" in full["calc"][:3] or "Calcite" in full["exp"][:3]

    # 3d. hazard notes appear on risky candidates (tremolite can be asbestiform)
    at = AppTest.from_file(APP, default_timeout=180)
    at.query_params["mineral"] = "Tremolite"
    at.run()
    assert not at.exception, at.exception
    print("tremolite hazard note:", any("asbestos" in m.value for m in at.markdown))
    assert any("asbestos" in m.value for m in at.markdown)

    # 4. short-range / coarse data produce cautions, not failures
    sel = (tt >= 25) & (tt <= 45)
    at = paste("\n".join(f"{a:.2f} {b}" for a, b in zip(tt[sel][::4], np.array(inten)[sel][::4])))
    cautions = notes(at, "Caution")
    print("short, coarse range ->", len(cautions), "caution(s)")
    assert cautions

    # 5. unusable input gives a clear message and no results
    for bad in ("hello world", "1,2\n3,4\n", "<script>alert(1)</script>\n" * 60):
        at = paste(bad)
        msg = notes(at, "Cannot compare")
        print("bad input ->", bool(msg), "| results shown:", "_top" in at.session_state)
        assert msg and "_top" not in at.session_state
        assert not any("<script>" in m.value for m in at.markdown)
    print("all app checks passed")


if __name__ == "__main__":
    main()
