#!/usr/bin/env python3
"""Strictly validate a built MyThes v2 UTF-8 thesaurus (.dat / .idx)."""

import argparse
import sys
from pathlib import Path


def lookup(word, idx_map, dat_raw):
    off = idx_map.get(word)
    if off is None:
        return None
    end = dat_raw.find(b"\n", off)
    hdr = dat_raw[off:end].decode("utf-8")
    _, ns_s = hdr.rsplit("|", 1)
    ns = int(ns_s)
    cur = end + 1
    senses = []
    for _ in range(ns):
        nl = dat_raw.find(b"\n", cur)
        line = dat_raw[cur:nl].decode("utf-8")
        cur = nl + 1
        parts = line.split("|")
        senses.append((parts[0], parts[1:]))
    return senses


def main():
    parser = argparse.ArgumentParser(description="Validate MyThes v2 files")
    parser.add_argument("--dat", type=Path, required=True)
    parser.add_argument("--idx", type=Path, required=True)
    parser.add_argument("--expect-aba", action="store_true")
    args = parser.parse_args()

    idx_raw = args.idx.read_bytes()
    dat_raw = args.dat.read_bytes()
    assert not idx_raw.startswith(b"\xef\xbb\xbf"), "BOM in .idx"
    assert not dat_raw.startswith(b"\xef\xbb\xbf"), "BOM in .dat"
    assert b"\r\n" not in idx_raw, "CRLF in .idx"
    assert b"\r\n" not in dat_raw, "CRLF in .dat"

    idx_lines = idx_raw.decode("utf-8").splitlines()
    assert idx_lines[0] == "UTF-8", f"Bad idx encoding header: {idx_lines[0]!r}"
    declared = int(idx_lines[1])
    assert len(idx_lines) - 2 == declared, f"idx count mismatch: {declared} vs {len(idx_lines)-2}"

    prev_kb = b""
    idx_map = {}
    for line in idx_lines[2:]:
        key, off_s = line.rsplit("|", 1)
        assert key and not key.startswith("("), f"Bad key: {key!r}"
        assert key == key.strip() and "  " not in key, f"Whitespace defect in key: {key!r}"
        kb = key.encode("utf-8")
        assert not prev_kb or kb > prev_kb, f"Unsorted/duplicate key: {prev_kb!r} vs {kb!r}"
        prev_kb = kb
        off = int(off_s)
        idx_map[key] = off

        end = dat_raw.find(b"\n", off)
        assert end != -1, f"OOB offset for {key!r}"
        hdr = dat_raw[off:end].decode("utf-8")
        dkey, ns_s = hdr.rsplit("|", 1)
        assert dkey == key, f"Offset key mismatch: expected {key!r}, got {dkey!r}"
        ns = int(ns_s)
        assert ns > 0, f"Zero senses for {key!r}"
        cur = end + 1
        for _ in range(ns):
            nl = dat_raw.find(b"\n", cur)
            assert nl != -1, f"Truncated sense for {key!r}"
            sline = dat_raw[cur:nl].decode("utf-8")
            cur = nl + 1
            parts = sline.split("|")
            pos = parts[0]
            assert pos.startswith("(") and pos.endswith(")"), f"Bad POS for {key!r}: {pos!r}"
            syns = parts[1:]
            assert syns, f"Empty syns for {key!r}"
            assert len(syns) == len(set(syns)), f"Duplicate syn for {key!r}"
            for s in syns:
                assert s and s == s.strip() and "  " not in s, f"Whitespace defect in syn {s!r} of {key!r}"
                assert s != key, f"Self-reference in {key!r}"
                assert "\u00ad" not in s, f"Soft hyphen in syn {s!r} of {key!r}"
                assert not any(c in s for c in "[]{}<>\\"), f"Corrupt bracket/backslash in syn {s!r} of {key!r}"
                assert not ("?" in s and not s.endswith("?")), f"Broken ? in syn {s!r} of {key!r}"
        assert "\u00ad" not in key, f"Soft hyphen in key {key!r}"
        assert not any(c in key for c in "[]{}<>\\"), f"Corrupt bracket/backslash in key {key!r}"
        assert not ("?" in key and not key.endswith("?")), f"Broken ? in key {key!r}"
        assert "http://" not in key and "www." not in key, f"Spam URL in key {key!r}"

    if args.expect_aba:
        aba = lookup("aba", idx_map, dat_raw)
        assert aba is not None, "aba missing"
        all_syns = {s for _, ss in aba for s in ss}
        assert "abla" in all_syns and "anne" in all_syns, f"aba lost valid synonyms: {aba}"
        for keep_key in ("ünlü", "ağaçkakan", "bödge", "efzal", "bayın", "cavalacoz", "abdan"):
            assert keep_key in idx_map, f"Verified Turkish key {keep_key!r} missing"
        for gone_key in ("where", "hasebi?l", "s?e", "www.saglikli-yasamak.com[http://www.saglikli-yasamak.com]"):
            assert gone_key not in idx_map, f"Corrupt/spam key {gone_key!r} still present"
        for fixed_key in ("atılgan", "becerikli", "temiz", "yeni", "şuur", "bi'l-vâsıta", "sür'at", "ta'cîl", "te'kîd"):
            assert fixed_key in idx_map, f"Repaired key {fixed_key!r} missing"

    print(f"PASS: {args.idx} & {args.dat} ({declared:,} keys, 0 structural defects)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
