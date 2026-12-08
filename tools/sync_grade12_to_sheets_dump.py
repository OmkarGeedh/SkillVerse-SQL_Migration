#!/usr/bin/env python3
"""Convert preserved Grade 12 authoring CSVs into the current Sheets Dump layout.

The upstream importer accepts one file per grade/game/subject/chapter and supports
difficulty levels 1-3. Economics Chapter 3 and 3b are intentionally merged into
Chapter 3. Original files under Incoming Excel are never modified.
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Incoming Excel" / "Grade12"
TARGET = ROOT / "Sheets Dump" / "12th csv"

SUBJECTS = {
    "acc": ("Accounts", "Book-Keeping and Accountancy", "accounts12"),
    "eco": ("Economics", "Economics", "economics12"),
    "m1": ("Maths 1", "Mathematics & Statistics Part 1", "maths1_12"),
    "m2": ("Maths 2", "Mathematics & Statistics Part 2", "maths2_12"),
}

MODES = {
    "mcq": "MCQ",
    "sudden_death": "Sudden Death",
    "sort_it_out": "Sort it out",
    "match_the_following": "Match the Following",
}

HEADERS = {
    "mcq": [
        "S.No", "Subject", "Chapter", "Question", "Option A", "Option B",
        "Option C", "Option D", "Correct Option", "Difficulty", "Points",
        "Hint", "Explanation",
    ],
    "sudden_death": [
        "S.No", "Subject", "Chapter", "Question", "Option A", "Option B",
        "Correct Option", "Difficulty", "Points", "Hint", "Explanation",
    ],
    "sort_it_out": [
        "S.No", "Subject", "Chapter", "Set ID", "Item Type", "Bucket A",
        "Bucket B", "Item", "Correct Bucket", "Difficulty", "Points",
        "Explanation",
    ],
    "match_the_following": [
        "S.No", "Board ID", "Prompt", "Left", "Right", "Difficulty",
        "Points", "Hint", "Explanation",
    ],
}


def normalized(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def canonical_row(row: dict[str, str]) -> dict[str, str]:
    return {normalized(k): (v or "").strip() for k, v in row.items()}


def value(row: dict[str, str], *names: str) -> str:
    for name in names:
        found = row.get(normalized(name), "")
        if found:
            return found
    return ""


def chapter_number(path: Path) -> int:
    name = path.stem.lower()
    match = re.search(r"(?:^|[_-])c(?:hapter)?0*(\d+)", name)
    if not match:
        match = re.search(r"(?:^|[_-])ch0*(\d+)", name)
    if not match:
        match = re.search(r"^(\d+)", name)
    if not match:
        raise ValueError(f"cannot infer chapter from {path}")
    return int(match.group(1))


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [canonical_row(row) for row in csv.DictReader(handle)]


def difficulty(row: dict[str, str]) -> str:
    raw = value(row, "difficulty")
    try:
        number = int(raw)
    except ValueError as exc:
        raise ValueError(f"invalid difficulty {raw!r}") from exc
    return str(min(3, max(1, number)))


def points(row: dict[str, str]) -> str:
    return value(row, "points") or "3"


def correct_letter(row: dict[str, str], *names: str) -> str:
    answer = value(row, *names).strip().lower()
    aliases = {
        "optiona": "A", "bucketa": "A", "a": "A",
        "optionb": "B", "bucketb": "B", "b": "B",
        "optionc": "C", "c": "C", "optiond": "D", "d": "D",
    }
    result = aliases.get(normalized(answer), "")
    if not result:
        raise ValueError(f"invalid correct option {answer!r}")
    return result


def catalog_titles() -> dict[tuple[str, int], str]:
    result: dict[tuple[str, int], str] = {}
    path = ROOT / "Sheets Dump" / "catalog" / "chapters.csv"
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            result[(row["subject"], int(row["chapter_no"]))] = row["title"]
    return result


def write_csv(path: Path, headers: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def convert_standard(
    mode: str,
    source_rows: list[dict[str, str]],
    subject_name: str,
    chapter_title: str,
) -> list[dict[str, str]]:
    output: list[dict[str, str]] = []
    for index, row in enumerate(source_rows, 1):
        item = {
            "S.No": str(index),
            "Subject": subject_name,
            "Chapter": chapter_title,
            "Question": value(row, "question", "prompt"),
            "Option A": value(row, "option a", "option_a"),
            "Option B": value(row, "option b", "option_b"),
            "Correct Option": correct_letter(row, "correct option", "correct_option"),
            "Difficulty": difficulty(row),
            "Points": points(row),
            "Hint": value(row, "hint"),
            "Explanation": value(row, "explanation"),
        }
        if mode == "mcq":
            item["Option C"] = value(row, "option c", "option_c")
            item["Option D"] = value(row, "option d", "option_d")
        output.append(item)
    return output


def convert_sort(
    source_groups: list[tuple[Path, list[dict[str, str]]]],
    subject_name: str,
    chapter_title: str,
) -> list[dict[str, str]]:
    output: list[dict[str, str]] = []
    set_numbers: dict[tuple[str, str, str, str], int] = {}
    for path, rows in source_groups:
        for row in rows:
            bucket_a = value(row, "bucket a", "option_a", "option a")
            bucket_b = value(row, "bucket b", "option_b", "option b")
            source_set = value(row, "set id", "pair_type")
            set_key = (path.name.lower(), source_set, bucket_a, bucket_b)
            if set_key not in set_numbers:
                set_numbers[set_key] = len(set_numbers) + 1
            output.append({
                "S.No": str(len(output) + 1),
                "Subject": subject_name,
                "Chapter": chapter_title,
                "Set ID": f"SORT-{set_numbers[set_key]:03d}",
                "Item Type": value(row, "item type", "pair_type") or "Classification",
                "Bucket A": bucket_a,
                "Bucket B": bucket_b,
                "Item": value(row, "item", "prompt"),
                "Correct Bucket": correct_letter(row, "correct bucket", "correct_option"),
                "Difficulty": difficulty(row),
                "Points": points(row),
                "Explanation": value(row, "explanation"),
            })
    return output


def convert_match(source_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    output: list[dict[str, str]] = []
    board = 0
    for row in source_rows:
        raw_pairs = value(row, "match_pairs")
        if raw_pairs:
            pairs = json.loads(raw_pairs)
            board += 1
            for pair in sorted(pairs, key=lambda p: int(p.get("pair_order", 0))):
                output.append({
                    "S.No": str(len(output) + 1),
                    "Board ID": f"MTF-{board:03d}",
                    "Prompt": value(row, "prompt"),
                    "Left": str(pair.get("left_text", "")).strip(),
                    "Right": str(pair.get("right_text", "")).strip(),
                    "Difficulty": difficulty(row),
                    "Points": points(row),
                    "Hint": value(row, "hint"),
                    "Explanation": value(row, "explanation"),
                })
        else:
            output.append({
                "S.No": str(len(output) + 1),
                "Board ID": value(row, "board id") or f"MTF-{len(output) // 4 + 1:03d}",
                "Prompt": value(row, "prompt"),
                "Left": value(row, "left"),
                "Right": value(row, "right"),
                "Difficulty": difficulty(row),
                "Points": points(row),
                "Hint": value(row, "hint"),
                "Explanation": value(row, "explanation"),
            })
    return output


def main() -> None:
    titles = catalog_titles()
    written: list[tuple[Path, int]] = []
    for subject_key, (folder, subject_name, subject_code) in SUBJECTS.items():
        for mode, game_folder in MODES.items():
            source_dir = SOURCE / subject_key / mode
            grouped: dict[int, list[tuple[Path, list[dict[str, str]]]]] = defaultdict(list)
            for path in sorted(source_dir.glob("*.csv"), key=lambda p: p.name.lower()):
                grouped[chapter_number(path)].append((path, read_rows(path)))
            for chapter, groups in sorted(grouped.items()):
                title = titles[(subject_code, chapter)]
                flat_rows = [row for _, rows in groups for row in rows]
                if mode in {"mcq", "sudden_death"}:
                    converted = convert_standard(mode, flat_rows, subject_name, title)
                elif mode == "sort_it_out":
                    converted = convert_sort(groups, subject_name, title)
                else:
                    converted = convert_match(flat_rows)
                target = TARGET / game_folder / folder / f"CH{chapter}.csv"
                write_csv(target, HEADERS[mode], converted)
                written.append((target, len(converted)))
    total = sum(count for _, count in written)
    print(f"Wrote {len(written)} Grade 12 chapter files containing {total} importer rows.")
    for path, count in written:
        print(f"{path.relative_to(ROOT)}: {count}")


if __name__ == "__main__":
    main()
