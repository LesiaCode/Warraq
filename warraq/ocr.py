"""Tesseract plumbing: find it, make sure the language data exists, read word boxes."""
from __future__ import annotations

import csv
import os
import re
import shutil
import subprocess
import urllib.request

TESSDATA_FAST = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/{lang}.traineddata"
USER_TESSDATA = os.path.join(
    os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "warraq", "tessdata"
)
_SEARCH_DIRS = (
    "/usr/share/tesseract-ocr/5/tessdata",
    "/usr/share/tesseract-ocr/4.00/tessdata",
    "/usr/share/tesseract-ocr/tessdata",
    "/usr/share/tessdata",
    "/usr/local/share/tessdata",
    "/opt/homebrew/share/tessdata",
    "/opt/local/share/tessdata",
)


class OcrError(RuntimeError):
    pass


def find_tesseract() -> str:
    exe = os.environ.get("WARRAQ_TESSERACT") or shutil.which("tesseract")
    if not exe:
        raise OcrError(
            "tesseract not found on PATH.\n"
            "  Ubuntu/Debian: sudo apt install tesseract-ocr tesseract-ocr-ara\n"
            "  macOS:         brew install tesseract tesseract-lang\n"
            "  Windows:       https://github.com/UB-Mannheim/tesseract/wiki"
        )
    return exe


def system_tessdata(exe: str) -> str:
    env = os.environ.get("TESSDATA_PREFIX")
    if env:
        return env if os.path.basename(env.rstrip("/")) == "tessdata" else os.path.join(env, "tessdata")
    try:
        out = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=30).stdout
        m = re.search(r'in\s+"([^"]+)"', out)
        if m and os.path.isdir(m.group(1)):
            return m.group(1)
    except Exception:
        pass
    for d in _SEARCH_DIRS:
        if os.path.isdir(d):
            return d
    return ""


def available_langs(exe: str) -> set[str]:
    try:
        out = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=30)
        lines = (out.stdout + out.stderr).splitlines()
        return {l.strip() for l in lines[1:] if l.strip() and " " not in l.strip()}
    except Exception:
        return set()


def download_lang(lang: str, dest_dir: str, timeout: int = 180) -> str:
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, f"{lang}.traineddata")
    req = urllib.request.Request(TESSDATA_FAST.format(lang=lang), headers={"User-Agent": "warraq"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)
    if os.path.getsize(dest) < 100_000:
        raise OcrError(f"downloaded {lang}.traineddata looks wrong ({os.path.getsize(dest)} bytes)")
    return dest


def ensure_tessdata(exe: str, langs: list[str], allow_download: bool = True, log=print) -> str | None:
    """Return a --tessdata-dir holding every requested language, or None if the system one is fine."""
    sysdir = system_tessdata(exe)
    missing = [l for l in langs if not sysdir or not os.path.isfile(os.path.join(sysdir, l + ".traineddata"))]
    if not missing:
        return None
    if os.path.isdir(USER_TESSDATA):
        have = {f[: -len(".traineddata")] for f in os.listdir(USER_TESSDATA) if f.endswith(".traineddata")}
        if all(l in have for l in missing):
            return USER_TESSDATA
    if not allow_download:
        raise OcrError(f"missing language data for: {', '.join(missing)} (--no-download given)")
    os.makedirs(USER_TESSDATA, exist_ok=True)
    if sysdir and os.path.isdir(sysdir):          # keep one complete tessdata dir
        for f in os.listdir(sysdir):
            src, dst = os.path.join(sysdir, f), os.path.join(USER_TESSDATA, f)
            if not os.path.exists(dst) and os.path.isfile(src):
                try:
                    os.link(src, dst)
                except OSError:
                    try:
                        os.symlink(src, dst)
                    except OSError:
                        shutil.copy2(src, dst)
    for lang in missing:
        dest = os.path.join(USER_TESSDATA, f"{lang}.traineddata")
        if not os.path.isfile(dest):
            log(f"  downloading {lang}.traineddata ...")
            download_lang(lang, USER_TESSDATA)
    return USER_TESSDATA


def ocr_words(image_path: str, lang: str = "ara", psm: int = 3, tessdata: str | None = None,
              min_conf: float = 0.0, timeout: int = 900) -> list[dict]:
    """Run tesseract and return recognised words with pixel boxes.

    TSV is requested through a parameter (not a config file) so a bare
    traineddata file is all the language data we need.
    """
    exe = find_tesseract()
    out = image_path + ".ocr"
    cmd = [exe, image_path, out, "-l", lang, "--psm", str(psm),
           "-c", "tessedit_create_tsv=1", "-c", "preserve_interword_spaces=1"]
    if tessdata:
        cmd[1:1] = ["--tessdata-dir", tessdata]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    tsv = out + ".tsv"
    if res.returncode != 0 or not os.path.isfile(tsv):
        raise OcrError(f"tesseract failed ({res.returncode}):\n{(res.stderr or res.stdout)[-1200:]}")
    words: list[dict] = []
    with open(tsv, encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            text = (row.get("text") or "").strip()
            if not text:
                continue
            try:
                conf = float(row["conf"])
            except (TypeError, ValueError):
                continue
            if conf < min_conf:
                continue
            words.append({
                "text": text,
                "left": int(row["left"]), "top": int(row["top"]),
                "width": int(row["width"]), "height": int(row["height"]),
                "line": (int(row["block_num"]), int(row["par_num"]), int(row["line_num"])),
                "word": int(row["word_num"]),
                "conf": conf,
            })
    try:
        os.remove(tsv)
    except OSError:
        pass
    return words
