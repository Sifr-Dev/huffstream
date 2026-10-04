<div dir="rtl" align="right">

# قياسات الأداء

[English](../benchmarks.md) | **العربية**

قِيست على مجموعة نصية حقيقية: كل ترويسات C تحت `/usr/include`، مرتبة بالمسار
وموصولة حتى بلغ المدخل 65 MiB.

- **المدخل:** 68,157,440 بايتًا من 7,167 ملف ترويسة.
- **المضغوط:** 10,635,641 بايتًا بـ `gzip -9`، بنسبة 84.4%.
- **المخرج:** مُهمَل بـ `> /dev/null`.
- **الطريقة:** خمس تشغيلات لـ `/usr/bin/time -f "%e %M"`، ويُبلَّغ عن الأفضل
  والوسيط. مخزن الصفحات دافئ. ورُفع حد المخرج إلى 100,000,000 بايت لأن المدخل
  أكبر من الافتراضي 64 MiB.
- **الجهاز:** AMD Ryzen 7 7435HS، 8 أنوية و16 خيطًا، 15 GiB RAM،
  Linux 7.3.6-zen1-1-zen. `rustc 1.100.0`، ملف الإصدار.
- **المرجع:** `gzip 1.15`، الذي يفكّ الضغط بـ zlib.

| المفكّك | الأفضل | الوسيط | ذروة RSS | الإنتاجية (الأفضل) |
|---|---|---|---|---|
| `sifr-inflate` | 1.71 s | 1.74 s | 79 MB | 38.0 MiB/s |
| `gzip -dc` (zlib) | 0.09 s | 0.09 s | 2.5 MB | 722 MiB/s |

المفكّك أبطأ نحو 19 مرة من zlib على هذه المجموعة. الفجوة هي كلفة التصميم: بحث
خطي في جدول شيفرات معياري عن كل رمز Huffman، بلا جدول بحث، وفحوص حول كل كتابة
مخرج. كُتب المفكّك للتدقيق والتحقق الصارم، لا للإنتاجية.

ذروة RSS البالغة 79 MB هي العضو المضغوط زائد المخرج المفكوك زائد حمل صغير. تبثّ
zlib عبر نافذة ثابتة وتُبقي 2.5 MB فقط مقيمة. وقُورن المخرج بملف المصدر فكان
مطابقًا بايتًا ببايت.

يبلّغ `/usr/bin/time` بأجزاء من مئة من الثانية، فرقم `gzip` يحمل نحو ±0.005 s من
خطأ الدقة. ورقما 1.71 s و1.74 s لـ `sifr-inflate` مستقران عبر التشغيلات الخمس.

## إعادة الإنتاج

تُولَّد المجموعة من ترويسات النظام، فتعتمد البايتات الدقيقة على حزم سلسلة الأدوات
المثبّتة. على هذا الجهاز كانت بصمة المدخل
`0462db66022b917abe829e8a58b1d4bc7a2d919f79420abfe99cd224c6096c41`.

```sh
export TMPDIR=/home/sifr/.cache/huffstream-tmp
mkdir -p "$TMPDIR/bench"
python3 - <<'PY'
import pathlib
root = pathlib.Path("/usr/include")
target = 65 * 1024 * 1024
out = pathlib.Path("/home/sifr/.cache/huffstream-tmp/bench/corpus.txt")
written = 0
files = 0
with out.open("wb") as fh:
    for path in sorted(root.rglob("*.h")):
        if written >= target:
            break
        try:
            data = path.read_bytes()
        except OSError:
            continue
        take = data[: target - written]
        fh.write(take)
        written += len(take)
        files += 1
print(files, written)
PY
gzip -9 -c "$TMPDIR/bench/corpus.txt" > "$TMPDIR/bench/corpus.txt.gz"
for i in 1 2 3 4 5; do
  /usr/bin/time -f "%e %M" ./target/release/sifr-inflate \
    --max-output 100000000 "$TMPDIR/bench/corpus.txt.gz" - > /dev/null
done
for i in 1 2 3 4 5; do
  /usr/bin/time -f "%e %M" gzip -dc "$TMPDIR/bench/corpus.txt.gz" > /dev/null
done
./target/release/sifr-inflate --max-output 100000000 \
  "$TMPDIR/bench/corpus.txt.gz" - | cmp - "$TMPDIR/bench/corpus.txt" \
  && echo byte-identical
```

</div>
