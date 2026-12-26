PYTHON ?= $(shell command -v python3 >/dev/null 2>&1 && python3 -c "print('ok')" >/dev/null 2>&1 && echo python3 || echo /Library/Developer/CommandLineTools/usr/bin/python3)
HUNSPELL_DIC ?=
HUNSPELL_AFF ?=
TDK_SYNC ?= data/tdk_sync.tsv

HUNSPELL_ARGS := $(if $(and $(HUNSPELL_DIC),$(HUNSPELL_AFF)),--hunspell-dic "$(HUNSPELL_DIC)" --hunspell-aff "$(HUNSPELL_AFF)",)

.PHONY: all build build-clean test audit

all: build test

build:
	$(PYTHON) tools/build_thesaurus.py \
		--profile full \
		--src-dir upstream/mythes-tr \
		--fixes data/thesaurus_fixes.tsv \
		--tdk-sync "$(TDK_SYNC)" \
		$(HUNSPELL_ARGS) \
		--out-dat th_tr_TR_v2.dat \
		--out-idx th_tr_TR_v2.idx \
		--review-csv reports/thesaurus_review.csv

build-clean:
	$(PYTHON) tools/build_thesaurus.py \
		--profile clean \
		--src-dir upstream/mythes-tr \
		--fixes data/thesaurus_fixes.tsv \
		--tdk-sync "$(TDK_SYNC)" \
		--out-dat reports/clean_th_tr_TR_v2.dat \
		--out-idx reports/clean_th_tr_TR_v2.idx

test: build
	$(PYTHON) tools/test_thesaurus.py \
		--dat th_tr_TR_v2.dat \
		--idx th_tr_TR_v2.idx \
		--expect-aba

audit:
	$(PYTHON) tools/audit_thesaurus.py --dir upstream/mythes-tr
