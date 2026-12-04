#!/usr/bin/env python3
"""يضيف برومبت من نص Issue Form (يُقرأ من المتغير ISSUE_BODY)."""

import os
import re
import sys
from datetime import date

import add_prompt as lib

PROMPT_HEADING = "### نص البرومبت"


def parse(body):
    body = body.replace("\r\n", "\n")
    head, found, prompt = body.partition(PROMPT_HEADING + "\n")
    if not found:
        raise lib.AppError("صيغة غير معروفة. استخدم نموذج «إضافة برومبت».")
    fields = {}
    for part in re.split(r"^### ", head, flags=re.M)[1:]:
        label, _, value = part.partition("\n")
        value = value.strip()
        fields[label.strip()] = "" if value in ("_No response_", "None") else value
    fields["prompt"] = lib.clean_text(prompt)
    return fields


def find_or_create(items, name):
    """بحث بالـ id أو الاسم، وإلا إنشاء عنصر جديد."""
    wanted = name.casefold()
    for item in items:
        names = (item.get("id"), item.get("name"), item.get("name_en"))
        if wanted in (str(n).casefold() for n in names if n):
            return item
    entry = {"id": lib.make_slug(name, {i["id"] for i in items}), "name": name}
    items.append(entry)
    return entry


def add(body):
    fields = parse(body)
    title, text = fields.get("العنوان", ""), fields["prompt"]
    if not title or not text or text == "_No response_":
        raise lib.AppError("العنوان ونص البرومبت مطلوبان.")

    categories = lib.load(lib.CATEGORIES_FILE)
    prompts = lib.load(lib.PROMPTS_FILE)
    new_name = fields.get("تصنيف جديد", "")
    if new_name:
        category = find_or_create(categories, new_name)
    else:
        category = lib.find_by_id(categories, fields.get("التصنيف", ""), "التصنيف")
    subs = category.setdefault("subcategories", [])
    sub_name = fields.get("التصنيف الفرعي", "")
    sub = find_or_create(subs, sub_name)["id"] if sub_name else None

    duplicates = lib.find_duplicates(prompts, title, text, category["id"])
    if duplicates:
        raise lib.AppError("تكرار: " + "، ".join(duplicates))

    entry = {
        "id": lib.new_prompt_id(prompts),
        "title": title,
        "prompt": text,
        "category": category["id"],
        "subcategory": sub,
        "tool": fields.get("الأداة", ""),
        "tags": list(dict.fromkeys(
            t.strip() for t in re.split("[,،]", fields.get("الوسوم", "")) if t.strip())),
        "notes": fields.get("ملاحظات", ""),
        "created": date.today().isoformat(),
    }
    lib.save(lib.CATEGORIES_FILE, categories)
    lib.save(lib.PROMPTS_FILE, prompts + [entry])
    return entry["id"]


if __name__ == "__main__":
    try:
        print(add(os.environ.get("ISSUE_BODY", "")))
    except lib.AppError as e:
        print(e)
        sys.exit(1)
