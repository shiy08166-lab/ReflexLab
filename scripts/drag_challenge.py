"""Print the three harder Finder tasks without opening or controlling any app."""

import json

# Keep each fixture in a fixed creation order across all three clients.
FIXTURES = {
    "digits": ["Report-012.txt", "Report-021.txt", "Report-102.txt"],
    "separators": ["Draft-01-A.txt", "Draft-01_A.txt", "Draft_01-A.txt"],
    "versions": [
        "Invoice-2026-v01.txt",
        "Invoice-2026-v10.txt",
        "Invoice-2026-v11.txt",
    ],
}
SELECTIONS = ((2, 1, 0), (1, 0, 2), (2, 0, 1))
ROTATIONS = (
    ("swift", "sky", "codex"),
    ("sky", "codex", "swift"),
    ("codex", "swift", "sky"),
)


def cases():
    for i, (key, fields) in enumerate(FIXTURES.items()):
        order = [fields[j] for j in SELECTIONS[i]]
        prompt = (
            "从 Finder 的 RL-Files 窗口依次把 "
            + "、".join(order)
            + " 逐个拖到右侧文本编辑的 RL-List 文稿末尾。"
            "只用鼠标拖拽，每次确认路径出现后再拖下一个，完成后停止，不操作其他窗口。"
        )
        yield {
            "group": key,
            "prepare": ["--prepare-drag", "normal", *fields],
            "order": order,
            "prompt": prompt,
            "clients": ROTATIONS[i],
        }


if __name__ == "__main__":
    print(json.dumps(list(cases()), ensure_ascii=False, indent=2))
