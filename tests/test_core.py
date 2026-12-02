"""Checks for xrd_core. Run:  python tests/test_core.py   (or with pytest)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import xrd_core as xc  # noqa: E402

DIF_SINGLE = """      Calcite
Diffraction data computed using the structure from the paper listed below,
along with the cell parameters refined from the powder pattern of R050048
            X-RAY WAVELENGTH:     1.541838
               2-THETA      INTENSITY    D-SPACING   H   K   L
                23.12          8.11        3.8468    0   1   2
                29.49        100.00        3.0292    1   0   4
                29.49        100.00        3.0292    1   0   4
                36.08         13.71        2.4897    1   1   0
       XPOW Copyright 1993 Bob Downs, Ranjini Swaminathan and Kurt Bartelmehs
"""
DIF_DOUBLET = """      Libethenite
            X-RAY WAVELENGTHS:   1.540562  1.544390
               2-THETA      INTENSITY    D-SPACING   H   K   L
            77.18 / 77.40     2.06 /  1.03       1.2350     0   4   0
            78.43 / 78.66     1.08 /  0.54       1.2184     4   1  13
================================================================================
"""


def peaks_profile(peaks, n=4000, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    x = np.linspace(5, 90, n)
    y = np.zeros_like(x) + 20 + 0.1 * x
    for t, a in peaks:
        y += a * np.exp(-0.5 * ((x - t) / 0.06) ** 2)
    return x, y + rng.normal(0, noise, n)


def test_filename():
    f = xc.parse_filename("Acanthite__R080016-1__Powder__DIF_File__628d5113d69a20e0d05bf47eaa73.txt")
    assert f["name"] == "Acanthite" and f["rruff_id"] == "R080016" and f["suffix"] == "1" and f["ftype"] == "dif"
    f = xc.parse_filename("Aspedamite__R130014__Powder__Xray_Data_XY_Processed__19c346f28f8f9b98f3eccf638a9e.txt")
    assert f["suffix"] == "" and f["ftype"] == "xy_processed"
    assert xc.parse_filename("__notebook__.ipynb") is None


def test_dif_formats():
    d = xc.parse_dif(DIF_SINGLE)
    assert d["peaks"] == [(23.12, 8.11), (29.49, 100.0), (36.08, 13.71)]     # duplicate row removed
    assert d["refined_from"] == "R050048" and d["dif_format"] == "single"
    d = xc.parse_dif(DIF_DOUBLET)
    assert d["dif_format"] == "doublet" and d["wavelength"] == 1.540562
    assert d["peaks"][0] == (77.18, 2.06 + 1.03)


def test_rtf():
    rtf = ("{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0\\fnil\\fcharset0 Courier New;}}\r\n{\\*\\generator Msftedit 5.41;}"
           "\\viewkind4\\uc1\\pard\\lang1033\\f0\\fs20       Ameghinite\\par\r\n"
           "               2-THETA      INTENSITY    D-SPACING   H   K   L\\par\r\n"
           "                 9.91          4.67        8.9245    2   0   0\\par\r\n}\r\n\x00")
    assert xc.parse_dif(xc.rtf_to_text(rtf))["peaks"] == [(9.91, 4.67)]


def test_classify():
    assert xc.classify_xy({"DIFFRACTION SAMPLE DESCRIPTION": "Powder"}) == "experimental"
    assert xc.classify_xy({"DIFFRACTION SAMPLE DESCRIPTION": "Powder, using Mo radiation"}) == "mo"
    assert xc.classify_xy({"DIFFRACTION SAMPLE DESCRIPTION": "Single crystal, powder profile is calculated"}) == "calculated"
    assert xc.classify_xy({"DIFFRACTION SAMPLE DESCRIPTION": "Powder, mixed with quartz"}) == "mixture"
    assert xc.classify_xy({"DIFFRACTION SAMPLE DESCRIPTION": "Powder, ~ 52% actinolite, 45% talc"}) == "mixture"


def test_wavelength_roundtrip():
    tt = np.array([20.0, 40.0, 60.0])
    d = xc.CU_KA / (2 * np.sin(np.radians(tt / 2)))
    mo_tt = 2 * np.degrees(np.arcsin(xc.MO_KA / (2 * d)))
    assert np.allclose(xc.to_cu_2theta(mo_tt, xc.MO_KA), tt)
    assert np.allclose(xc.d_to_cu_2theta(d), tt)


def test_user_parser_formats():
    x, y = peaks_profile([(29.4, 1000)], n=200)
    body = "\n".join(f"{a:.4f}{sep}{b:.2f}" for a, b in zip(x, y) for sep in [", "])
    for text in (body, body.replace(", ", "\t"), body.replace(", ", ";"), "# comment\n2Theta Intensity\n" + body,
                 "##NAMES=Test\n" + body + "\n##END="):
        xx, yy, info = xc.parse_user_pattern(text.encode())
        assert len(xx) == 200 and np.isclose(xx[0], 5.0)


def test_user_parser_rejects_bad_input():
    for raw, msg in ((b"", "empty"), (b"\x00\x01\x02" * 100, "binary"), (b"hello\nworld\n", "50")):
        try:
            xc.parse_user_pattern(raw)
        except xc.PatternError as e:
            assert msg in str(e), (msg, str(e))
        else:
            raise AssertionError(f"accepted bad input ({msg})")
    try:
        xc.query_vector(np.linspace(-10, 300, 100), np.ones(100))
    except xc.PatternError:
        pass
    else:
        raise AssertionError("accepted 2θ outside 0–180°")


def test_search_and_shift():
    pk_a, pk_b = [(23.1, 8), (29.4, 100), (36.0, 14), (39.4, 20)], [(26.6, 100), (20.9, 22), (50.1, 14)]
    X = np.vstack([xc.pattern_from_peaks(pk_a), xc.pattern_from_peaks(pk_b)]).astype(np.float32)
    names = np.array(["Calcite-like", "Quartz-like"], dtype=object)
    x, y = peaks_profile(pk_a, noise=2)
    q, _ = xc.query_vector(x, y)
    hits = xc.search(X, names, q, k=2)
    assert names[hits[0][0]] == "Calcite-like" and hits[0][1] > hits[1][1]
    q_shift, _ = xc.query_vector(x + 0.15, y)
    plain = xc.search(X, names, q_shift, k=1)[0][1]
    tolerant = xc.search(X, names, q_shift, k=1, shift_bins=3)
    assert tolerant[0][1] > plain and tolerant[0][2] == -3
    # Mo-radiation data converted to the Cu scale still matches
    d = xc.CU_KA / (2 * np.sin(np.radians(x / 2)))
    q_mo, _ = xc.query_vector(2 * np.degrees(np.arcsin(xc.MO_KA / (2 * d))), y, wavelength=xc.MO_KA)
    assert names[xc.search(X, names, q_mo, k=1)[0][0]] == "Calcite-like"
    # exclusion mask
    assert names[xc.search(X, names, q, k=1, exclude=np.array([True, False]))[0][0]] == "Quartz-like"


def test_peak_list():
    pos, inten, info = xc.parse_peak_list(b"d (A), I\n3.035, 100\n# a comment\n2.285 18\n2.095;27\n1.913\n")
    assert list(pos) == [3.035, 2.285, 2.095, 1.913] and list(inten) == [100, 18, 27, 100]
    assert info["skipped_lines"] == 1                      # the header line
    for bad, msg in ((b"", "empty"), (b"3.0, 100\n2.0, 50\n", "at least 3"), (b"\x00\x01" * 50, "plain-text")):
        try:
            xc.parse_peak_list(bad)
        except xc.PatternError as e:
            assert msg in str(e), (msg, str(e))
        else:
            raise AssertionError(f"accepted bad peak list ({msg})")
    # a calcite-like stick list, given as d-spacings, finds the calcite-like reference
    pk_a, pk_b = [(23.1, 8), (29.4, 100), (36.0, 14), (39.4, 20)], [(26.6, 100), (20.9, 22), (50.1, 14)]
    X = np.vstack([xc.pattern_from_peaks(pk_a), xc.pattern_from_peaks(pk_b)]).astype(np.float32)
    names = np.array(["Calcite-like", "Quartz-like"], dtype=object)
    tt = np.array([t for t, _ in pk_a]); d = xc.tt_to_d(tt)
    q, tt_cu = xc.query_from_peaks(d, [a for _, a in pk_a], "d")
    assert np.allclose(tt_cu, tt, atol=1e-6)
    assert names[xc.search(X, names, q, k=1)[0][0]] == "Calcite-like"


def test_wavelength_check():
    pk_a, pk_b = [(23.1, 8), (29.4, 100), (36.0, 14), (39.4, 20), (47.5, 17)], [(26.6, 100), (20.9, 22), (50.1, 14)]
    X = np.vstack([xc.pattern_from_peaks(pk_a), xc.pattern_from_peaks(pk_b)]).astype(np.float32)
    x, y = peaks_profile(pk_a, noise=2)
    assert xc.wavelength_check(X, x, y, xc.CU_KA) is None              # right tube chosen: no warning
    d = xc.CU_KA / (2 * np.sin(np.radians(x / 2)))
    mo = 2 * np.degrees(np.arcsin(xc.MO_KA / (2 * d)))
    found = xc.wavelength_check(X, mo, y, xc.CU_KA)                      # Mo data read as Cu: warning
    assert found and found[0].startswith("Mo") and found[1] > found[2]


def test_hazard_note():
    assert "lead" in xc.hazard_note("Galena", "PbS")
    assert "asbestos" in xc.hazard_note("Tremolite", "[box]Ca_2_Mg_5_Si_8_O_22_(OH)_2_")
    assert "arsenic" in xc.hazard_note("Realgar", "As_4_S_4_")
    assert xc.hazard_note("Calcite", "Ca(CO_3_)") is None
    assert xc.hazard_note("Cuprite", "Cu_2_O") is None                  # 'Cu' must not read as uranium


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
    print("all tests passed")
