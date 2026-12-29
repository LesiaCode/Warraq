<h1 align="center">
	<a href="https://github.com/LesiaCode/Warraq">
		<img src="media/warraq-header.png" width="440" alt="Warraq">
	</a>
</h1>

<p align="center">
	<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-3DA639.svg" alt="MIT license"></a>
	<img src="https://img.shields.io/badge/python-3.9%2B-3776AB.svg" alt="Python 3.9+">
	<img src="https://img.shields.io/badge/runs%20offline-no%20upload-2F855A.svg" alt="Runs offline, no upload">
</p>

<p align="center">Turn photos of Arabic exam pages into one clean, small, searchable PDF.</p>

<p align="center"><sub>Runs on your machine. No upload, no account, no watermark, no OCR service reading your students' papers.</sub></p>

<hr>

<p align="center">
	<img src="docs/before-after.jpg" width="880" alt="A phone photo of an exam page, and the cleaned page the tool produced">
</p>

## Contents

- [What it does](#what-it-does)
- [Install](#install)
- [Results](#results)
- [Flags](#flags)
- [Search](#search)
- [FAQ](#faq)
- [Limits](#limits)
- [Demo pages](#demo-pages)
- [Contributing](#contributing)
- [License](#license)
- [العربية](#العربية)

## What it does

Point it at a folder of phone photos of Arabic exam pages and get one PDF back: each page cut out of the photo, straightened, evenly lit, downsampled, and carrying a text layer you can actually search and copy.

```bash
pip install .
warraq exam-photos/ -o exam.pdf
```

One command. No setup, no API key, no network at run time.

<p align="center">
	<img src="docs/terminal.jpg" width="820" alt="A real run over 24 pages">
</p>

Per page, in order:

1. Cut the sheet out of the photo, deskew it with a perspective warp.
2. Fine-correct the angle from the text line profiles.
3. Divide out the paper background, which removes shadows and hotspots.
4. Downsample to 200 dpi and encode as JPEG.
5. OCR with Tesseract (`ara+eng`) to get a box for every word.
6. Write our own invisible text layer, right-to-left, in logical order.

**Windows.** `pip install .` alone is not enough, you need Tesseract:

1. Install from [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki) and tick **Arabic** in the language step.
2. Add the install folder (`C:\Program Files\Tesseract-OCR` by default) to `PATH`.
3. `pip install .`, then `warraq get-ara`.
4. Check it: `warraq doctor`.

Two errors people hit:

| Error | Fix |
| --- | --- |
| `tesseract not found` | Install it, or point at it: `set WARRAQ_TESSERACT=C:\Program Files\Tesseract-OCR\tesseract.exe` |
| `missing language data for: ara` | `warraq get-ara` (downloads to `~/.local/share/warraq/tessdata`, no sudo). On Linux: `sudo apt install tesseract-ocr-ara` |

## Results

Measured on this machine, 4 pages processed in parallel:

| | 24 pages | 4 pages (demo) |
| --- | --- | --- |
| Input | 52.8 MB | 8.8 MB |
| Output | 3.2 MB | 538 KB |
| Smaller by | 16.7x | 16.7x |
| Time | 97 s | 15 s |
| Per page | ~136 KB | ~134 KB |

A single exam page lands at roughly 110-160 KB depending on how much text it carries. Skew corrected on the demo pages: -2.6°, +1.8°, +2.8°, -2.0°.

## Flags

| Flag | What it does | Default |
| --- | --- | --- |
| `-o, --output` | Output PDF path | `exam.pdf` |
| `--dpi` | Resolution kept in the PDF | `200` |
| `--quality` | JPEG quality of the page image | `72` |
| `--lang` | Tesseract languages | `ara+eng` |
| `--psm` | Tesseract page segmentation mode | `3` |
| `--min-conf` | Drop OCR words below this confidence (0-100) | `0` |
| `--page-size` | `auto` follows the photo, `a4` pads each page to A4 | `auto` |
| `--paper-width` | Paper width in mm, used to work out the page dpi | `210` |
| `--no-deskew` | Skip rotation correction | off |
| `--no-crop` | Skip cutting the sheet out of the photo | off |
| `--ltr` | Write the text layer left to right | off (right to left) |
| `--jobs` | Pages processed in parallel | `4` |
| `--keep-temp DIR` | Keep the intermediate images and per-page files | off |
| `--no-download` | Never download language data | off |

Also: `warraq doctor` checks the install, `warraq get-ara` fetches the Arabic language data.

## Search

> **Tesseract writes Arabic backwards.** Its own PDF output stores each word in visual order, which is why so many "searchable" Arabic PDFs cannot be searched: the words are there, reversed, and a search for them finds nothing.
>
> Warraq keeps Tesseract's word boxes and writes the text layer itself, right to left in logical order, with a standard Helvetica font carrying a custom `/ToUnicode` map. The text is invisible (render mode 3), so nothing changes on the page, and no font file has to be embedded.

Verified on [docs/example-warraq.pdf](docs/example-warraq.pdf) with pdfium, the engine inside Chrome:

| Search | Result |
| --- | --- |
| المستشفى | page 2 |
| الإسكندرية | page 2 |
| الاستعمار | page 3 |
| المكتبة | page 1 |
| امتحان مادة اللغة العربية (whole phrase) | pages 1 and 2 |

## FAQ

**Does it work on Windows?** Yes. Install Tesseract from UB Mannheim with Arabic ticked, put it on `PATH`, run `warraq get-ara`. Details under [Install](#install).

**Does it read handwriting?** No. Tesseract does not, and anything claiming otherwise is selling you something else. Printed Arabic only.

**What happens with a 300-page file?** Pages are processed four at a time and memory stays flat, roughly one page per worker. At about 4 seconds a page that is around 20 minutes for 300 pages and roughly 40 MB of output. Use `--jobs` to trade memory for speed.

**Does it upload anything?** No. There is no server, no account and no telemetry. Tesseract runs locally, and the only network call in the whole tool is the optional `warraq get-ara` that downloads language data.

**Search missed a word I can see on the page.** That is the OCR, not the PDF. Try `--psm 4` for single-column pages, or raise `--dpi`. See [Limits](#limits).

**Can I use it for English pages?** Yes, `--lang eng`.

## Limits

- **The OCR is useful, not perfect.** On the demo pages about **85-88% of words** come through and the character error rate is **12-14%**. Search will find most words, not all of them, and anything you copy needs proof-reading. That is Tesseract's ceiling on printed Arabic, not a setting we left off.
- **No handwriting**, as above.
- **Single-column pages**: exams, handouts, summaries. Multi-column tables will scramble.
- **No paid services and no API keys.** Better accuracy later would mean a different model, not a different flag.

## Demo pages

The images in `demo/` are **generated, not anyone's real exam**, on purpose: no student's paper belongs in a public repo.

- `tools/make_demo_pages.py` renders four pages of Arabic exam text with Noto Naskh Arabic, then adds skew, perspective, shadow, uneven light, sensor noise and JPEG artifacts, the same damage a phone photo does.
- `tools/eval_ocr.py` produces the accuracy numbers above by comparing the OCR output against the text the pages were rendered from.

## Contributing

Issues are open at [github.com/LesiaCode/Warraq/issues](https://github.com/LesiaCode/Warraq/issues). If a page came out wrong, open an issue, attach the image with names removed, and say what went wrong.

## License

MIT, see [LICENSE](LICENSE).

<hr>

## العربية

**ورّاق** بياخد صور موبايل لصفحات امتحان ويطلّع منها PDF واحد: الصفحة مقصوصة من الصورة، الميل متعدّل، الإضاءة متساوية، الحجم صغير، والنص العربي جواه **قابل للبحث** فعلاً.

```bash
pip install .
warraq صور-الامتحان/ -o امتحان.pdf
```

- **مفيش رفع ولا حساب ولا واترمارك.** الصور بتفضل على جهازك، والكود مفتوح تقرا كل سطر فيه.
- **الأرقام:** ٢٤ صفحة دخلت ٥٢.٨ ميجا وخرجت ٣.٢ ميجا في ٩٧ ثانية. صفحة واحدة بتخرج في حدود ١١٠–١٦٠ كيلو.
- **البحث:** بيشتغل بمحرك كروم نفسه، كلمات وجُمل كاملة. السبب إن Tesseract بيكتب العربي مقلوب، فورّاق بيكتب طبقة النص بنفسه بالترتيب المنطقي.
- **الحدود بصراحة:** ٨٥–٨٨٪ من الكلمات بتطلع صح، والخط اليدوي مش مدعوم. الأداة للبحث العملي مش للنسخ الدقيق.

التفاصيل الكاملة بالإنجليزي فوق. أي مشكلة تفتح issue على [GitHub](https://github.com/LesiaCode/Warraq/issues).
