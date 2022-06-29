"""Duplication gate: exact duplicate lines and repeated 6-line blocks across
the package and tests. Ceilings ratchet down only; raising one to make a red
gate green is not allowed, report it red instead."""

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Measured at introduction; lower these as duplication is removed.
MAX_FILTERED_DUPLICATE_PCT = 12.0
MAX_REPEATED_BLOCKS = 20
BLOCK = 6
# Lines that are structural, not logic: imports, blanks, closers.
TRIVIAL_PREFIXES = ("import ", "from ", ")", "]", "}", "else:", "try:", "finally:")


def source_lines() -> list[tuple[Path, int, str]]:
    lines: list[tuple[Path, int, str]] = []
    for base in (ROOT / "src", ROOT / "tests"):
        for path in sorted(base.rglob("*.py")):
            for number, raw in enumerate(path.read_text().splitlines(), start=1):
                stripped = raw.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                lines.append((path, number, stripped))
    return lines


def duplicate_pct(texts: list[str]) -> tuple[int, float]:
    counts = Counter(texts)
    duplicated = sum(count - 1 for count in counts.values() if count > 1)
    return duplicated, 100.0 * duplicated / len(texts) if texts else 0.0


def main() -> int:
    lines = source_lines()
    raw = [text for _, _, text in lines]
    # Filtered: drop structural lines and short lines (closers, `return x, 0`)
    # whose repetition carries no logic.
    filtered = [text for text in raw if len(text) >= 24 and not text.startswith(TRIVIAL_PREFIXES)]
    raw_dup, raw_pct = duplicate_pct(raw)
    dup, pct = duplicate_pct(filtered)

    blocks: Counter[tuple[str, ...]] = Counter()
    texts = [text for _, _, text in lines]
    for start in range(len(texts) - BLOCK + 1):
        blocks[tuple(texts[start : start + BLOCK])] += 1
    repeated = sum(1 for count in blocks.values() if count > 1)

    print(f"non-blank non-comment lines: {len(lines)}")
    print(f"exact duplicate lines raw: {raw_dup} ({raw_pct:.2f}%)")
    print(f"filtered lines: {len(filtered)}")
    print(f"exact duplicate lines filtered: {dup} ({pct:.2f}%)")
    print(f"repeated {BLOCK}-line blocks: {repeated}")
    print(
        f"ceilings: filtered duplicate <= {MAX_FILTERED_DUPLICATE_PCT}%, "
        f"blocks <= {MAX_REPEATED_BLOCKS}"
    )
    if pct > MAX_FILTERED_DUPLICATE_PCT or repeated > MAX_REPEATED_BLOCKS:
        print("duplication gate: FAIL")
        return 1
    print("duplication gate: pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
