#!/usr/bin/env python3
"""Render synthetic Arabic exam pages and degrade them to look like phone photos.

Why synthetic: we must not ship anyone's real exam papers. The page *content* is
exam-style Arabic text written for this demo; the page *look* is simulated
(skew, perspective, shadow, blur, sensor noise, JPEG) so the preprocessing
pipeline has something realistic to fix.

Fonts: Noto Naskh Arabic (SIL Open Font License 1.1).
"""
import os, sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, features
import arabic_reshaper
from bidi.algorithm import get_display

HAS_RAQM = features.check("raqm")   # Pillow built with libraqm does bidi+shaping itself

FONT_DIR = "/usr/share/fonts/truetype/noto"
BODY = os.path.join(FONT_DIR, "NotoNaskhArabic-Regular.ttf")
BOLD = os.path.join(FONT_DIR, "NotoNaskhArabic-Bold.ttf")
S = 1.5                    # render at A4 @ 300 dpi (phone-photo resolution)
W, H = int(1654 * S), int(2339 * S)
MARGIN = int(110 * S)

PAGES = [
    {
        "title": "امتحان مادة اللغة العربية",
        "sub": "الصف الثالث الثانوي - الزمن: ثلاث ساعات - الدرجة الكلية: ثمانون درجة",
        "blocks": [
            ("head", "أولًا: القراءة"),
            ("para", "اقرأ الفقرة الآتية، ثم أجب عن الأسئلة التي تليها:"),
            ("quote", "لم تكن المدرسة وحدها مصدر المعرفة في حياة الإنسان، فقد سبقتها الأسرة، وصاحبتها المكتبة، وواكبتهما وسائل الإعلام الحديثة. وقد أثبتت التجارب أن الطالب الذي يقرأ بانتظام أوسع أفقًا من غيره، وأقدر على التعبير عن رأيه، وأكثر تحملًا لمسؤولية القرار. ولذلك دعت الدراسات الحديثة إلى إعادة النظر في طرق التدريس، وإلى إفساح المجال أمام المتعلم كي يسأل ويجرب ويخطئ ثم يصحح. وليس معنى ذلك أن يتحول المعلم إلى مراقب صامت، بل يبقى هو الدليل الذي يوجه السؤال، ويضبط التجربة، ويقف إلى جانب المتعلم حين يتعثر."),
            ("q", "١. ما الفكرة العامة التي تدور حولها الفقرة؟"),
            ("q", "٢. استخرج من الفقرة كلمة بمعنى «المنهج»، وأخرى مضادة لها في المعنى."),
            ("q", "٣. في قوله «أوسع أفقًا» صورة بيانية. اشرحها، وبيّن أثرها في المعنى."),
            ("q", "٤. ما العلاقة التي أشارت إليها الفقرة بين القراءة والقدرة على اتخاذ القرار؟"),
            ("q", "٥. لماذا رفض الكاتب أن يتحول المعلم إلى مراقب صامت؟"),
            ("q", "٦. ضع عنوانًا آخر مناسبًا للفقرة، لا يزيد على خمس كلمات."),
            ("q", "٧. حدد من الفقرة كلمة جمعًا، وكلمة مفردة جمعها جمع تكسير."),
        ],
    },
    {
        "title": "الورقة الثانية",
        "sub": "امتحان مادة اللغة العربية - الصف الثالث الثانوي",
        "blocks": [
            ("head", "ثانيًا: النحو"),
            ("q", "١. أعرب ما تحته خط في الجملة الآتية: «إنَّ المستشفى الجديدَ قريبٌ من الحيِّ»."),
            ("q", "٢. استخرج من الجملة السابقة اسمًا ممنوعًا من الصرف، وبيّن سبب منعه."),
            ("q", "٣. حوِّل الجملة الآتية إلى أسلوب استفهام: «كان الطلابُ مجتهدين»."),
            ("q", "٤. اضبط بالشكل ما يأتي: «سافر أخي إلى الإسكندرية صباحًا»."),
            ("q", "٥. ما نوع «ما» في قولنا: «ما أجملَ السماءَ»؟ وما إعراب ما بعدها؟"),
            ("q", "٦. اجعل الفعل «يكتب» مرفوعًا في جملة تامة، ثم منصوبًا، ثم مجزومًا."),
            ("q", "٧. عيّن المفعول به الثاني في: «أعطى المعلمُ التلميذَ كتابًا»."),
            ("q", "٨. بيّن نوع «لا» في: «لا طالبَ مهملٌ ناجحٌ»، واذكر حكم اسمها وخبرها."),
            ("q", "٩. استخرج اسم الفاعل واسم المفعول من: «هذا كتابٌ مقروءٌ، وصاحبه كاتبٌ ماهر»."),
            ("head", "ثالثًا: البلاغة"),
            ("q", "١. في قول الشاعر: «والبحرُ يضحكُ من حولي» - ما نوع الصورة؟ وما سر جمالها؟"),
            ("q", "٢. فرّق بين الاستعارة المكنية والتصريحية بمثالين من إنشائك."),
            ("q", "٣. ما الفرق بين الكناية والتعريض؟ مثّل لكل منهما بمثال."),
            ("q", "٤. اذكر ثلاثًا من صور المحسنات البديعية، مع التمثيل."),
        ],
    },
    {
        "title": "الورقة الثالثة",
        "sub": "امتحان مادة اللغة العربية - الصف الثالث الثانوي",
        "blocks": [
            ("head", "رابعًا: الأدب والنصوص"),
            ("para", "قال الشاعر في وصف الاستعمار وما فعله بالأرض:"),
            ("quote", "وطنٌ ينام على الجراحِ، وطائرٌ\nيبكي على غصنٍ تقطّع بالردى\nيا أيها الحلمُ الذي ما زال في\nقلبي صغيرًا، كيف تكبرُ وحدكا"),
            ("q", "١. ما الفكرة التي يعبر عنها البيت الأول؟"),
            ("q", "٢. استخرج من البيتين صورة كلية، واشرح دلالتها."),
            ("q", "٣. ما العاطفة المسيطرة على الشاعر؟ ادعم إجابتك بدليل."),
            ("q", "٤. حدد نوع الأسلوب في «كيف تكبرُ وحدكا»، وبيّن غرضه البلاغي."),
            ("q", "٥. تتبع ظاهرة الحزن في النص، واذكر سببين لها."),
            ("q", "٦. اذكر سمة من سمات مدرسة الديوان ظاهرة في البيتين."),
            ("head", "خامسًا: التعبير"),
            ("q", "اكتب في أحد الموضوعين الآتيين، في حدود عشرة أسطر:"),
            ("q", "أ) التعليم الإلكتروني: فوائده ومخاطره على طالب المرحلة الثانوية."),
            ("q", "ب) دور الأسرة في تشكيل عادة القراءة عند الأبناء."),
        ],
    },
    {
        "title": "الورقة الرابعة",
        "sub": "امتحان مادة اللغة العربية - الصف الثالث الثانوي",
        "blocks": [
            ("head", "سادسًا: أسئلة متابعة"),
            ("q", "١. اذكر ثلاثة أسباب لضعف الحفظ عند الطلاب، كما تراها."),
            ("q", "٢. صحّح الخطأ النحوي في: «إنَّ المجتهدون ناجحون»."),
            ("q", "٣. اكتب فقرة من خمسة أسطر عن مكتبة المدرسة، موظفًا فيها تمييزًا وبدلًا."),
            ("q", "٤. أعرب كلمة «مكتبة» في جملتك السابقة."),
            ("q", "٥. ما الفرق بين التاء المفتوحة والتاء المربوطة؟ مثّل لكل منهما."),
            ("q", "٦. هات من إنشائك جملة فيها همزة قطع، وأخرى فيها همزة وصل."),
            ("q", "٧. بيّن وزن الكلمات الآتية: «مفتاح، استخرج، تعليم»."),
            ("q", "٨. اذكر ثلاثة أخطاء شائعة في كتابة الهمزة المتوسطة، وصححها."),
            ("head", "انتهت الأسئلة"),
            ("para", "راجع إجاباتك قبل تسليم الورقة، ولا تنس كتابة اسمك ورقم جلوسك في المكان المخصص، وتأكد من ترقيم الأسئلة في كراسة الإجابة."),
        ],
    },
]


def shape(txt):
    """Return text ready for PIL. With libraqm we hand over logical Arabic and let
    Raqm do bidi + shaping; without it we pre-shape with arabic_reshaper + bidi."""
    if HAS_RAQM:
        return txt
    return get_display(arabic_reshaper.reshape(txt))


RT = dict(direction="rtl", language="ar") if HAS_RAQM else {}


def tw(draw, txt, font):
    return draw.textlength(shape(txt), font=font, **RT)


def put(draw, xy, txt, font, fill, anchor):
    draw.text(xy, shape(txt), font=font, fill=fill, anchor=anchor, **RT)


def wrap(draw, txt, font, max_w):
    words = txt.split()
    lines, cur = [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if tw(draw, t, font) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def render_page(spec, idx, total):
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(BOLD, int(62 * S))
    f_sub = ImageFont.truetype(BODY, int(34 * S))
    f_head = ImageFont.truetype(BOLD, int(44 * S))
    f_body = ImageFont.truetype(BODY, int(38 * S))
    lh, lh_q = int(52 * S), int(50 * S)
    max_w = W - 2 * MARGIN

    y = MARGIN
    put(d, (W - MARGIN, y), spec["title"], f_title, 0, "ra")
    y += int(82 * S)
    put(d, (W - MARGIN, y), spec["sub"], f_sub, 40, "ra")
    y += int(60 * S)
    d.line([(MARGIN, y), (W - MARGIN, y)], fill=0, width=4)
    y += int(46 * S)

    for kind, text in spec["blocks"]:
        if kind == "head":
            f, gap, fill, step = f_head, int(26 * S), 0, lh
        elif kind == "quote":
            f, gap, fill, step = f_body, int(20 * S), 25, lh_q
        else:
            f, gap, fill, step = f_body, int(18 * S), 0, lh
        for line in wrap(d, text, f, max_w - (60 if kind == "quote" else 0)):
            x = W - MARGIN - (60 if kind == "quote" else 0)
            put(d, (x, y), line, f, fill, "ra")
            y += step
        y += gap

    foot = f"صفحة {idx} من {total}"
    put(d, (W - MARGIN, H - MARGIN + int(10 * S)), foot, f_sub, 70, "ra")
    put(d, (MARGIN, H - MARGIN + int(10 * S)), "امتحان اللغة العربية", f_sub, 70, "la")
    return img


def degrade(img, seed):
    """Simulate a phone photo of a paper sheet on a desk."""
    rnd = np.random.default_rng(seed)
    a = np.asarray(img, dtype=np.float32) / 255.0
    h, w = a.shape

    # desk background around the sheet
    pad = 90
    canvas = np.full((h + 2 * pad, w + 2 * pad), 0.28, dtype=np.float32)
    canvas[pad:pad + h, pad:pad + w] = a
    # soften the paper edge
    canvas = cv2.GaussianBlur(canvas, (0, 0), 1.2)
    h, w = canvas.shape

    # uneven lighting + a shadow band from the hand/phone
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    light = 1.0 - 0.30 * np.clip(((xx / w - 0.15) ** 2 + (yy / h - 0.1) ** 2) * 1.9, 0, 1)
    band = 1.0 - 0.30 * np.exp(-((xx - 0.12 * w) ** 2) / (2 * (0.16 * w) ** 2))
    canvas = canvas * light * band

    # perspective + rotation
    def pt(jx, jy):
        return [w * jx + rnd.uniform(-0.02, 0.02) * w, h * jy + rnd.uniform(-0.02, 0.02) * h]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([pt(0.02, 0.015), pt(0.98, 0.02), pt(0.975, 0.985), pt(0.025, 0.98)])
    M = cv2.getPerspectiveTransform(src, dst)
    canvas = cv2.warpPerspective(canvas, M, (w, h), borderValue=0.28,
                                 flags=cv2.INTER_CUBIC)
    ang = rnd.uniform(1.8, 3.6) * (1 if seed % 2 == 0 else -1)
    R = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
    canvas = cv2.warpAffine(canvas, R, (w, h), borderValue=0.28, flags=cv2.INTER_CUBIC)

    # sensor blur + noise
    canvas = cv2.GaussianBlur(canvas, (0, 0), rnd.uniform(0.6, 1.1))
    canvas = canvas + rnd.normal(0, 0.022, canvas.shape).astype(np.float32)
    out = np.clip(canvas * 255, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    total = len(PAGES)
    for i, spec in enumerate(PAGES, start=1):
        clean = render_page(spec, i, total)
        clean.save(os.path.join(outdir, f"clean_{i:02d}.png"))
        photo = degrade(clean, seed=i * 7)
        p = os.path.join(outdir, f"IMG_{20261229 + i}_{i:02d}.jpg")
        photo.convert("RGB").save(p, quality=88, subsampling=1)
        print(p, os.path.getsize(p) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "demo/input")
