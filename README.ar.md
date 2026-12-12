<div align="center">

<p align="center"><img src="assets/brand/product.svg" alt="huffstream" width="64" height="64"></p>

# huffstream

```text
█   █ █   █ █████ █████  ████ █████ ████  █████  ███  █   █
█   █ █   █ █     █     █       █   █   █ █     █   █ ██ ██
█████ █   █ ████  ████   ███    █   ████  ████  █████ █ █ █
█   █ █   █ █     █         █   █   █  █  █     █   █ █   █
█   █  ███  █     █     ████    █   █   █ █████ █   █ █   █
```

**مفكّك ضغط DEFLATE (RFC 1951) وgzip (RFC 1952) بلغة Rust، بلا اعتماديات خارجية وبحدود صريحة للمدخل والمخرج.**

</div>

<p align="center">
  <strong>العربية</strong> · <a href="README.md">English</a>
</p>

<div dir="rtl" align="right">

يفكّ huffstream عضو gzip واحدًا بمفكّك مكتوب من المواصفات مباشرة. لا يعتمد على
zlib ولا يجلب أي حزمة Rust خارجية، ويرفض كل مدخل أو مخرج يتجاوز حدًا تضبطه. استخدمه
حين تحتاج مفكّكًا صغيرًا يمكن تدقيقه في جلسة واحدة، أو حين تريد فك ضغط صارمًا
يرفض البيانات التالفة أو المقطوعة أو المتجاوزة للحدود بدل أن يخمّن. إنه مكتبة
مرجعية، وليس بديلًا عن zlib حين تكون السرعة هي المعيار.

اسم الحزمة والأمر `huffstream`، واسم المستودع huffstream. وهو غير منشور على
crates.io.

## ما الذي يفكّه

- عضو gzip واحد كامل (RFC 1952)، مع كتل DEFLATE المخزّنة وHuffman الثابتة
  والديناميكية (RFC 1951).
- عدة كتل في العضو نفسه، وآخر كتلة يحددها العلم `BFINAL`.
- مطابقات رجوع تتداخل مع ناتجها.
- حقول الترويسة الاختيارية `FEXTRA` و`FNAME` و`FCOMMENT` و`FHCRC`.
- قيمتا CRC-32 وISIZE من ذيل gzip.

يرفض الأعلام المحجوزة في ترويسة gzip، والأشجار المتجاوزة السعة، والأشجار الناقصة
إلا شيفرة واحدة بعرض بت واحد كما تسمح RFC 1951 (مع شجرة مسافات فارغة في كتلة لا
تحتوي مطابقات)، والرموز 286 و287 و30 و31، والترويسات والحمولات والذيول المقطوعة،
وFHCRC أو CRC-32 أو ISIZE غير الصحيحة، والبايتات الزائدة، والعضو الثاني. سياسة
الأشجار بالتفصيل في [docs/architecture.md](docs/architecture.md).

## ما لا يفعله عمدًا

- لا ضاغط. هذا مفكّك فقط.
- لا يدعم حاوية zlib (RFC 1950) ولا أرشيفات zip ولا الكشف التلقائي عن تيار
  DEFLATE خام. ترويسة gzip مطلوبة.
- لا وضع متعدد الأعضاء. يقبل عضوًا واحدًا فقط، وهذا يختلف عن `gzip -d` مع
  الملفات المتسلسلة.
- لا فك ضغط تدريجي بنافذة محدودة. يُحتفظ بالمدخل والمخرج كاملين في الذاكرة قبل
  كتابة أي شيء.
- لا مجموع اختباري غير CRC-32 وISIZE، ولا مصادقة للبيانات.
- لا تلغيم موجّه بالتغطية في كل دفعة. أداة الطفرات حتمية ومحدودة.
- لا عزل، ولا حدّ لزمن المعالج، ولا ادعاء بزمن ثابت.

## الحدود

| الخيار | الافتراضي | المعنى |
|---|---|---|
| `--max-input <بايت>` | 64 ميبيبايت | أكبر عضو مضغوط يُقرأ من ملف أو من الإدخال القياسي |
| `--max-output <بايت>` | 64 ميبيبايت | أكبر ناتج مفكوك يُنتج |

القارئ نفسه يعالج الملف المسمّى والإدخال القياسي، فكلاهما يخضع لحد واحد للمدخل
المضغوط. يتوقف القارئ عند الحد ويقرأ بايتًا إضافيًا واحدًا ليميّز العضو الذي
ينتهي عند الحد تمامًا من التيار الأكبر، ولا يحفظ بقية التيار. تُفحص كل نسخة مخزّنة
وكل حرف وكل مطابقة قبل التخصيص. ولا يظهر ناتج جزئي عند الفشل لأن الواجهة لا تكتب
إلا بعد نجاح فحصي CRC-32 وISIZE.

العضو الأكبر من 64 ميبيبايت مضغوطًا أو مفكوكًا يحتاج رفع الحدين. واستهلاك الذاكرة
يقارب حجم المضغوط زائد حجم المفكوك: نحو 79 ميغابايت في عيّنة القياس أدناه. التفاصيل
في [docs/limits.md](docs/limits.md).

## الأداء

قِيس الأداء على 65 ميبيبايت من ترويسات C جُمعت من `/usr/include` وضُغطت بـ `gzip -9`
إلى 10,635,641 بايت، مع تجاهل الناتج، وأفضل خمس تشغيلات على معالج AMD Ryzen 7 7435HS
بعد إحماء ذاكرة الصفحات:

| المفكّك | الوقت | ذروة الذاكرة | الإنتاجية |
|---|---|---|---|
| `huffstream` (release) | 1.71 ثانية | 79 ميغابايت | 38.0 ميبيبايت/ثانية |
| `gzip -dc` (zlib 1.15) | 0.09 ثانية | 2.5 ميغابايت | 722 ميبيبايت/ثانية |

المفكّك أبطأ من zlib بنحو 19 مرة في هذه المجموعة. يبحث عن كل رمز خطيًا في جدول
أكواد قياسي ويتحقق من كل كتابة. هذا هو الثمن مقابل مفكّك صغير يُقرأ من أوله إلى
آخره. الناتج مطابق للملف الأصلي بايتًا ببايت. عيّنة القياس وطريقتها في
[docs/benchmarks.md](docs/benchmarks.md).

## التثبيت

```sh
git clone https://github.com/Sifr-Dev/huffstream.git
cd huffstream
cargo build --release --locked
```

الملف التنفيذي هو `./target/release/huffstream`، و`cargo install --path .`
يضعه في `PATH`. لا تحتاج Python 3 إلا لأدوات المقارنة التفاضلية والتوافق.

## البدء السريع

```console
$ printf 'huffstream reads gzip with no zlib.\n' > sample.txt
$ gzip -9 -c sample.txt > sample.txt.gz
$ ./target/release/huffstream sample.txt.gz
huffstream reads gzip with no zlib.

$ ./target/release/huffstream sample.txt.gz out.bin
$ cmp sample.txt out.bin && echo identical
identical

$ cat sample.txt.gz | ./target/release/huffstream -
huffstream reads gzip with no zlib.

$ ./target/release/huffstream --max-output 10 sample.txt.gz -
huffstream: output exceeds limit of 10 bytes
$ echo $?
1
```

الوسيط الأخير هو ملف الإخراج، والرمز `-` يعني الإخراج القياسي. وإذا لم يُذكر ملف
إخراج فالناتج يذهب إلى الإخراج القياسي. رموز الخروج: `0` للنجاح، و`1` للبيانات
التالفة أو المقطوعة أو التي تفشل في المجموع الاختباري أو تتجاوز حدًا، و`2` لخطأ في
الاستخدام أو في الإدخال والإخراج. وإغلاق أنبوب الإخراج خروج مبكر عادي.

## المكتبة

```rust
use sifr_inflate::{decompress_gzip, decompress_gzip_reader, inflate_raw};

let plain = decompress_gzip(&member, 64 * 1024 * 1024)?;
let plain = decompress_gzip_reader(reader, 64 * 1024 * 1024, 64 * 1024 * 1024)?;
let (plain, compressed_bytes_used) = inflate_raw(&raw_deflate, 64 * 1024 * 1024)?;
```

الدوال الثلاث تعيد `Result<_, String>`. تصف السلسلة مخالفة التنسيق ولا تحتوي على
أي بايت من الحمولة المضغوطة.

## التحقق

```sh
cargo test --all-targets --locked
cargo test --test fuzz --locked -- 100000
python3 tests/differential.py target/debug/huffstream
python3 tests/conformance.py target/debug/huffstream --count 300
cargo clippy --all-targets --locked -- -D warnings
cargo fmt -- --check
```

النتائج الحالية:

- نجح 14 اختبار Cargo: 11 اختبارًا للمكتبة و3 للواجهة.
- اكتملت 100,000 حالة طفرة حتمية بلا أي panic.
- طابقت 95 حالة مولّدة بـ zlib و15 شجرة Huffman مبنية يدويًا ما يقوله zlib.
- طابقت 36 حالة تالفة أو مقطوعة و1,000 طفرة ببذرة ثابتة حكم المرجع.
- نجحت 23 حالة توافق مسمّاة، تشمل كل أنواع الكتل والكتل المتعددة والحقول
  الاختيارية وCRC-32 وISIZE غير الصحيحين والقطع والبايتات الزائدة وحدّ الإخراج.
- رُفضت 683 بادئة قطع صارمة عند المفكّك وعند zlib معًا.
- طابقت 600 حالة مولّدة بايتًا ببايت: 300 من Python zlib و300 من `gzip` النظام.

البنية في [docs/architecture.md](docs/architecture.md)، وأدلة التوافق في
[docs/verification.md](docs/verification.md)، والحدود في
[docs/limits.md](docs/limits.md)، والأزمنة في
[docs/benchmarks.md](docs/benchmarks.md)، وتغييرات العقد في
[CHANGELOG.md](CHANGELOG.md). ويبني CI كذلك بـ AddressSanitizer وMemorySanitizer
ويشغّل Miri. والمستندات نفسها بالعربية في [docs/ar/](docs/ar/).

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="assets/brand/lockup-horizontal-light.svg"><img src="assets/brand/lockup-horizontal-dark.svg" alt="Sifr" width="240"></picture><br><sub><a href="https://sifr.is-a.dev/p/huffstream/">huffstream</a> · part of <a href="https://sifr.is-a.dev">Sifr</a> · <a href="assets/brand/README.md">Brand assets</a></sub></p>

## الترخيص

MIT. حقوق النشر (c) 2026 Mohamed Salahy. انظر [LICENSE](LICENSE).

</div>
