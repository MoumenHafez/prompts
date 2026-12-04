# prompts — مكتبة برومبتات

موقع ثابت (HTML + CSS + JavaScript) يعرض مكتبة برومبتات عامة على GitHub Pages، بدون framework أو build أو مكتبات خارجية.

## المتطلبات
- Python 3.8 أو أحدث
- git
- `make` (اختياري)
- GitHub CLI `gh` (اختياري)

## التشغيل المحلي
```bash
make serve                                   # أو: python3 -m http.server 8000 --bind 127.0.0.1
```
افتح <http://localhost:8000>. فتح `index.html` مباشرة بالنقر لا يعمل، لأن المتصفح يمنع قراءة ملفات JSON من `file://`.

على Windows: `make PYTHON=python serve` أو استخدم أوامر `python` مباشرة.

## إضافة برومبت خطوة بخطوة
1. حدّث نسختك: `git pull`
2. شغّل: `make add` (أو `python scripts/add_prompt.py`)
3. اختر التصنيف الرئيسي برقمه، أو «+ تصنيف جديد».
4. اختر التصنيف الفرعي، أو «بدون»، أو «+ جديد».
5. اكتب العنوان والأداة والوسوم والملاحظات.
6. اختر مصدر النص: كتابة، أو لصق متعدد الفقرات، أو clipboard، أو ملف.
7. راجع الملخص واكتب `y`.
8. تحقق وعاين: `make validate && make serve`
9. انشر:
   ```bash
   git add data
   git commit -m "Add prompt"
   git push
   ```

> **تنبيه:** في وضع «الكتابة» أول سطر فاضي ينهي النص. لو البرومبت فيه فقرات اختر «لصق» (ينتهي بـ `END` فقط) أو استخدم `--file` أو `--clipboard`.

التصنيف الجديد لا يُكتب في الملف إلا بعد تأكيد حفظ البرومبت، حتى لا تبقى تصنيفات فارغة عند الإلغاء.

### من ملف أو clipboard
```bash
python scripts/add_prompt.py --file my_prompt.txt
python scripts/add_prompt.py --clipboard
```

### بدون أسئلة (flags)
```bash
python scripts/add_prompt.py --category image --sub midjourney \
  --title "Neon city" --prompt "Neon city at night, rain --ar 16:9" \
  --tool Midjourney --tags neon,city --yes
```

| الخيار | الوظيفة |
|---|---|
| `--category` / `--sub` | id التصنيف (لازم يكون موجوداً). `--sub none` أو تركه يعني بدون |
| `--title` | العنوان |
| `--prompt` / `--file` / `--clipboard` | مصدر النص (واحد فقط) |
| `--tool` / `--tags` / `--notes` | اختيارية |
| `--yes` | حفظ بدون تأكيد |
| `--force` | السماح بالتكرار |

يعمل الوضع غير التفاعلي عند توفر التصنيف والعنوان ومصدر النص. التصنيفات الجديدة تُنشأ من الوضع التفاعلي.

## الإضافة من GitHub (بدون جهاز)
1. افتح **Issues → New issue → إضافة برومبت**.
2. املأ النموذج واضغط **Create**.
3. يضيف الـ workflow البرومبت، ثم يغلق الـ Issue وينشر الموقع. لو فشل يكتب السبب في تعليق، وتعديل الـ Issue يعيد المحاولة.

يعمل لصاحب المستودع فقط. الـ Issues في المستودع العام ظاهرة للجميع.

**المتطلبات:** مصدر Pages هو **GitHub Actions**، و`main` لا يشترط Pull Request ولا status checks، لأن هذا يمنع الـ workflow من الرفع. أبقِ منع force push والحذف.

## التعديل والحذف
عدّل `data/prompts.json` مباشرة، ثم `make validate`، ثم commit و push.

## بنية البيانات
- `data/categories.json`: الحقول `id` و`name` و`subcategories`، و`name_en` اختياري لاسم الواجهة الإنجليزية.
- `data/prompts.json`: الحقول `id, title, prompt, category, subcategory, tool, tags, notes, created`.

## تفعيل GitHub Pages
1. ارفع المشروع إلى مستودع **عام** على GitHub.
2. من المستودع: **Settings → Pages → Build and deployment → Source** واختر **GitHub Actions**.
3. من تبويب **Actions** شغّل **Validate and deploy** (زر Run workflow) أو اعمل أي push على `main`.
4. الرابط: `https://USERNAME.github.io/prompts/`

## حماية فرع main
> لو تستخدم الإضافة من GitHub فلا تفعّل شرطَي Pull Request و status checks (البند 4).

الغرباء لا يستطيعون الكتابة في مستودعك أصلاً؛ طريقهم الوحيد Fork ثم Pull Request. الحماية تضيف ضمانات ضد الأخطاء وضد أي متعاون تضيفه لاحقاً.

1. عدّل `.github/CODEOWNERS` وضع اسم حسابك.
2. **Settings → Branches → Add branch protection rule** (أو Add classic branch protection rule).
3. Branch name pattern: `main`
4. فعّل:
   - **Require a pull request before merging** ثم **Require approvals** (1) و **Require review from Code Owners**.
   - **Require status checks to pass before merging** واختر `validate` (يظهر بعد أول تشغيل للـ workflow).
5. اترك **Do not allow bypassing the above settings** غير مفعّل، حتى تستطيع أنت (admin) عمل push مباشر.
6. تأكد أن **Allow force pushes** و **Allow deletions** غير مفعّلين.

قبل دمج أي Pull Request راجع الفرق كاملاً، خصوصاً أي تغيير خارج `data/`.

## الروابط القابلة للمشاركة
- رابط مفلتر: `#cat=code&q=test&sort=az`
- برومبت واحد: `#id=a1f3c9d2`

## الرخصة
[MIT](LICENSE)
