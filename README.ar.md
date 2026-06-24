<div align="center">

<img src="assets/banner.svg" alt="huffstream: مفكّك gzip وDEFLATE" width="100%">

# huffstream

```text
█   █ █   █ █████ █████  ████ █████ ████  █████  ███  █   █
█   █ █   █ █     █     █       █   █   █ █     █   █ ██ ██
█████ █   █ ████  ████   ███    █   ████  ████  █████ █ █ █
█   █ █   █ █     █         █   █   █  █  █     █   █ █   █
█   █  ███  █     █     ████    █   █   █ █████ █   █ █   █
```

**مفكّك DEFLATE (RFC 1951) وgzip (RFC 1952) بلغة Rust، بلا اعتماديات.**

</div>

<p align="center">
  <strong>العربية</strong> · <a href="README.md">English</a>
</p>

<div dir="rtl" align="right">

فكّ ضغط ملفات `.gz` بمفكّك مكتوب من المواصفات (RFC) مباشرة، بلا zlib وبلا
اعتماديات. يتحقق من كل بنية يعرّفها التنسيق، ويرفض المدخلات والمخرجات التي تتجاوز
حدودًا تضبطها أنت.

استخدمه حين تريد فك ضغط gzip بصرامة وقابلية للمراجعة. وهو أبطأ من zlib بنحو عشر
مرات في ملف بحجم 65 ميبيبايت (0.64 ثانية مقابل 0.07)، فلا تستخدمه حيث تهم السرعة.

## التثبيت

```sh
git clone https://github.com/Sifr-Dev/huffstream.git
cd huffstream
cargo build --release --locked
```

الملف التنفيذي هو `./target/release/sifr-inflate`، و`cargo install --path .`
يضعه في `PATH`. اسم الحزمة والأمر `sifr-inflate`، واسم المستودع huffstream. ولا
تحتاج Python 3 إلا للمقارنة التفاضلية.

## شغّله

```console
$ printf 'huffstream reads gzip with no zlib.\n' > sample.txt
$ gzip -9 -c sample.txt > sample.txt.gz
$ ./target/release/sifr-inflate sample.txt.gz
huffstream reads gzip with no zlib.

$ ./target/release/sifr-inflate sample.txt.gz out.bin
$ cmp sample.txt out.bin && echo identical
identical

$ cat sample.txt.gz | ./target/release/sifr-inflate -
huffstream reads gzip with no zlib.
```

الوسيط الأخير هو ملف الإخراج، والرمز `-` يعني الإخراج القياسي. تُحفظ المدخلات
والمخرجات كاملة في الذاكرة قبل الكتابة، فالأداة ليست مفكّكًا تدريجيًا.

## الخيارات

| الخيار | المعنى |
|---|---|
| `--max-input <بايت>` | أكبر مدخل مضغوط مقبول. الافتراضي 64 ميبيبايت. |
| `--max-output <بايت>` | أكبر ناتج مفكوك مقبول. الافتراضي 64 ميبيبايت. |

تُطبَّق الحدود بالطريقة نفسها على الملف المسمّى وعلى الإدخال القياسي، وتتوقف
القراءة بعد بايت واحد من الحد بدل حفظ الباقي.

## رموز الخروج

- `0` نجاح.
- `1` البيانات تالفة أو مقطوعة أو فشل فحص المجموع الاختباري أو تجاوزت حدًا.
- `2` خطأ في الاستخدام أو في الإدخال والإخراج.
- إغلاق أنبوب الإخراج خروج مبكر عادي.

```console
$ ./target/release/sifr-inflate --max-output 10 sample.txt.gz -
sifr-inflate: output exceeds limit of 10 bytes
$ echo $?
1
```

## ما الذي يقبله

عضوًا واحدًا فقط من gzip، بكتل stored وHuffman الثابتة والديناميكية، مع التحقق من
حقول الترويسة الاختيارية وFHCRC وCRC-32 وISIZE. ويُرفض كل شجرة زائدة أو ناقصة
غير صالحة، وكذلك الرمزان 30 و31 والرمزان 286 و287 غير المستخدمين. ويُرفض الأعضاء
المتسلسل والبايتات الزائدة في النهاية، وهذا يختلف عن `gzip -d`.

## الحدود

- فك ضغط فقط، بلا ضاغط.
- ليس تدريجيًا: يُحتفظ بالمدخل والمخرج في الذاكرة قبل الكتابة (نحو 82 ميغابايت
  لعضو بحجم 65 ميبيبايت).
- لا يدعم تدفقات zlib الخام ولا أرشيفات zip ولا الملفات متعددة الأعضاء.
- حدود الحجم هي الحماية الوحيدة من المدخلات التي تستهلك المعالج. لا عزل ولا
  ادعاء بزمن ثابت. انظر [SECURITY.md](SECURITY.md).

## ما لا يفعله

- لا ضاغط ولا فك ضغط تدريجي بذاكرة محدودة.
- لا دعم لحاوية zlib (RFC 1950) ولا وضع متعدد الأعضاء يطابق `gzip -d`.
- لا مجموع اختباري يتجاوز CRC-32 وISIZE في gzip.
- تبقى أداة التلغيم مهمة حتمية محدودة، لا ملقّحًا موجّهًا بالتغطية يعمل مع كل دفعة.

## الاختبار

```sh
cargo test --all-targets --locked
cargo build --locked
python3 tests/differential.py target/debug/sifr-inflate
cargo clippy --all-targets --locked -- -D warnings
cargo fmt -- --check
cargo test --test fuzz --locked -- 100000
```

```console
$ cargo test --all-targets --locked
running 11 tests
test result: ok. 11 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out
running 3 tests
test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out

$ python3 tests/differential.py target/debug/sifr-inflate
PASS 95 zlib/gzip stored/fixed/dynamic fixtures (seed 335634)
PASS 15 crafted incomplete/complete Huffman blocks agree with zlib
PASS committed incomplete-Huffman fixtures are rejected by CLI and Python gzip
PASS identical compressed-input limits for file and stdin around the boundary
PASS fragmented stdin at 1/2/3/7/31/4096-byte boundaries
PASS 36 malformed/truncated cases; 1000 mutations safe and oracle-consistent
PASS output limit and single-member/no-trailing-data behavior
```

14 اختبار Cargo، و95 حالة من zlib، و36 حالة تالفة، و1,000 طفرة ببذرة ثابتة،
وأداة حتمية بـ 100,000 مدخل. ويبني CI كذلك تحت AddressSanitizer
وMemorySanitizer ويشغّل Miri للسلوك غير المعرّف. المفكّك وسياسة الشيفرة الناقصة في
RFC 1951 في [docs/architecture.md](docs/architecture.md)، والأزمنة في
[docs/benchmarks.md](docs/benchmarks.md)، و[CHANGELOG.md](CHANGELOG.md) يسجّل
تغييرات العقد.

## الترخيص

MIT، انظر [LICENSE](LICENSE).

---

<p align="center">
  <img src="assets/negative-mark.svg" alt="علامة Negative" width="40" height="40"><br>
  <a href="README.md">English</a>
</p>

</div>
