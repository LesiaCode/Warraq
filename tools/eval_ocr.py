#!/usr/bin/env python3
"""Measure OCR accuracy on the demo pages against the text they were rendered from.

The demo pages come from a known source text, so this gives real numbers
(character error rate + word recall) instead of guesses.

    python3 tools/eval_ocr.py /tmp/exp200 --langs ara,ara_best --psm 3,6
"""
import argparse, os, re, subprocess, sys, tempfile
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_demo_pages as gen

DIACRITICS = re.compile(r"[\u064B-\u0652\u0670\u0640]")
AR_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
PUNCT = re.compile(r"[^\w\s\u0600-\u06FF]", re.UNICODE)
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def norm(t: str) -> str:
    t = DIACRITICS.sub("", t).translate(AR_MAP)
    t = t.translate(DIGITS)
    t = PUNCT.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


def lev(a: str, b: str) -> int:
    if not a:
        return len(b)
    if not b:
        return len(a)
    A = np.frombuffer(a.encode("utf-32-le"), dtype=np.uint32)
    B = np.frombuffer(b.encode("utf-32-le"), dtype=np.uint32)
    prev = np.arange(len(B) + 1, dtype=np.int32)
    idx = np.arange(1, len(B) + 1, dtype=np.int32)
    for i in range(1, len(A) + 1):
        cost = (B != A[i - 1]).astype(np.int32)
        cur = np.empty(len(B) + 1, dtype=np.int32)
        cur[0] = i
        cur[1:] = np.minimum(prev[1:] + 1, prev[:-1] + cost)
        cur[1:] = np.minimum(cur[1:], np.minimum.accumulate(cur[1:] - idx) + idx)
        prev = cur
    return int(prev[-1])


def reference(page: dict) -> str:
    return norm(" ".join([page["title"], page["sub"]] + [t for _, t in page["blocks"]]).replace("\\n", " "))


def tesseract_text(img, lang, psm, tessdata=None):
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "o")
        cmd = ["tesseract", img, out, "-l", lang, "--psm", str(psm)]
        if tessdata:
            cmd[1:1] = ["--tessdata-dir", tessdata]
        subprocess.run(cmd, capture_output=True, check=True)
        return open(out + ".txt", encoding="utf-8").read()


def score(ref: str, hyp: str):
    r, h = norm(ref), norm(hyp)
    cer = lev(r, h) / max(1, len(r))
    rw, hw = r.split(), h.split()
    rc, hc = Counter(rw), Counter(hw)
    hit = sum((rc & hc).values())
    recall = hit / max(1, len(rw))
    precision = hit / max(1, len(hw))
    f1 = 2 * recall * precision / max(1e-9, recall + precision)
    return cer, recall, precision, f1, len(rw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--langs", default="ara,ara_best")
    ap.add_argument("--psm", default="3,6")
    ap.add_argument("--tessdata", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tessdata"))
    a = ap.parse_args()
    tessdata = os.path.abspath(a.tessdata) if os.path.isdir(a.tessdata) else None
    langs = a.langs.split(",")
    psms = [int(x) for x in a.psm.split(",")]
    rows = []
    for i, page in enumerate(gen.PAGES, start=1):
        png = os.path.join(a.dir, f"{i:04d}.png")
        if not os.path.isfile(png):
            print("missing", png)
            continue
        ref = reference(page)
        for lang in langs:
            for psm in psms:
                try:
                    hyp = tesseract_text(png, lang, psm, tessdata)
                except subprocess.CalledProcessError as e:
                    print(f"page {i} {lang} psm{psm}: FAILED {(e.stderr or b'')[-160:]!r}")
                    continue
                cer, rec, prec, f1, nw = score(ref, hyp)
                rows.append((lang, psm, cer, rec, f1))
                print(f"page {i}  {lang:9s} psm{psm}  CER {cer*100:5.1f}%  "
                      f"word recall {rec*100:5.1f}%  F1 {f1*100:5.1f}%  ({nw} words)")
    print()
    for lang in langs:
        for psm in psms:
            sel = [r for r in rows if r[0] == lang and r[1] == psm]
            if sel:
                print(f"{lang:9s} psm{psm}: mean CER {np.mean([r[2] for r in sel])*100:5.1f}%  "
                      f"mean word recall {np.mean([r[3] for r in sel])*100:5.1f}%  "
                      f"mean F1 {np.mean([r[4] for r in sel])*100:5.1f}%")


if __name__ == "__main__":
    main()
