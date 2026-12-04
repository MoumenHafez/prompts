#!/usr/bin/env python3
"""التحقق من سلامة ملفات البيانات. يرجع 1 عند أي خطأ."""

import json
import re
import sys
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]+")
errors = []


def load(name):
    try:
        data = json.loads((DATA / name).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        errors.append(f"{name}: تعذّرت القراءة: {e}")
        return []
    if not isinstance(data, list):
        errors.append(f"{name}: لازم يكون مصفوفة.")
        return []
    return data


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def check_entry(item, where, seen):
    """يتحقق من id فريد واسم موجود. يرجع الـ id أو None."""
    if not isinstance(item, dict):
        errors.append(f"{where}: لازم يكون كائن.")
        return None
    cid = item.get("id")
    if not isinstance(cid, str) or not ID_PATTERN.fullmatch(cid):
        errors.append(f"{where}: id مفقود أو غير صالح.")
        return None
    if cid in seen:
        errors.append(f"{where}: id مكرر: {cid}")
    if not is_text(item.get("name")):
        errors.append(f"{where}: الاسم (name) مفقود.")
    return cid


def check_categories(categories):
    tree = {}
    for i, cat in enumerate(categories):
        where = f"categories[{i}]"
        cid = check_entry(cat, where, tree)
        if cid is None:
            continue
        subs = cat.get("subcategories")
        if not isinstance(subs, list):
            errors.append(f"{where}: subcategories لازم تكون مصفوفة.")
            subs = []
        sub_ids = set()
        for j, sub in enumerate(subs):
            sid = check_entry(sub, f"{where}.subcategories[{j}]", sub_ids)
            if sid:
                sub_ids.add(sid)
        tree[cid] = sub_ids
    return tree


def check_prompts(prompts, tree):
    seen = set()
    for i, p in enumerate(prompts):
        where = f"prompts[{i}]"
        if not isinstance(p, dict):
            errors.append(f"{where}: لازم يكون كائن.")
            continue
        pid = p.get("id")
        if not isinstance(pid, str) or not ID_PATTERN.fullmatch(pid):
            errors.append(f"{where}: id مفقود أو غير صالح.")
        elif pid in seen:
            errors.append(f"{where}: id مكرر: {pid}")
        else:
            seen.add(pid)
            where = f"{where} (id: {pid})"

        for key in ("title", "prompt"):
            if not is_text(p.get(key)):
                errors.append(f"{where}: {key} مفقود أو فاضي.")
        for key in ("tool", "notes"):
            if not isinstance(p.get(key, ""), str):
                errors.append(f"{where}: {key} لازم يكون نص.")
        tags = p.get("tags")
        if not isinstance(tags, list) or not all(is_text(t) for t in tags):
            errors.append(f"{where}: tags لازم تكون مصفوفة نصوص.")

        category, sub = p.get("category"), p.get("subcategory")
        if not isinstance(category, str) or category not in tree:
            errors.append(f"{where}: تصنيف غير موجود: {category!r}")
        elif "subcategory" not in p:
            errors.append(f"{where}: الحقل subcategory مفقود (استخدم null).")
        elif sub is not None and (not isinstance(sub, str) or sub not in tree[category]):
            errors.append(f"{where}: تصنيف فرعي غير موجود في {category}: {sub!r}")

        created = p.get("created")
        try:
            if date.fromisoformat(created).isoformat() != created:
                raise ValueError
        except (TypeError, ValueError):
            errors.append(f"{where}: created لازم يكون YYYY-MM-DD.")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    categories = load("categories.json")
    prompts = load("prompts.json")
    check_prompts(prompts, check_categories(categories))
    if errors:
        for message in errors:
            print(f"✖ {message}")
        print(f"فشل التحقق: {len(errors)} خطأ.")
        return 1
    print(f"✔ البيانات سليمة: {len(prompts)} برومبت، {len(categories)} تصنيف.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
