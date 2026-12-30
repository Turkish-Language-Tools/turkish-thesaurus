PYTHON ?= $(shell command -v python3 >/dev/null 2>&1 && python3 -c "print('ok')" >/dev/null 2>&1 && echo python3 || echo /Library/Developer/CommandLineTools/usr/bin/python3)
# The spelling dictionary tells wrongly joined synonyms (öbürdünya) from real words.
SPELL_DIR ?= ../turkish-spellcheck
HUNSPELL_DIC ?= $(SPELL_DIR)/tr_TR.dic
HUNSPELL_AFF ?= $(SPELL_DIR)/tr_TR.aff
TDK_SYNC ?= data/tdk_sync.tsv

.PHONY: all build build-clean test audit

all: build test

build:
	@test -f "$(HUNSPELL_DIC)" && test -f "$(HUNSPELL_AFF)" || { \
		echo "Error: spelling dictionary not found: $(HUNSPELL_DIC), $(HUNSPELL_AFF)" >&2; \
		echo "Check out turkish-spellcheck next to this repository, or run: make SPELL_DIR=/path/to/turkish-spellcheck" >&2; \
		exit 1; }
	$(PYTHON) tools/build_thesaurus.py \
		--profile full \
		--src-dir upstream/mythes-tr \
		--fixes data/thesaurus_fixes.tsv \
		--tdk-sync "$(TDK_SYNC)" \
		--hunspell-dic "$(HUNSPELL_DIC)" \
		--hunspell-aff "$(HUNSPELL_AFF)" \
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
