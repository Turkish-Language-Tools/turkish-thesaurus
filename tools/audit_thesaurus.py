#!/usr/bin/env python3
"""Read-only structural and provenance audit for MyThes Turkish thesaurus files."""

import argparse
from collections import Counter
from pathlib import Path


def parse_rels(path):
    types = Counter()
    pairs = set()
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) >= 3:
                w1, rel, w2 = parts[0].strip(), parts[1].strip(), parts[2].strip()
                types[rel] += 1
                if rel == "SYNONYMY":
                    pairs.add((w1, w2))
            elif line.strip():
                types["OTHER"] += 1
    return types, pairs


def main():
    parser = argparse.ArgumentParser(description="Audit mythes-tr directory (read-only)")
    parser.add_argument("--dir", type=Path, required=True)
    args = parser.parse_args()
    mt = args.dir

    v_types, v_pairs = parse_rels(mt / "veriler" / "viki_rels.txt")
    r_types, r_pairs = parse_rels(mt / "veriler" / "relations.txt")
    print("=== Source Relation Files ===")
    print(f"viki_rels.txt: {v_types.most_common()}")
    print(f"relations.txt: {r_types.most_common()}")
    print(f"SYNONYMY pairs: viki={len(v_pairs):,}, relations={len(r_pairs):,}, "
          f"overlap={len(v_pairs & r_pairs):,}, viki-only={len(v_pairs - r_pairs):,}, "
          f"relations-only={len(r_pairs - v_pairs):,}")

    # Inspect sample lines of source files
    for name in ("viki_rels.txt", "relations.txt"):
        lines = (mt / "veriler" / name).read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"  sample {name}: {lines[:3]}")

    idx_raw = (mt / "th_tr_TR_v2.idx").read_bytes()
    dat_raw = (mt / "th_tr_TR_v2.dat").read_bytes()
    bom_bytes = b"\xef\xbb\xbf"
    crlf_bytes = b"\r\n"

    print("\n=== Binary / Encoding Audit ===")
    print(f"idx: {len(idx_raw):,} bytes, BOM={idx_raw.startswith(bom_bytes)}, CRLF={crlf_bytes in idx_raw}")
    print(f"dat: {len(dat_raw):,} bytes, BOM={dat_raw.startswith(bom_bytes)}, CRLF={crlf_bytes in dat_raw}")

    idx_lines = idx_raw.decode("utf-8", errors="replace").splitlines()
    print(f"idx header: encoding={idx_lines[0]!r}, declared={idx_lines[1]!r}, actual={len(idx_lines)-2}")

    bad_offset = []
    unsorted = []
    bad_key = []
    dup_keys = []
    seen_keys = set()
    prev_key = b""
    self_refs = []
    dup_syns = []
    empty_syn = []
    missing_pos = []
    multi_space_keys = []
    multi_space_syns = []
    trailing_space_syns = []
    syn_in_viki = 0
    syn_in_rel_only = 0
    syn_in_neither = 0
    neither_samples = []
    total_pairs = 0
    total_senses = 0
    pos_tags = Counter()
    keys_with_viki = 0
    keys_without_viki = 0

    for lineno, line in enumerate(idx_lines[2:], 3):
        if "|" not in line:
            bad_key.append((lineno, line))
            continue
        key, off_s = line.rsplit("|", 1)
        kb = key.encode("utf-8")
        if prev_key and kb < prev_key:
            unsorted.append((prev_key.decode("utf-8"), key))
        prev_key = kb
        if key in seen_keys:
            dup_keys.append(key)
        seen_keys.add(key)
        if key.startswith("(") or key.startswith(" ") or key.endswith(" ") or key == "":
            bad_key.append((lineno, key))
        if "  " in key:
            multi_space_keys.append(key)
        try:
            off = int(off_s)
        except ValueError:
            bad_offset.append((key, off_s, "non-int"))
            continue
        end = dat_raw.find(b"\n", off)
        if off < 0 or end == -1:
            bad_offset.append((key, off, "oob"))
            continue
        hdr = dat_raw[off:end].decode("utf-8", errors="replace")
        if "|" not in hdr:
            bad_offset.append((key, off, f"no pipe: {hdr!r}"))
            continue
        dkey, ns_s = hdr.rsplit("|", 1)
        if dkey != key:
            bad_offset.append((key, off, f"key mismatch: {dkey!r}"))
            continue
        try:
            ns = int(ns_s)
        except ValueError:
            bad_offset.append((key, off, f"bad count: {ns_s!r}"))
            continue

        cur = end + 1
        key_has_viki = False
        for _ in range(ns):
            total_senses += 1
            nl = dat_raw.find(b"\n", cur)
            if nl == -1:
                sline = dat_raw[cur:].decode("utf-8", errors="replace")
                cur = len(dat_raw)
            else:
                sline = dat_raw[cur:nl].decode("utf-8", errors="replace")
                cur = nl + 1
            parts = sline.split("|")
            pos = parts[0]
            pos_tags[pos] += 1
            if not (pos.startswith("(") and pos.endswith(")")):
                missing_pos.append((key, sline[:80]))
            syns = parts[1:]
            if not syns or all(not s.strip() for s in syns):
                empty_syn.append((key, sline))
            if len(syns) != len(set(syns)):
                dup_syns.append((key, sline[:80]))
            for s in syns:
                if "  " in s:
                    multi_space_syns.append((key, s))
                if s != s.strip():
                    trailing_space_syns.append((key, s))
                if s == key:
                    self_refs.append((key, sline[:80]))
                total_pairs += 1
                if (key, s) in v_pairs or (s, key) in v_pairs:
                    syn_in_viki += 1
                    key_has_viki = True
                elif (key, s) in r_pairs or (s, key) in r_pairs:
                    syn_in_rel_only += 1
                else:
                    syn_in_neither += 1
                    if len(neither_samples) < 20:
                        neither_samples.append((key, pos, s))
        if key_has_viki:
            keys_with_viki += 1
        else:
            keys_without_viki += 1

    print("\n=== Structural Defects ===")
    print(f"bad_key ({len(bad_key)}): {bad_key[:10]}")
    print(f"dup_keys ({len(dup_keys)}): {dup_keys[:10]}")
    print(f"unsorted pairs ({len(unsorted)}): {unsorted[:10]}")
    print(f"multi_space_keys ({len(multi_space_keys)}): {multi_space_keys[:15]}")
    print(f"multi_space_syns ({len(multi_space_syns)}): {multi_space_syns[:15]}")
    print(f"trailing_space_syns ({len(trailing_space_syns)}): {trailing_space_syns[:15]}")
    print(f"bad_offset ({len(bad_offset)}): {bad_offset[:10]}")
    print(f"missing_pos ({len(missing_pos)}): {missing_pos[:10]}")
    print(f"empty_syn ({len(empty_syn)}): {empty_syn[:10]}")
    print(f"dup_syns ({len(dup_syns)}): {dup_syns[:10]}")
    print(f"self_refs ({len(self_refs)}): {self_refs[:10]}")

    print(f"\nPOS tags: {pos_tags.most_common(15)}")
    print(f"\n=== Provenance of {total_pairs:,} synonym links across {total_senses:,} senses ===")
    print(f"  In viki_rels.txt (Wiktionary):     {syn_in_viki:,} ({100*syn_in_viki/max(1,total_pairs):.1f}%)")
    print(f"  In relations.txt ONLY (TDK+Viki):  {syn_in_rel_only:,} ({100*syn_in_rel_only/max(1,total_pairs):.1f}%)")
    print(f"  In NEITHER (manual/other):         {syn_in_neither:,} ({100*syn_in_neither/max(1,total_pairs):.1f}%)")
    print(f"  Keys with >=1 viki link:           {keys_with_viki:,} / {keys_with_viki+keys_without_viki:,}")
    print(f"  Sample NEITHER links: {neither_samples[:15]}")


if __name__ == "__main__":
    main()
