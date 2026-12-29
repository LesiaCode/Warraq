# Warraq
Turn photos of Arabic exam pages into one clean, small, searchable PDF

![before and after](docs/before-after.jpg)

## ورق — صور الامتحانات تتحول لـPDF نضيف وصغير وبيدور فيه بالعربي

بتصوّر صفحات امتحان بالموبايل، والأداة بتطلّعلك ملف PDF واحد: الصفحة متعدّلة الميل، الإضاءة متساوية، الحجم صغير، والنص العربي جواه **قابل للبحث** فعلاً.

```bash
pip install .
warraq صور-الامتحان/ -o امتحان.pdf
```

أمر واحد. مفيش إعداد، مفيش مفتاح مدفوع، مفيش إنترنت وقت التشغيل.

**مثال حقيقي في الريبو:** [docs/example-warraq.pdf](docs/example-warraq.pdf) — ٤ صفحات دخلت كصور موبايل (٨.٨ ميجا) وخرجت ٥٣٨ كيلو، حوالي ١٣٤ كيلو للصفحة، يعني **١٦.٧× أصغر**، في ١٥ ثانية.

### البحث شغال إزاي

النص العربي في الـPDF بيتخزن مخفي ورا الصورة، فبتقدر تحدّد وتنسخ وتدوّر. جرّبنا البحث بمحرك pdfium (نفس محرك كروم) على الملف المرفق:

| الكلمة | النتيجة |
|---|---|
| المستشفى | صفحة ٢ |
| الإسكندرية | صفحة ٢ |
| الاستعمار | صفحة ٣ |
| المكتبة | صفحة ١ |
| «امتحان مادة اللغة العربية» | صفحتين |

### إيه اللي بيحصل جوه

1. **قص الورقة** من الصورة (الترابيزة حوالين الورقة بتتشال).
2. **تصحيح الميل** بمصفوفة دوران + ضبط دقيق بخطوط النص.
3. **توحيد الإضاءة** (الظل والبقع بتتقسم على خلفية الورقة).
4. **تصغير لـ200 نقطة/بوصة** وتنضيف، وبعدين JPEG بجودة ٧٢.
5. **OCR** بـTesseract (`ara+eng`) بيطلّع مكان كل كلمة.
6. **كتابة طبقة النص** بنفسنا بترتيب منطقي من اليمين للشمال، مخفية (render mode 3).

الخطوة الأخيرة هي الفرق الحقيقي: مخرج Tesseract نفسه بيكتب العربي بترتيب بصري مقلوب، فالملفات اللي بتطلع منه بتبقى "قابلة للبحث" على الورق بس. إحنا بنكتب الطبقة بأنفسنا، فالبحث والنسخ بيشتغلوا صح، ومن غير أي ملف خط مضمّن.

### أوامر مفيدة

```bash
warraq doctor                       # يتأكد إن tesseract والعربي متسطّبين
warraq get-ara                      # ينزّل بيانات اللغة العربية (من غير sudo)
warraq imgs/ -o out.pdf --dpi 150    # ملف أصغر
warraq imgs/ -o out.pdf --quality 60 # ضغط أقوى
warraq imgs/ -o out.pdf --page-size a4
warraq imgs/ -o out.pdf --no-deskew
warraq imgs/ -o out.pdf --keep-temp work/   # يسيب الصور الوسيطة
```

`--psm` بيتبعت لـTesseract زي ما هو (الافتراضي ٣). جرّب `--psm 4` لو الصفحة عمود واحد بس.

### الحدود، بصراحة

- **مش مثالي في قراءة النص.** على صفحات الاختبار المرفقة، حوالي **٨٥–٨٨٪ من الكلمات** بتطلع صح، ونسبة خطأ الحروف **١٢–١٤٪**. يعني البحث بيلاقي أغلب الكلمات، بس مش كلها، والنص المنسوخ محتاج مراجعة قبل ما تعتمد عليه. ده سقف Tesseract في العربي المطبوع مش سقف الأداة.
- **الخط اليدوي مش مدعوم.** Tesseract مش بيقرأه، وأي حد يقولك غير كده بيبيعلك حاجة تانية.
- **النسخة دي للعربي المطبوع** بصفحات عمود واحد (امتحانات، ملازم، ملخصات).
- مفيش أي خدمة مدفوعة ولا مفتاح API. لو حبيت دقة أعلى بعدين، ده موضوع تاني ومحتاج موديل مختلف.

### صفحات الاختبار في الريبو

صور الاختبار اللي في `demo/` **مولّدة، مش امتحانات حد حقيقية**، عن قصد: مفيش ورقة طالب حقيقية تتشحن في ريبو عام. `tools/make_demo_pages.py` بيرسم ٤ صفحات نص عربي بخط Noto Naskh Arabic، وبعدين بيزوّد عليها ميل ودوران وظل وإضاءة وحشة وضوضاء كاميرا وضغط JPEG — يعني نفس اللي بيحصل لما حد يصوّر ورقة بالموبايل. والأرقام فوق كلها من الصفحات دي، و`tools/eval_ocr.py` بيحسبها بقارنة الناتج بالنص الأصلي اللي اترسمت منه.

### المتطلبات

- Python ٣.٩+
- Tesseract ٤ أو ٥ (`apt install tesseract-ocr` أو `brew install tesseract`)
- بيانات اللغة العربية (`warraq get-ara` بتنزّلها لوحدها، أو `apt install tesseract-ocr-ara`)
- الحزم: opencv-python-headless, Pillow, numpy, pikepdf

### الترخيص

MIT — شوف [LICENSE](LICENSE).

---

## English

Warraq takes a folder of phone photos of Arabic exam pages and gives you one PDF that is straight, evenly lit, small, and actually searchable in Arabic.

```bash
pip install .
warraq exam-photos/ -o exam.pdf
```

One command, no setup, no paid keys, no network at run time.

**What it does per page:** cuts the sheet out of the photo, corrects the skew, flattens the lighting, downsizes to 200 dpi and JPEG quality 72, runs Tesseract OCR (`ara+eng`), then writes its own invisible text layer in logical right-to-left order.

That last step matters. Tesseract's built-in PDF output stores Arabic in visual order, so the resulting PDFs look searchable but are not. Warraq builds the text layer itself with a custom `/ToUnicode` map on a standard Helvetica font, so search and copy-paste work and no font file has to be embedded.

**Measured on the four demo pages** (synthetic phone photos, 2.2 MB each):

- 8.8 MB in, 538 KB out (16.7x smaller, ~134 KB per page)
- 15 seconds for 4 pages
- skew corrected: -2.6°, +1.8°, +2.8°, -2.0°
- Arabic search verified with pdfium (Chrome's engine): single words and a full phrase both return hits
- OCR accuracy: about 85-88% of words recovered, 12-14% character error rate

**Limits, stated plainly:** the OCR is useful, not perfect. Printed Arabic only, single-column pages, no handwriting. Expect to proof-read anything you copy out.

The demo pages in `demo/` are generated, not anyone's real exam: `tools/make_demo_pages.py` renders Arabic exam-style text with Noto Naskh Arabic and then adds skew, perspective, shadow, blur, noise and JPEG artifacts. `tools/eval_ocr.py` computes the accuracy numbers against the text the pages were rendered from.

Requires Python 3.9+, Tesseract 4 or 5, and the Arabic language data (`warraq get-ara` fetches it without sudo). MIT licensed.
