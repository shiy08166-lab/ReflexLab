"""English is the default. Changing language never translates a user's query."""

from pathlib import Path

LANGUAGES = {
    "en": "English",
    "zh-Hans": "简体中文",
    "zh-Hant": "繁體中文",
    "ja": "日本語",
    "es": "Español",
}


def _catalog():
    table = Path(__file__).with_name("labels.tsv").read_text(encoding="utf-8")
    data = {code: {} for code in LANGUAGES}
    for row in table.splitlines():
        if not row or row.startswith("#"):
            continue
        key, *cells = row.split("\t")
        if key in data["en"] or not all(cells):
            raise ValueError(f"Invalid translation row {key}")
        for language, cell in zip(data, cells, strict=True):
            data[language][key] = cell
    return data


STRINGS = _catalog()


def saved_language(root):
    try:
        value = (root / "language.txt").read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return "en"
    return value if value in LANGUAGES else "en"


def remember_language(root, language):
    if language not in LANGUAGES:
        raise ValueError("Unsupported language")
    path = root / "language.txt"
    if path.is_symlink():
        raise OSError("Linked preference file")
    path.write_text(language, encoding="ascii")
