# Warraq
Turn photos of Arabic exam pages into one clean, small, searchable PDF

![before and after](docs/before-after.jpg)

## ليه مش CamScanner

- **الصور مبتسيبش جهازك.** مفيش رفع لسيرفر، مفيش حساب تفتحه، مفيش واترمارك على الورق.
- **مفيش حد بيقرا امتحاناتك**، لا إحنا ولا غيرنا. الأداة شغالة على جهازك، ولو النت فصل بتكمّل عادي.
- **الكود كله مفتوح**، تقدر تقرا كل سطر قبل ما تحط فيه ورقة طالب.

## أمر واحد

```bash
pip install .
warraq exam-photos/ -o exam.pdf
```

![terminal](docs/terminal.jpg)

بتاخد فولدر صور وتطلّع PDF واحد. مفيش إعداد، مفيش مفتاح مدفوع، مفيش إنترنت وقت التشغيل.

## إيه اللي بيحصل جوه

1. **قص الورقة** من الصورة (الترابيزة حوالين الورقة بتتشال).
2. **تصحيح الميل** بمصفوفة دوران، وضبط دقيق بخطوط النص.
3. **توحيد الإضاءة** (الظل والبقع بتتقسم على خلفية الورقة).
4. **تصغير لـ200 نقطة/بوصة** وتنضيف، وبعدين JPEG بجودة ٧٢.
5. **OCR** بـTesseract (`ara+eng`) بيطلّع مكان كل كلمة.
6. **كتابة طبقة النص** بترتيب منطقي من اليمين للشمال، مخفية ورا الصورة.

## الحاجة اللي بتفرق: البحث

> **Tesseract بيكتب العربي مقلوب.** مخرج Tesseract نفسه بيخزّن الكلمات بترتيب بصري معكوس، فكل PDF عربي "قابل للبحث" بيتعمل بالطريقة المعتادة بيطلع غير قابل للبحث فعليًا: الكلمات موجودة لكن مقلوبة، والبحث ما بيلاقيش حاجة.
>
> ورق بيكتب طبقة النص بنفسه: خط Helvetica قياسي مع `/ToUnicode` مخصص، والنص بيتحط من اليمين للشمال بترتيب منطقي، ومخفي (render mode 3). النتيجة إن البحث والنسخ بيشتغلوا صح، ومن غير أي ملف خط مضمّن، فحجم النص شبه صفر.

جرّب بنفسك على [docs/example-warraq.pdf](docs/example-warraq.pdf)، بمحرك pdfium (نفس محرك كروم):

| الكلمة | النتيجة |
|---|---|
| المستشفى | صفحة ٢ |
| الإسكندرية | صفحة ٢ |
| الاستعمار | صفحة ٣ |
| المكتبة | صفحة ١ |
| «امتحان مادة اللغة العربية» | صفحتين |

## الأرقام

**دفعة ٢٤ صفحة** (صور موبايل ٢.٢ ميجا للصفحة، معالجة ٤ صفحات على التوازي):

| | |
|---|---|
| الداخل | ٥٢.٨ ميجا |
| الخارج | ٣.٢ ميجا (١٦.٧× أصغر) |
| الوقت | ٩٧ ثانية (≈٤ ثواني للصفحة) |
| كلمات اتقرأت | ٣٧١٢ |

**الملف التجريبي** ([docs/example-warraq.pdf](docs/example-warraq.pdf)): ٤ صفحات، ٨.٨ ميجا دخلت و٥٣٨ كيلو خرجت، في ١٥ ثانية، حوالي ١٣٤ كيلو للصفحة.

يعني صفحة امتحان واحدة بتخرج في حدود ١١٠–١٦٠ كيلو حسب كمية النص.

## ويندوز

`pip install .` لوحده مش كفاية، محتاج Tesseract:

1. نزّل الـinstaller من [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki)، وعلّم على **Arabic** في خطوة اختيار اللغات.
2. ضيف مجلد التسطيب (الافتراضي `C:\Program Files\Tesseract-OCR`) على `PATH`.
3. `pip install .` وبعدها `warraq get-ara`.
4. اتأكد: `warraq doctor`.

## لو حصلت مشكلة

**`tesseract not found`**، مش على الـPATH. سطّبه من فوق، أو قول للأداة مكانه:

```bash
set WARRAQ_TESSERACT=C:\Program Files\Tesseract-OCR\tesseract.exe   # ويندوز
export WARRAQ_TESSERACT=/opt/homebrew/bin/tesseract                  # ماك
```

**`missing language data for: ara`**، بيانات العربي مش موجودة. أمر واحد بيحلّها من غير sudo:

```bash
warraq get-ara
```

بينزّلها في `~/.local/share/warraq/tessdata`. على لينكس تقدر كمان `sudo apt install tesseract-ocr-ara`.

**البحث مش لاقي كلمة معينة**، ده حد OCR مش خطأ في الملف. جرّب `--psm 4` لو الصفحة عمود واحد، وشوف «الحدود» تحت.

## الخيارات

```bash
warraq imgs/ -o out.pdf --dpi 150     # ملف أصغر، جودة أقل
warraq imgs/ -o out.pdf --quality 60  # ضغط JPEG أقوى
warraq imgs/ -o out.pdf --page-size a4
warraq imgs/ -o out.pdf --no-deskew
warraq imgs/ -o out.pdf --psm 4
warraq imgs/ -o out.pdf --keep-temp work/   # يسيب الصور الوسيطة للمراجعة
warraq doctor                          # فحص التسطيب
warraq get-ara                         # تنزيل بيانات اللغة
```

## الحدود، بصراحة

- **مش مثالي في قراءة النص.** على صفحات الاختبار المرفقة، حوالي **٨٥–٨٨٪ من الكلمات** بتطلع صح، ونسبة خطأ الحروف **١٢–١٤٪**. يعني البحث بيلاقي أغلب الكلمات مش كلها، والنص المنسوخ محتاج مراجعة قبل ما تعتمد عليه. ده سقف Tesseract في العربي المطبوع، مش سقف الأداة.
- **الخط اليدوي مش مدعوم.** Tesseract مش بيقراه، وأي حد يقولك غير كده بيبيعلك حاجة تانية.
- **صفحات عمود واحد** (امتحانات، ملازم، ملخصات). الجداول متعددة الأعمدة هتتلخبط.
- مفيش أي خدمة مدفوعة ولا مفتاح API، ولو عايز دقة أعلى بعدين ده موديل تاني مش إعداد تاني.

## صفحات الاختبار في الريبو

الصور في `demo/` **مولّدة، مش امتحانات حد حقيقية**، عن قصد: مفيش ورقة طالب حقيقية تتشحن في ريبو عام.

- `tools/make_demo_pages.py` بيرسم ٤ صفحات نص عربي بخط Noto Naskh Arabic، وبعدين بيزوّد عليها ميل ودوران وظل وإضاءة وحشة وضوضاء كاميرا وضغط JPEG، يعني نفس اللي بيحصل لما حد يصوّر ورقة بالموبايل.
- `tools/eval_ocr.py` بيحسب أرقام الدقة فوق بمقارنة ناتج الـOCR بالنص الأصلي اللي الصفحات اترسمت منه.

## المتطلبات

Python ٣.٩+ · Tesseract ٤ أو ٥ · بيانات اللغة العربية · opencv-python-headless, Pillow, numpy, pikepdf.

## المساهمة

الـissues مفتوحة: [github.com/LesiaCode/Warraq/issues](https://github.com/LesiaCode/Warraq/issues). لو عندك صفحة امتحان فشلت معاها الأداة، ارفعها في issue (اشطب الأسماء الأول) وقول إيه اللي طلع غلط.

## الترخيص

MIT، شوف [LICENSE](LICENSE).

---

## English

Warraq takes a folder of phone photos of Arabic exam pages and gives you one PDF that is straight, evenly lit, small, and actually searchable in Arabic.

```bash
pip install .
warraq exam-photos/ -o exam.pdf
```

No setup, no paid keys, no network at run time, and nothing leaves your machine: no upload, no account, no watermark.

Each page is cut out of the photo, deskewed, lit evenly, downsampled to 200 dpi and JPEG-compressed, then OCR'd with Tesseract (`ara+eng`). The text layer is written by Warraq itself, in logical right-to-left order, using a standard Helvetica font with a custom `/ToUnicode` map. That is the part that matters: Tesseract's own PDF output stores Arabic in visual order, so those files look searchable but are not. Warraq's output searches and copies correctly, with no embedded font file.

Measured on 24 generated phone-style pages: 52.8 MB in, 3.2 MB out (16.7x smaller), 97 seconds (about 4 s per page with 4 pages in parallel). On the 4-page demo in [docs/example-warraq.pdf](docs/example-warraq.pdf): 8.8 MB to 538 KB in 15 seconds. Arabic search verified with pdfium (Chrome's engine), single words and full phrases.

Accuracy is useful, not perfect: about 85-88% of words recovered, 12-14% character error rate on the demo pages. Printed Arabic only, single-column pages, no handwriting. Expect to proof-read what you copy out.

Windows: install Tesseract from [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki) with Arabic selected, put it on `PATH`, then `warraq get-ara` and `warraq doctor`.

The demo pages are generated, not anyone's real exam. Requires Python 3.9+, Tesseract 4 or 5, and Arabic language data. MIT licensed.
