#!/usr/bin/env python3
"""إضافة برومبت إلى المكتبة (تفاعلياً أو عبر flags). بدون مكتبات خارجية."""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
CATEGORIES_FILE = DATA / "categories.json"
PROMPTS_FILE = DATA / "prompts.json"


class AppError(Exception):
    """خطأ متوقع يُعرض للمستخدم برسالة مفهومة."""


# ---------- الألوان والرسائل ----------
COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ


def paint(code, text):
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def info(text):
    print(paint("36", text))


def ok(text):
    print(paint("32", "✔ " + text))


def warn(text):
    print(paint("33", "! " + text))


def error(text):
    print(paint("31", "✖ " + text), file=sys.stderr)


def ask(label, default=""):
    hint = f" [{default}]" if default else ""
    return input(paint("1", f"{label}{hint}: ")).strip() or default


# ---------- قراءة وكتابة JSON ----------
def load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise AppError(f"الملف غير موجود: {path}")
    except json.JSONDecodeError as e:
        raise AppError(f"JSON تالف في {path.name} (سطر {e.lineno}): {e.msg}")
    if not isinstance(data, list) or not all(isinstance(x, dict) for x in data):
        raise AppError(f"{path.name} لازم يكون مصفوفة من الكائنات.")
    return data


def save(path, data):
    """كتابة آمنة: ملف مؤقت في نفس المجلد ثم استبدال ذرّي."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


# ---------- المعرّفات ----------
TRANSLIT = str.maketrans({
    "ا": "a", "أ": "a", "إ": "i", "آ": "a", "ب": "b", "ت": "t", "ث": "th", "ج": "j",
    "ح": "h", "خ": "kh", "د": "d", "ذ": "th", "ر": "r", "ز": "z", "س": "s", "ش": "sh",
    "ص": "s", "ض": "d", "ط": "t", "ظ": "z", "ع": "a", "غ": "gh", "ف": "f", "ق": "q",
    "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "ة": "a", "و": "w", "ؤ": "w",
    "ي": "y", "ى": "a", "ئ": "y", "ء": "",
})


def make_slug(name, taken):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower().translate(TRANSLIT)).strip("-")
    base = base or "cat-" + secrets.token_hex(2)
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    return slug


def new_prompt_id(prompts):
    taken = {p.get("id") for p in prompts}
    while True:
        pid = secrets.token_hex(4)
        if pid not in taken:
            return pid


# ---------- اختيار التصنيف ----------
def menu(title, labels):
    info(f"\n{title}")
    for i, label in enumerate(labels, 1):
        print(f"  {i}) {label}")
    while True:
        choice = ask("رقم الاختيار")
        if choice.isdecimal() and 1 <= int(choice) <= len(labels):
            return int(choice) - 1
        warn(f"اكتب رقماً من 1 إلى {len(labels)}.")


def create_entry(items, what):
    """يرجع التصنيف الموجود بنفس الاسم، أو ينشئ واحداً جديداً في الذاكرة."""
    while True:
        name = ask(f"اسم {what} الجديد")
        if name:
            break
        warn("الاسم مطلوب.")
    for item in items:
        names = (item.get("id"), item.get("name"), item.get("name_en"))
        if name.casefold() in (str(n).casefold() for n in names if n):
            warn(f"موجود بالفعل: {item['name']}")
            return item
    entry = {"id": make_slug(name, {i["id"] for i in items}), "name": name}
    items.append(entry)
    info(f"id المولّد: {entry['id']}")
    return entry


def choose_category(categories):
    labels = [f"{c['name']} ({c['id']})" for c in categories] + ["+ تصنيف جديد"]
    i = menu("التصنيف الرئيسي:", labels)
    if i < len(categories):
        return categories[i]
    entry = create_entry(categories, "التصنيف")
    entry.setdefault("subcategories", [])
    return entry


def choose_subcategory(category):
    subs = category.setdefault("subcategories", [])
    labels = ["بدون"] + [f"{s['name']} ({s['id']})" for s in subs] + ["+ جديد"]
    i = menu("التصنيف الفرعي:", labels)
    if i == 0:
        return None
    if i <= len(subs):
        return subs[i - 1]["id"]
    return create_entry(subs, "التصنيف الفرعي")["id"]


def find_by_id(items, wanted, what):
    for item in items:
        if item["id"] == wanted:
            return item
    valid = ", ".join(i["id"] for i in items) or "لا يوجد"
    raise AppError(f"{what} غير موجود: {wanted} (المتاح: {valid})")


# ---------- نص البرومبت ----------
def read_clipboard():
    commands = [
        ["pbpaste"],
        ["powershell", "-NoProfile", "-Command",
         "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"],
        ["wl-paste", "--no-newline"],
        ["xclip", "-selection", "clipboard", "-o"],
        ["xsel", "--clipboard", "--output"],
    ]
    for cmd in commands:
        if not shutil.which(cmd[0]):
            continue
        result = subprocess.run(cmd, capture_output=True, timeout=10)
        if result.returncode == 0:
            return result.stdout.decode("utf-8-sig", errors="replace")
    raise AppError("تعذّرت قراءة الـ clipboard. على Linux ثبّت wl-clipboard أو xclip، أو استخدم --file.")


def read_file(path):
    try:
        return Path(path).expanduser().read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise AppError(f"تعذّرت قراءة الملف {path}: {e}")


def read_lines(stop_on_blank):
    end = "سطر فاضي أو END" if stop_on_blank else "سطر فيه END فقط"
    info(f"اكتب البرومبت، وأنهِه بـ {end}:")
    lines = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == "END" or (stop_on_blank and lines and not line.strip()):
            break
        if lines or line.strip():
            lines.append(line)
    return "\n".join(lines)


def prompt_from_source(args):
    """النص من الـ flags إن وُجد، وإلا None."""
    if args.prompt is not None:
        return args.prompt
    if args.file:
        return read_file(args.file)
    if args.clipboard:
        return read_clipboard()
    return None


def ask_prompt_text():
    i = menu("مصدر نص البرومبت:", [
        "كتابة (ينتهي بسطر فاضي أو END)",
        "لصق نص فيه فقرات وأسطر فاضية (ينتهي بـ END فقط)",
        "من الـ clipboard",
        "من ملف",
    ])
    if i == 2:
        return read_clipboard()
    if i == 3:
        return read_file(ask("مسار الملف"))
    return read_lines(stop_on_blank=(i == 0))


def clean_text(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


# ---------- التكرار ----------
def squash(text):
    return " ".join(str(text).split()).casefold()


def find_duplicates(prompts, title, text, category_id):
    found = []
    for p in prompts:
        if p.get("category") == category_id and squash(p.get("title", "")) == squash(title):
            found.append(f"نفس العنوان في نفس التصنيف (id: {p.get('id')})")
        if squash(p.get("prompt", "")) == squash(text):
            found.append(f"نفس نص البرومبت: «{p.get('title')}» (id: {p.get('id')})")
    return found


# ---------- البرنامج الرئيسي ----------
def parse_args():
    ap = argparse.ArgumentParser(description="إضافة برومبت إلى المكتبة.")
    ap.add_argument("--category", help="id التصنيف الرئيسي")
    ap.add_argument("--sub", help="id التصنيف الفرعي (أو none)")
    ap.add_argument("--title")
    ap.add_argument("--tool")
    ap.add_argument("--tags", help="مفصولة بفاصلة")
    ap.add_argument("--notes")
    source = ap.add_mutually_exclusive_group()
    source.add_argument("--prompt", help="نص البرومبت")
    source.add_argument("--file", help="قراءة البرومبت من ملف")
    source.add_argument("--clipboard", action="store_true", help="قراءة البرومبت من الـ clipboard")
    ap.add_argument("-y", "--yes", action="store_true", help="حفظ بدون سؤال تأكيد")
    ap.add_argument("--force", action="store_true", help="السماح بالتكرار")
    return ap.parse_args()


def run():
    args = parse_args()
    categories = load(CATEGORIES_FILE)
    prompts = load(PROMPTS_FILE)
    original_categories = json.dumps(categories, ensure_ascii=False)

    # الوضع غير التفاعلي: التصنيف والعنوان ومصدر النص كلها موجودة
    has_source = args.prompt is not None or bool(args.file) or args.clipboard
    interactive = not (args.category and args.title and has_source)

    if args.category:
        category = find_by_id(categories, args.category, "التصنيف")
    else:
        category = choose_category(categories)

    if args.sub:
        sub = None if args.sub == "none" else find_by_id(
            category.get("subcategories", []), args.sub, "التصنيف الفرعي")["id"]
    else:
        sub = choose_subcategory(category) if interactive else None

    title = (args.title or "").strip()
    while interactive and not title:
        title = ask("العنوان")

    def optional(value, label):
        if value is not None:
            return value.strip()
        return ask(label) if interactive else ""

    tool = optional(args.tool, "الأداة (اختياري)")
    raw_tags = optional(args.tags, "الوسوم (مفصولة بفاصلة)")
    notes = optional(args.notes, "ملاحظات (اختياري)")
    tags = list(dict.fromkeys(t.strip() for t in re.split("[,،]", raw_tags) if t.strip()))

    text = prompt_from_source(args)
    if text is None:
        text = ask_prompt_text()
    text = clean_text(text)

    if not title:
        raise AppError("العنوان فاضي.")
    if not text:
        raise AppError("نص البرومبت فاضي.")

    duplicates = find_duplicates(prompts, title, text, category["id"])
    if duplicates:
        for message in duplicates:
            warn("تكرار: " + message)
        if not args.force:
            raise AppError("لم يتم الحفظ. استخدم --force لو متأكد.")

    entry = {
        "id": new_prompt_id(prompts),
        "title": title,
        "prompt": text,
        "category": category["id"],
        "subcategory": sub,
        "tool": tool,
        "tags": tags,
        "notes": notes,
        "created": date.today().isoformat(),
    }

    info("\n──── ملخص ────")
    for key, value in entry.items():
        if key != "prompt":
            shown = ", ".join(value) if isinstance(value, list) else (value or "—")
            print(f"{paint('1', key)}: {shown}")
    print(f"{paint('1', 'prompt')}:\n{text}\n──────────────")

    if not args.yes:
        answer = ""
        while answer not in ("y", "n"):
            answer = ask("حفظ؟ (y/n)").lower()
        if answer == "n":
            warn("تم الإلغاء، ولم يتغير أي ملف.")
            return 1

    # التصنيفات تُحفظ أولاً حتى لا يشير برومبت لتصنيف غير موجود
    if json.dumps(categories, ensure_ascii=False) != original_categories:
        save(CATEGORIES_FILE, categories)
        ok("تم تحديث categories.json")
    save(PROMPTS_FILE, prompts + [entry])
    ok(f"تم الحفظ (id: {entry['id']}). لا تنسَ: git add data && git commit && git push")
    return 0


def main():
    # ضمان UTF-8 وتفعيل ألوان ANSI على Windows
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if os.name == "nt":
        os.system("")
    try:
        return run()
    except AppError as e:
        error(str(e))
    except (KeyboardInterrupt, EOFError):
        print()
        error("تم الإلغاء قبل اكتمال الإدخال، ولم يتم الحفظ.")
    except (OSError, UnicodeError, subprocess.SubprocessError) as e:
        error(f"خطأ في النظام: {e}")
    except (KeyError, TypeError, AttributeError) as e:
        error(f"بنية بيانات غير متوقعة ({e!r}). شغّل: python scripts/validate.py")
    return 1


if __name__ == "__main__":
    sys.exit(main())
