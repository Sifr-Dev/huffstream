<div align="center">

<img src="assets/banner.svg" alt="huffstream — فاكّ ضغط gzip وDEFLATE" width="100%">

# huffstream

**فاكّ ضغط DEFLATE (RFC 1951) وgzip (RFC 1952) بلغة Rust، بلا أي اعتماديات خارجية.**

</div>

<p align="center">
  <strong>العربية</strong> · <a href="README.md">English</a>
</p>

<div dir="rtl" align="right">

> يفكّ `huffstream` ضغط عضو gzip واحد من الصفر، ويتحقق من كل بنية يعرّفها
> المعيار، ويرفض أي مدخل أكبر أو أغرب من حدوده المُعلنة.

## نظرة عامة

يُنفّذ هذا المشروع فاكّ ضغط DEFLATE وحاوية gzip مباشرة من وثائق المعيار: الكتل
المخزّنة، وكتل Huffman الثابتة والديناميكية، والمراجع الخلفية بما فيها النسخ
المتداخل، وحقول رأس gzip الاختيارية، و`FHCRC`، و`CRC-32`، و`ISIZE`. لا يستخدم
zlib ولا أي حزمة خارجية، لا عند البناء ولا عند التشغيل؛ أدوات `zlib`/`gzip` في
Python تُستخدم كمرجع اختبار فقط.

اسم الحزمة والملف التنفيذي كلاهما `sifr-inflate`.

## المتطلبات

- Rust 2021 (تم التحقق على `rustc 1.100.0`).
- Python 3 لاختبار المقارنة التفاضلية فقط، وليس للتشغيل.

## البناء والتثبيت

```sh
git clone https://github.com/Sifr-Dev/huffstream.git
cd huffstream
cargo build --release --locked
```

الناتج: `./target/release/sifr-inflate`. وللتثبيت في `PATH`:

```sh
cargo install --path .
```

## البدء السريع

```sh
gzip -9 -c notes.txt > notes.txt.gz
./target/release/sifr-inflate notes.txt.gz            # stdout
./target/release/sifr-inflate notes.txt.gz out.txt    # to a file
cat notes.txt.gz | ./target/release/sifr-inflate -
```

## الاستخدام

```text
sifr-inflate [--max-output BYTES] [--max-input BYTES] FILE.gz|- [OUTPUT|-]
```

| الوسيط | المعنى |
|---|---|
| `FILE.gz` أو `-` | ملف gzip واحد، أو `-` لقراءة stdin |
| `OUTPUT` أو `-` | ملف الخرج، أو `-`/الحذف لـ stdout |
| `--max-input BYTES` | سقف المدخل المضغوط (الافتراضي `64 MiB`) |
| `--max-output BYTES` | سقف الخرج المفكوك (الافتراضي `64 MiB`) |
| `-h` / `--help` | طباعة الاستخدام والخروج بالرمز `0` |

رموز الخروج:

| الرمز | الحالة |
|---|---|
| `0` | نجاح، أو أنبوب stdout مغلق (خروج مبكر طبيعي) |
| `1` | مدخل تالف أو مقطوع، أو تجاوز أحد الحدّين |
| `2` | خطأ استخدام أو خطأ إدخال/إخراج (ملف غير مقروء، مجلد، …) |

سياسة صارمة مقصودة:

- عضو gzip واحد فقط؛ البايتات الزائدة والأعضاء المتسلسلة تُرفض.
- تدفقات zlib الخام وأرشيفات zip والملفات `.gz` متعددة الأعضاء خارج النطاق.
- الحدّ نفسه يُطبَّق على الملفات وعلى stdin، وتتوقف القراءة عند بايت واحد بعد
  الحد بدل تخزين التدفق كله.
- الأداة تُخزّن المدخل والخرج كاملين في الذاكرة قبل الكتابة؛ ليست فاكًّا تدفقيًا.

## الاستخدام كمكتبة

```rust
use sifr_inflate::{decompress_gzip, decompress_gzip_reader, inflate_raw};

let bytes = decompress_gzip(&gz_bytes, 64 * 1024 * 1024)?;

let bytes = decompress_gzip_reader(reader, out_limit, input_limit)?;

let (out, consumed) = inflate_raw(&raw_deflate, limit)?;
```

الأولى تفكّ ضغط شريحة بايتات بحد أقصى للخرج، والثانية تقرأ من أي قارئ بحدّين
منفصلين للمدخل المضغوط والخرج المفكوك، والثالثة تفكّ تدفق DEFLATE خامًا بلا
حاوية gzip.

الثابتان `DEFAULT_INPUT_LIMIT` و`DEFAULT_OUTPUT_LIMIT` يساويان `64 MiB` لكل منهما،
وواجهة المكتبة تُعيد `Result<_, String>` برسائل خطأ محددة.

## البنية

| المسار | المسؤولية |
|---|---|
| `src/lib.rs` | قارئ البتات، جداول Huffman، مفكّكات الكتل، رأس/ذيل gzip، الحدود |
| `src/main.rs` | واجهة الأوامر: أعلام الحدود، قراءة الملف/stdin، كتابة الخرج، رموز الخروج |
| `tests/cli.rs` | سلوك الفشل والحدود على مستوى العملية |
| `tests/fuzz.rs` | مُولّد مدخلات حتمي (`harness = false`) |
| `tests/differential.py` | مرجع zlib/gzip مستقل وفحوص تدفقات مصنوعة يدويًا |
| `tests/fixtures/` | تدفقات gzip محفوظة لاختبارات Huffman غير المكتمل |
| `docs/architecture.md` | تصميم المفكّك وسياسة RFC 1951 للشيفرة غير المكتملة |

## الإعدادات والحدود

لا يوجد ملف إعدادات ولا متغيرات بيئة؛ الضبط عبر الأعلام فقط.

| الحد | الافتراضي | الملاحظة |
|---|---|---|
| المدخل المضغوط | `64 MiB` | يُطبَّق على الملفات وstdin معًا |
| الخرج المفكوك | `64 MiB` | يُرفض التجاوز قبل إكمال الكتابة |
| عدد أعضاء gzip | `1` | لا دعم للتسلسل |
| التحقق من الاتساق | `CRC-32` + `ISIZE` + طول العضو | أي اختلاف يعني فشلًا |

## التحقق

```sh
cargo build --locked
cargo test --all-targets --locked
python3 tests/differential.py target/debug/sifr-inflate
cargo test --test fuzz --locked -- 100000
```

نتيجة التشغيل على هذا الجهاز (2026-11-29، Rust 1.100.0):

```text
11 اختبار مكتبة + 3 اختبارات واجهة أوامر: 14 ناجحًا، 0 فاشل
PASS 95 zlib/gzip stored/fixed/dynamic fixtures
PASS 15 crafted incomplete/complete Huffman blocks agree with zlib
PASS 36 malformed/truncated cases; 1000 mutations safe and oracle-consistent
PASS fragmented stdin at 1/2/3/7/31/4096-byte boundaries
```

واجهة CI (`.github/workflows/verification.yml`) تشغّل الاختبارات و`clippy`
و`rustfmt`، وبناءَي ASan وMSan على nightly، وMiri للسلوك غير المعرَّف.

## استكشاف الأخطاء وإصلاحها

| الرسالة | المعنى | المعالجة |
|---|---|---|
| `output exceeds limit of N bytes` | الخرج المفكوك أكبر من الحد | ارفع `--max-output` |
| `compressed input exceeds limit of N bytes` | المدخل المضغوط أكبر من الحد | ارفع `--max-input` |
| `not a gzip stream (bad magic/method)` | الملف ليس gzip | تحقق أن الملف مضغوط بـ `gzip` فعلًا |
| `trailing data or concatenated gzip member` | بايتات زائدة أو عضو ثانٍ | استخرج عضوًا واحدًا، أو استخدم `gzip -d` للملفات متعددة الأعضاء |
| `ISIZE mismatch` أو `gzip header CRC mismatch` | تلف في البيانات | أعد تنزيل الملف؛ لا محاولة إصلاح صامت |
| `truncated gzip payload` | ملف مقطوع | تحقق من اكتمال النقل |
| رمز خروج `2` مع `cannot read ...` | مسار خاطئ أو مجلد | مرِّر ملفًا عاديًا أو `-` |
| لا مخرج عند `| head` | أنبوب مغلق | سلوك طبيعي، رمز الخروج `0` |

## التوثيق الإنجليزي

- [README.md](README.md) — النظرة العامة والقياسات والقيود.
- [docs/architecture.md](docs/architecture.md) — تصميم المفكّك.
- [SECURITY.md](SECURITY.md) — عقد الفشل والذاكرة.
- [CHANGELOG.md](CHANGELOG.md) — تغييرات العقد بين الإصدارات.
- [LICENSE](LICENSE) — رخصة MIT.

## الترخيص

MIT. راجع [LICENSE](LICENSE).

---

<p align="center">
  <img src="assets/negative-mark.svg" alt="علامة Negative" width="40" height="40"><br>
  جزء من محفظة <strong>Negative</strong> · <a href="README.md">English</a>
</p>

</div>
