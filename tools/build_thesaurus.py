#!/usr/bin/env python3
"""Deterministic builder for Turkish MyThes thesaurus (th_tr_TR_v2.dat / th_tr_TR_v2.idx).

Supports two profiles:
  - full  : Structurally repaired & research-curated mythes-tr-master/th_tr_TR_v2.dat.
            Fixes objective defects (corrupt offsets, wrapped lines, soft hyphens,
            broken wiki brackets, OCR '?' ayn glitches, spam URL, duplicate/fused
            typos). Preserves legitimate Turkish entries (aba -> abla|anne,
            Old Turkish / Öz Türkçe terms, regional bird names, proverbs).
  - clean : Wiktionary-only (viki_rels.txt) CC-BY-SA build (strictest provenance).
"""

import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path

WS_RE = re.compile(r"\s+")


def norm_term(text):
    # Strip invisible soft hyphens (U+00AD) and normalize whitespace.
    text = text.replace("\u00ad", "")
    return WS_RE.sub(" ", text.strip())


def load_fixes(path):
    drops = set()
    replaces = {}
    if not path or not path.exists():
        return drops, replaces
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            action, src = parts[0].strip(), norm_term(parts[1])
            if action == "drop":
                drops.add(src)
            elif action == "replace":
                replaces[src] = norm_term(parts[2])
    return drops, replaces


def apply_fix(term, drops, replaces):
    t = norm_term(term)
    if t in drops:
        return None
    if t in replaces:
        t = replaces[t]
    return t if t else None


def load_hunspell_lookup(dic_path, aff_path):
    """Fast exact word-acceptance check against TDD-style Hunspell (strip=0, cond=.)."""
    sfx_map = {}
    with open(aff_path, encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if len(p) == 5 and p[0] == "SFX" and p[2] == "0" and p[4] == ".":
                sfx_map[p[1]] = p[3]
    roots = {}
    with open(dic_path, encoding="utf-8") as f:
        for idx, raw in enumerate(f):
            line = raw.rstrip("\r\n")
            if idx == 0 and line.isdigit():
                continue
            if "/" in line:
                w, fl = line.split("/", 1)
                roots[w] = fl.split(",")
            elif line:
                roots[line] = []

    def accepts(word):
        if word in roots:
            return True
        for i in range(1, len(word)):
            st = word[:i]
            fls = roots.get(st)
            if fls:
                suf = word[i:]
                for fl in fls:
                    if sfx_map.get(fl) == suf:
                        return True
        return False

    return accepts


def parse_full_dat(dat_path, review_rows, drops, replaces, accepts_word=None):
    lines = dat_path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "UTF-8":
        raise ValueError(f"{dat_path}: expected UTF-8 header on line 1")

    entries = defaultdict(list)
    i = 1
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip():
            continue

        if "|" not in line:
            review_rows.append(("corrupt_line", line[:120], "", "skipped: missing pipe in header"))
            continue
        raw_key, count_s = line.rsplit("|", 1)
        if not count_s.isdigit():
            review_rows.append(("corrupt_line", raw_key[:120], count_s[:60], "skipped: non-integer sense count (wrapped line)"))
            continue

        ns = int(count_s)
        key_norm = norm_term(raw_key)
        if key_norm != raw_key:
            review_rows.append(("normalized_key", repr(raw_key), repr(key_norm), "normalized whitespace/soft-hyphen"))
        if not key_norm or key_norm.startswith("("):
            review_rows.append(("corrupt_key", raw_key, "", "skipped: empty or POS-like key"))
            i += ns
            continue

        key = apply_fix(key_norm, drops, replaces)
        if key is None:
            review_rows.append(("dropped_key", key_norm, "", "dropped via data/thesaurus_fixes.tsv"))
            i += ns
            continue
        if key != key_norm:
            review_rows.append(("replaced_key", key_norm, key, "fixed via data/thesaurus_fixes.tsv"))

        for _ in range(ns):
            if i >= len(lines):
                break
            sline = lines[i]
            i += 1
            parts = sline.split("|")
            pos = parts[0].strip()
            if not (pos.startswith("(") and pos.endswith(")")):
                review_rows.append(("malformed_pos", key, sline[:120], "skipped: malformed sense line"))
                continue

            cleaned = []
            seen = set()
            for rs in parts[1:]:
                sn = norm_term(rs)
                if sn != rs and rs.strip():
                    review_rows.append(("normalized_syn", key, f"{rs!r} -> {sn!r}", "normalized whitespace/soft-hyphen"))
                if not sn:
                    continue
                s = apply_fix(sn, drops, replaces)
                if s is None:
                    review_rows.append(("dropped_syn", key, sn, "dropped via data/thesaurus_fixes.tsv"))
                    continue
                if s != sn:
                    review_rows.append(("replaced_syn", key, f"{sn} -> {s}", "fixed via data/thesaurus_fixes.tsv"))
                if s == key:
                    review_rows.append(("self_ref_removed", key, s, "removed self-reference"))
                    continue
                if s not in seen:
                    seen.add(s)
                    cleaned.append(s)

            # Drop invalid fused-space duplicates when the spaced form is in the same sense
            # (e.g., keep 'taş yürekli', drop 'taşyürekli' if not valid in Turkish dic;
            #  preserve valid closed forms like 'gökkuşağı', 'balkabağı', 'gelgelelim').
            if accepts_word is not None:
                fused_targets = {s.replace(" ", "") for s in cleaned if " " in s}
                filtered = []
                for s in cleaned:
                    if " " not in s and s in fused_targets and not accepts_word(s):
                        review_rows.append(("fused_dup_removed", key, s, "removed invalid fused duplicate"))
                        continue
                    filtered.append(s)
                cleaned = filtered

            if not cleaned:
                review_rows.append(("became_empty", key, sline[:120], "sense became empty after cleanup"))
                continue

            if len(cleaned) >= 25:
                review_rows.append(("review_long_list", key, f"{len(cleaned)} syns: {'|'.join(cleaned[:10])}...", "verified/retained"))
            elif len(key) >= 35 or ("," in key and len(key) >= 20):
                review_rows.append(("review_long_key", key, f"{len(cleaned)} syns", "retained proverb/idiom"))

            entries[key].append((pos, cleaned))

    return entries


def parse_viki_clean(viki_path, include_similar=True):
    allowed = {"SYNONYMY"}
    if include_similar:
        allowed.add("SIMILAR_TO")

    adj = defaultdict(list)
    seen = defaultdict(set)
    with open(viki_path, encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) < 3:
                continue
            rel = parts[1].strip()
            if rel not in allowed:
                continue
            left_terms = [norm_term(t) for t in parts[0].split("|") if norm_term(t)]
            right_terms = [norm_term(t) for t in parts[2].split("|") if norm_term(t)]
            for w1 in left_terms:
                for w2 in right_terms:
                    if w1 == w2:
                        continue
                    if w2 not in seen[w1]:
                        seen[w1].add(w2)
                        adj[w1].append(w2)
                    if w1 not in seen[w2]:
                        seen[w2].add(w1)
                        adj[w2].append(w1)

    return {k: [("(noun)", v)] for k, v in adj.items()}


def write_mythes(entries, out_dat, out_idx):
    out_dat.parent.mkdir(parents=True, exist_ok=True)
    out_idx.parent.mkdir(parents=True, exist_ok=True)

    sorted_keys = sorted(entries.keys(), key=lambda k: k.encode("utf-8"))

    dat_chunks = [b"UTF-8\n"]
    offset = len(dat_chunks[0])
    idx_entries = []
    total_senses = 0
    total_links = 0

    for key in sorted_keys:
        dedup_senses = []
        seen_s = set()
        for pos, syns in entries[key]:
            sig = (pos, tuple(syns))
            if sig not in seen_s:
                seen_s.add(sig)
                dedup_senses.append((pos, syns))
        if not dedup_senses:
            continue

        idx_entries.append((key, offset))
        hdr = f"{key}|{len(dedup_senses)}\n".encode("utf-8")
        dat_chunks.append(hdr)
        offset += len(hdr)
        total_senses += len(dedup_senses)
        for pos, syns in dedup_senses:
            line = f"{pos}|{'|'.join(syns)}\n".encode("utf-8")
            dat_chunks.append(line)
            offset += len(line)
            total_links += len(syns)

    out_dat.write_bytes(b"".join(dat_chunks))
    idx_bytes = (
        f"UTF-8\n{len(idx_entries)}\n"
        + "".join(f"{k}|{off}\n" for k, off in idx_entries)
    ).encode("utf-8")
    out_idx.write_bytes(idx_bytes)
    return len(idx_entries), total_senses, total_links


def main():
    parser = argparse.ArgumentParser(description="Build Turkish MyThes v2 thesaurus")
    parser.add_argument("--profile", choices=("full", "clean"), required=True)
    parser.add_argument("--src-dir", type=Path, required=True)
    parser.add_argument("--fixes", type=Path, default=Path("data/thesaurus_fixes.tsv"))
    parser.add_argument("--tdk-sync", type=Path, default=Path("data/tdk_sync.tsv"))
    parser.add_argument("--hunspell-dic", type=Path, default=None)
    parser.add_argument("--hunspell-aff", type=Path, default=None)
    parser.add_argument("--out-dat", type=Path, required=True)
    parser.add_argument("--out-idx", type=Path, required=True)
    parser.add_argument("--review-csv", type=Path, default=None)
    parser.add_argument("--exclude-keys", type=Path, default=None)
    args = parser.parse_args()

    review_rows = []
    drops, replaces = load_fixes(args.fixes)
    if args.tdk_sync and args.tdk_sync.exists():
        with open(args.tdk_sync, encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                old_form, new_form = [norm_term(x) for x in s.split("\t")[:2]]
                if old_form and new_form and old_form != new_form:
                    replaces[old_form] = new_form
    accepts = None
    if args.hunspell_dic and args.hunspell_aff:
        accepts = load_hunspell_lookup(args.hunspell_dic, args.hunspell_aff)

    if args.profile == "full":
        entries = parse_full_dat(args.src_dir / "th_tr_TR_v2.dat", review_rows, drops, replaces, accepts)
    else:
        entries = parse_viki_clean(args.src_dir / "veriler" / "viki_rels.txt")

    excluded = 0
    if args.exclude_keys and args.exclude_keys.exists():
        for line in args.exclude_keys.read_text(encoding="utf-8").splitlines():
            k = norm_term(line)
            if k and not k.startswith("#") and k in entries:
                del entries[k]
                excluded += 1

    n_keys, n_senses, n_links = write_mythes(entries, args.out_dat, args.out_idx)
    print(
        f"Built profile={args.profile}: {n_keys:,} keys, {n_senses:,} senses, "
        f"{n_links:,} synonym links (excluded={excluded}) -> {args.out_dat} / {args.out_idx}"
    )

    if args.review_csv and review_rows:
        args.review_csv.parent.mkdir(parents=True, exist_ok=True)
        with open(args.review_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["category", "key_or_raw", "detail", "action"])
            w.writerows(review_rows)
        counts = defaultdict(int)
        for cat, *_ in review_rows:
            counts[cat] += 1
        print(f"Review report: {args.review_csv} ({dict(sorted(counts.items()))})")


if __name__ == "__main__":
    main()
