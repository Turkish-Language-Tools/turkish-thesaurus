Turkish Thesaurus (th_tr_TR_v2.dat / th_tr_TR_v2.idx)
======================================================

Source & Acknowledgements
-------------------------
Base thesaurus: mythes-tr by Anıl Özbek <ozbekanil at gmail.com> (2012-2018):
  https://github.com/maidis/mythes-tr

Derived datasets credited by mythes-tr:
  - Kemik Natural Language Processing Group, Yıldız Technical University
    (anlamlar.txt, relations.txt, viki_rels.txt; Turkish Wiktionary &
    dictionary relation extractions).
  - Contributors & reviewers noted in mythes-tr (Zeki Bildirici,
    Sezai Yeniay, Hakan Hamurcu).

Structural repair & validation by LibreOffice Turkish Language Tools (2026):
  - Fixed 4 corrupt byte offsets caused by wrapped continuation lines.
  - Removed 1 malformed index key ((noun)), 3 duplicate keys, and 75
    self-references (19 senses became empty after self-ref removal).
  - Normalized double/trailing whitespace in keys and synonyms.
  - Verified UTF-8 byte sort order, offsets, and format integrity.

License
-------
GNU Lesser General Public License v2.1 or later (LGPL-2.1+).
  Note: A clean Wiktionary-only profile (--profile clean, CC-BY-SA) can also
  be generated via tools/build_thesaurus.py for strict provenance workflows.
