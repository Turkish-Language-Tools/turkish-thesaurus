# Turkish Thesaurus

Turkish MyThes v2 thesaurus (`th_tr_TR_v2.dat`, `th_tr_TR_v2.idx`) built deterministically on top of [`maidis/mythes-tr`](https://github.com/maidis/mythes-tr), with structural repair, deduplication, and TDK 2023+ synchronization.

## Layout

```text
.
├── th_tr_TR_v2.dat        # Built MyThes v2 data file
├── th_tr_TR_v2.idx        # Built MyThes v2 index file
├── README_th_tr_TR.txt    # Credits & upstream license notice
├── data/                  # Curated fixes and synced TDK 2023+ rules
├── reports/               # Review CSV and clean Wiktionary-only profile build
├── tools/                 # Builder, validator, and provenance auditor
├── upstream/mythes-tr/    # Unmodified maidis/mythes-tr snapshot
├── Makefile
└── LICENSE.md             # MPL-2.0
```

## Build & Test

```sh
make build        # Rebuild th_tr_TR_v2.dat/.idx (optionally pass HUNSPELL_DIC=... HUNSPELL_AFF=...)
make build-clean  # Rebuild Wiktionary-only CC-BY-SA profile into reports/
make test         # Validate UTF-8 sort order, byte offsets, and integrity
make audit        # Audit upstream provenance in upstream/mythes-tr/
```

When building alongside `turkish-spellcheck`, pass `HUNSPELL_DIC` and `HUNSPELL_AFF` to filter invalid fused-space duplicates against the Hunspell dictionary (done automatically by `libreoffice-turkish-extension`).

> **Note:** Keep `data/tdk_sync.tsv` in sync with `turkish-spellcheck/data/tdk_sync.tsv`.

## Reporting problems

Please report problems in the [extension repository](https://github.com/Turkish-Language-Tools/libreoffice-turkish-extension/issues/new/choose), which collects reports for all components.

## Licensing

- Repository code, tooling, and modifications: **Mozilla Public License v2.0 (MPL-2.0)** — see [LICENSE.md](LICENSE.md).
- Upstream `mythes-tr` data (`upstream/mythes-tr/`, `COPYING`, `COPYING-TR`): **LGPL-2.1+** (see `README_th_tr_TR.txt` for provenance notes; a clean Wiktionary-only **CC-BY-SA** build is available via `make build-clean`).
