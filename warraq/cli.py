"""warraq command line."""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
from PIL import Image

from . import __version__, ocr, pdfbuild, preprocess

A4_RATIO = 210.0 / 297.0


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} GB"


def natural_key(p: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", os.path.basename(p))]


def collect(inputs: list[str]) -> list[str]:
    files: list[str] = []
    for item in inputs:
        p = Path(item).expanduser()
        if p.is_dir():
            files += [
                str(f) for f in sorted(p.iterdir(), key=lambda f: natural_key(str(f)))
                if f.is_file() and f.suffix.lower() in preprocess.IMAGE_EXTS
            ]
        elif p.is_file():
            files.append(str(p))
        else:
            raise SystemExit(f"not found: {item}")
    if not files:
        raise SystemExit("no images found (looked for " + ", ".join(sorted(preprocess.IMAGE_EXTS)) + ")")
    return files


def process_one(path: str, args, workdir: str, idx: int) -> dict:
    stem = f"{idx:04d}"
    t0 = time.time()
    page = preprocess.process_page(
        path,
        dpi=args.dpi,
        paper_width_mm=args.paper_width,
        do_crop=not args.no_crop,
        do_deskew=not args.no_deskew,
    )
    img = page["image"]
    if args.page_size == "a4":
        img = preprocess.pad_to_ratio(img, A4_RATIO)
    h, w = img.shape
    eff_dpi = w / (args.paper_width / 25.4)

    jpg = os.path.join(workdir, stem + ".jpg")
    Image.fromarray(img).save(jpg, "JPEG", quality=args.quality, optimize=True)

    words = ocr.ocr_words(jpg, lang=args.lang, psm=args.psm, tessdata=args.tessdata,
                          min_conf=args.min_conf)
    return {
        "index": idx,
        "path": path,
        "jpeg": jpg,
        "px_w": w,
        "px_h": h,
        "dpi": eff_dpi,
        "words": words,
        "input_bytes": os.path.getsize(path),
        "page_bytes": os.path.getsize(jpg),
        "skew": page["stats"]["skew"],
        "cropped": bool(page["stats"].get("crop")),
        "seconds": time.time() - t0,
    }


def cmd_doctor(args) -> int:
    import subprocess
    print(f"warraq {__version__}")
    try:
        exe = ocr.find_tesseract()
        ver = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout.splitlines()[0]
        print(f"tesseract : {exe} ({ver})")
    except Exception as e:
        print(f"tesseract : MISSING — {e}")
        return 1
    langs = sorted(ocr.available_langs(exe))
    print(f"languages : {', '.join(langs) or '(none)'}")
    print(f"tessdata  : {ocr.system_tessdata(exe) or '(not found)'}")
    print(f"user dir  : {ocr.USER_TESSDATA}{' (exists)' if os.path.isdir(ocr.USER_TESSDATA) else ''}")
    try:
        import pikepdf
        print(f"pikepdf   : {pikepdf.__version__}")
    except Exception:
        print("pikepdf   : MISSING (pip install pikepdf)")
    print(f"opencv    : {cv2.__version__}")
    if "ara" not in langs:
        print("\nArabic data missing. Run:  warraq get-ara   (no sudo needed)")
    return 0


def cmd_get_ara(args) -> int:
    exe = ocr.find_tesseract()
    langs = [l for l in args.lang.split("+") if l]
    path = ocr.ensure_tessdata(exe, langs, allow_download=True, log=print)
    print(f"language data ready: {path or ocr.system_tessdata(exe)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="warraq",
        description="Turn photos of Arabic exam pages into one clean, small, searchable PDF.",
    )
    p.add_argument("inputs", nargs="+", help="image files, or a folder of images")
    p.add_argument("-o", "--output", default="exam.pdf", help="output PDF (default: exam.pdf)")
    p.add_argument("--dpi", type=int, default=200, help="page resolution kept in the PDF (default 200)")
    p.add_argument("--quality", type=int, default=72, help="JPEG quality of the page image (default 72)")
    p.add_argument("--lang", default="ara+eng", help="tesseract languages (default ara+eng)")
    p.add_argument("--psm", type=int, default=3, help="tesseract page segmentation mode (default 3)")
    p.add_argument("--min-conf", type=float, default=0.0,
                   help="drop OCR words below this confidence 0-100 (default 0 = keep all)")
    p.add_argument("--ltr", action="store_true",
                   help="write the text layer left-to-right (default: right-to-left, for Arabic)")
    p.add_argument("--page-size", choices=["auto", "a4"], default="auto",
                   help="auto = page follows the photo; a4 = pad to A4 (default auto)")
    p.add_argument("--paper-width", type=float, default=210.0, help="paper width in mm (default 210)")
    p.add_argument("--no-deskew", action="store_true", help="skip rotation correction")
    p.add_argument("--no-crop", action="store_true", help="skip cutting the sheet out of the photo")
    p.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1), help="pages in parallel")
    p.add_argument("--keep-temp", metavar="DIR", help="keep intermediate images and per-page PDFs here")
    p.add_argument("--no-download", action="store_true", help="never download language data")
    p.add_argument("-q", "--quiet", action="store_true")
    p.add_argument("--version", action="version", version=f"warraq {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "doctor":
        return cmd_doctor(argparse.Namespace())
    if argv and argv[0] == "get-ara":
        sub = argparse.ArgumentParser(prog="warraq get-ara")
        sub.add_argument("--lang", default="ara")
        return cmd_get_ara(sub.parse_args(argv[1:]))

    args = build_parser().parse_args(argv)
    say = (lambda *a, **k: None) if args.quiet else (lambda *a, **k: print(*a, **k, file=sys.stderr))

    files = collect(args.inputs)
    langs = [l for l in args.lang.split("+") if l]
    exe = ocr.find_tesseract()
    say(f"warraq {__version__} — {len(files)} page(s), languages: {args.lang}")
    args.tessdata = ocr.ensure_tessdata(exe, langs, allow_download=not args.no_download, log=say)

    workdir = args.keep_temp or tempfile.mkdtemp(prefix="warraq-")
    os.makedirs(workdir, exist_ok=True)
    t0 = time.time()
    results: list[dict] = [None] * len(files)  # type: ignore[list-item]
    try:
        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            futures = {pool.submit(process_one, f, args, workdir, i): i
                       for i, f in enumerate(files, start=1)}
            for fut, i in futures.items():
                results[i - 1] = fut.result()
                r = results[i - 1]
                say(f"  page {r['index']}/{len(files)}  {os.path.basename(r['path'])}  "
                    f"{human(r['input_bytes'])} -> {human(r['page_bytes'])}"
                    + (f"  skew {r['skew']:+.1f}deg" if abs(r["skew"]) > 0.08 else ""))

        n = pdfbuild.build(results, args.output,
                           title=os.path.splitext(os.path.basename(args.output))[0],
                           producer=f"warraq {__version__}", rtl=not args.ltr)
    finally:
        if not args.keep_temp:
            shutil.rmtree(workdir, ignore_errors=True)

    total_in = sum(r["input_bytes"] for r in results)
    total_out = os.path.getsize(args.output)
    dt = time.time() - t0
    if not args.quiet:
        print(f"{n} pages -> {args.output}")
        print(f"words  {sum(len(r['words']) for r in results)}")
        print(f"input  {human(total_in)}")
        print(f"output {human(total_out)}  ({total_in / max(total_out, 1):.1f}x smaller)")
        print(f"time   {dt:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
