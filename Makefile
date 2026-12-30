# Development of trazo: the package (packages/trazo)
# and the Copier project template (template/, configured by copier.yml).

TRAZO_DIR := $(CURDIR)/packages/trazo
SCRATCH ?= $(CURDIR)/.build/template-test
BLANK_SCRATCH ?= $(CURDIR)/.build/template-blank-test
REPORT_SCRATCH ?= $(CURDIR)/.build/template-report-test
UPDATE_SCRATCH ?= $(CURDIR)/.build/update-test
REFERENCE_DOCX := $(CURDIR)/template/.trazo/templates/reference_universal.docx
# Run trazo from this checkout inside the template folder.
TEMPLATE_TRAZO := TRAZO_ROOT="$(CURDIR)/template" uv run --quiet --project "$(TRAZO_DIR)" trazo
TRAZO_PYTHON := uv run --quiet --project "$(TRAZO_DIR)" python
# The acceptance harness (scripts/acceptance/run.py). CHANGED_FROM=<ref> limits a run to the
# scenarios whose catalog `areas` match files changed since <ref>; ACCEPTANCE_ARGS adds run.py
# options (--online makes the data seed the first time, --scenario 'n1-port*', --keep).
ACCEPTANCE := $(TRAZO_PYTHON) scripts/acceptance/run.py
CHANGED_FROM ?=
ACCEPTANCE_ARGS ?=
ACCEPTANCE_FILTER = $(if $(CHANGED_FROM),--changed-from $(CHANGED_FROM)) $(ACCEPTANCE_ARGS)

.PHONY: check risk hooks lint lint-python lint-shell lint-js typecheck typecheck-baseline js-baseline test-lint test test-package test-template test-update test-linux test-acceptance test-fuzz fuzz acceptance acceptance-auto template-agents template-diagrams template-reference template-variants clean help

test: test-package test-template

CHECK ?=
check:
	@python3 scripts/check.py $(CHECK)

risk:
	@python3 scripts/risk.py

RUFF := cd "$(TRAZO_DIR)" && uv run --quiet ruff check
LINT_TOOL := uv run --quiet --project "$(TRAZO_DIR)" --group lint
SHELL_SCRIPTS = $(shell git grep -lE '^.!/.*sh$$' -- ':!packages/trazo/src/trazo/assets/template')
JS_CHECKS := scripts/lint/js

lint: lint-python typecheck lint-shell lint-js

lint-python:
	$(RUFF)
	$(RUFF) --config pyproject.toml --extend-ignore ANN "$(CURDIR)/scripts"
	$(RUFF) --config pyproject.toml --extend-ignore ANN --config 'builtins=["check","page","run"]' "$(CURDIR)/.agents"
	$(TRAZO_PYTHON) scripts/lint/rules.py

typecheck:
	$(TRAZO_PYTHON) scripts/lint/python_types.py

typecheck-baseline:
	$(TRAZO_PYTHON) scripts/lint/python_types.py --update

lint-shell:
	$(LINT_TOOL) shellcheck --severity=warning $(SHELL_SCRIPTS)
	$(LINT_TOOL) actionlint

$(JS_CHECKS)/node_modules/.package-lock.json: $(JS_CHECKS)/package-lock.json
	cd $(JS_CHECKS) && npm ci --no-audit --no-fund --ignore-scripts
	touch $@

lint-js: $(JS_CHECKS)/node_modules/.package-lock.json
	node $(JS_CHECKS)/check.mjs

js-baseline: $(JS_CHECKS)/node_modules/.package-lock.json
	node $(JS_CHECKS)/check.mjs --update

test-lint: $(JS_CHECKS)/node_modules/.package-lock.json
	$(TRAZO_PYTHON) -m unittest discover -s scripts/lint
	node --test $(JS_CHECKS)/check.test.mjs

# The package's unit tests, one process per test module (scripts/test-package.py chooses how
# many at a time; JOBS=N for another number). The same tests as one
# `python -m unittest discover -s tests`. SHARD=I/N runs the I-th of N parts, as CI does.
JOBS ?=
SHARD ?=
test-package:
	cd "$(TRAZO_DIR)" && uv run --quiet python "$(CURDIR)/scripts/test-package.py" . $(if $(JOBS),--jobs $(JOBS)) $(if $(SHARD),--shard $(SHARD))

# Check the template variants stored in trazo, that `trazo new`
# equals `copier copy` and that its paper builds and previews without git.
# Then make each variant as the desktop apps do, with `trazo new` from
# the stored variants (checked against template/ first), and build it with
# .trazo/trazo, never Make: the example article (verify, the strict
# submission check and the build checks), the blank article with a title
# that needs escaping, and the report with and without the example.
NEW_PAPER := uv run --quiet --project "$(TRAZO_DIR)" trazo new
PAPER_TRAZO := TRAZO_DEV="$(TRAZO_DIR)" .trazo/trazo
# verify tests the Word files it finds; every test paper must have both.
WORD_FILES = for name in manuscript supplementary; do python3 -m zipfile -t "$(1)/output/$$name.docx" >/dev/null || exit 1; done

test-template:
	python3 scripts/build-reference-docx.py "$(REFERENCE_DOCX)" --check
	$(TRAZO_PYTHON) scripts/template-variants.py --check
	$(TRAZO_PYTHON) scripts/check-paper-create.py
	TRAZO_DEV="$(TRAZO_DIR)" $(TRAZO_PYTHON) scripts/check-no-git.py
	rm -rf "$(SCRATCH)"
	$(NEW_PAPER) "$(SCRATCH)"
	python3 scripts/check-template-build.py --layout "$(SCRATCH)"
	cd "$(SCRATCH)" && git init -q && git add -A && git commit -qm init
	cd "$(SCRATCH)" && $(PAPER_TRAZO) verify
	$(call WORD_FILES,$(SCRATCH))
	cd "$(SCRATCH)" && $(PAPER_TRAZO) submission check --strict
	cd "$(SCRATCH)" && $(PAPER_TRAZO) version
	python3 scripts/verify-example.py "$(SCRATCH)/output/manuscript.docx"
	TRAZO_DEV="$(TRAZO_DIR)" python3 scripts/check-template-build.py "$(SCRATCH)"
	rm -rf "$(BLANK_SCRATCH)"
	$(NEW_PAPER) --no-example --title 'A "quoted" title: C:\papers 😀' "$(BLANK_SCRATCH)"
	python3 scripts/check-template-build.py --layout "$(BLANK_SCRATCH)"
	cd "$(BLANK_SCRATCH)" && git init -q && git add -A && git commit -qm init
	cd "$(BLANK_SCRATCH)" && $(PAPER_TRAZO) verify && $(PAPER_TRAZO) doctor
	$(call WORD_FILES,$(BLANK_SCRATCH))
	cd "$(BLANK_SCRATCH)" && $(PAPER_TRAZO) build --submission && $(PAPER_TRAZO) submission check
	cd "$(BLANK_SCRATCH)" && ! $(PAPER_TRAZO) submission check --strict > .trazo/build/check-submission.txt 2>&1
	grep -E '^  ERROR  manuscript/cover-letter/cover-letter\.md:[0-9]+: \[PLACEHOLDER: ' "$(BLANK_SCRATCH)/.trazo/build/check-submission.txt"
	python3 scripts/check-template-build.py --title "$(BLANK_SCRATCH)" 'A "quoted" title: C:\papers 😀'
	! grep -rl "example" "$(BLANK_SCRATCH)/manuscript" "$(BLANK_SCRATCH)/data" "$(BLANK_SCRATCH)/figures/diagrams" "$(BLANK_SCRATCH)/tables/specs"
	rm -rf "$(REPORT_SCRATCH)"
	$(NEW_PAPER) --no-example --kind report "$(REPORT_SCRATCH)"
	python3 scripts/check-template-build.py --layout "$(REPORT_SCRATCH)"
	cd "$(REPORT_SCRATCH)" && $(PAPER_TRAZO) verify
	$(call WORD_FILES,$(REPORT_SCRATCH))
	test ! -d "$(REPORT_SCRATCH)/manuscript/declarations"
	test ! -d "$(REPORT_SCRATCH)/manuscript/cover-letter"
	test ! -e "$(REPORT_SCRATCH)/Makefile"
	rm -rf "$(REPORT_SCRATCH)-example"
	$(NEW_PAPER) --kind report "$(REPORT_SCRATCH)-example"
	python3 scripts/check-template-build.py --layout "$(REPORT_SCRATCH)-example"
	cd "$(REPORT_SCRATCH)-example" && $(PAPER_TRAZO) verify
	$(call WORD_FILES,$(REPORT_SCRATCH)-example)

# A paper made by the last release's `trazo new` updates to this checkout's
# stored template with `trazo update` and verifies; then `trazo
# update` must update one between two rendered tags (scripts/update-test.sh).
test-update:
	sh scripts/update-test.sh "$(CURDIR)" "$(UPDATE_SCRATCH)"

# Unit tests of the acceptance harness itself (they run no scenario and call no model).
test-acceptance:
	$(TRAZO_PYTHON) scripts/test-package.py scripts/acceptance

test-fuzz:
	$(TRAZO_PYTHON) -m unittest discover -s scripts/fuzz

FUZZ_TIME ?= 45s
FUZZ_TARGET ?=
FUZZ_ARGS ?=
fuzz:
	test -x scripts/fuzz/node_modules/.bin/bombadil || (cd scripts/fuzz && npm ci)
	$(TRAZO_PYTHON) scripts/fuzz/run.py --time "$(FUZZ_TIME)" $(if $(FUZZ_TARGET),--suite "$(FUZZ_TARGET)") $(FUZZ_ARGS)

# Acceptance levels n1 (the plugin driven like the apps do, offline) and n2 (the real claude and
# codex CLIs in throwaway config; reads the owner's login, see scripts/acceptance/hosts/).
# The report path and its summary line are the evidence for a PR.
acceptance:
	$(ACCEPTANCE) --level n1 --level n2 $(ACCEPTANCE_FILTER)

# What pre-push runs (AUTO=push, the default; AUTO=tag with ACCEPTANCE_ARGS="--tag vX.Y.Z"): n1 and n2
# chosen by the files changed since develop, passes cached. Nothing to run costs a second.
AUTO ?= push
acceptance-auto:
	$(ACCEPTANCE) --auto $(AUTO) $(ACCEPTANCE_ARGS)

# The CI steps in a Debian container (Docker), on the working tree.
test-linux:
	docker run --rm -v "$(CURDIR):/src:ro" debian:trixie sh /src/scripts/ci-linux.sh

# Test each pushed commit locally (.githooks/pre-push), in place of CI.
# The push hook runs for minutes while git holds its SSH connection, and GitHub closes it as idle.
hooks:
	git config core.hooksPath .githooks
	git config core.sshCommand >/dev/null || git config core.sshCommand "ssh -o ServerAliveInterval=30"

# Refresh the generated skill copies and diagram exports shipped in template/.
template-agents:
	$(TEMPLATE_TRAZO) agents

template-diagrams:
	$(TEMPLATE_TRAZO) diagram export --all

# Rewrite the Word reference document from scripts/build-reference-docx.py.
template-reference:
	python3 scripts/build-reference-docx.py "$(REFERENCE_DOCX)"

# Render the four template variants with Copier into trazo's package data
# (trazo new and update use them; see trazo/variants.py).
template-variants:
	$(TRAZO_PYTHON) scripts/template-variants.py

clean:
	rm -rf .build

help:
	@echo "make check           every check this change needs, by the files it touches (CHECK=--list, CHECK=--quick)"
	@echo "make risk            the lowest risk tier this change may have"
	@echo "make hooks           test every pushed commit first (.githooks/pre-push)"
	@echo "make lint            ruff, trazo's own rules, mypy, shellcheck, actionlint and the browser scripts"
	@echo "make lint-js         only the browser scripts (needs Node); also lint-python, lint-shell, typecheck"
	@echo "make typecheck-baseline, js-baseline  drop findings you fixed from the mypy and browser script baselines"
	@echo "make test-lint       tests of the lint rules, the baselines and the commit message hook"
	@echo "make test-package    trazo unit tests, a process per module (JOBS=N at a time, SHARD=I/N one part)"
	@echo "make test-template   render the template (with and without the example), verify builds"
	@echo "make test-update     update a v0.6.0 trazo new paper to HEAD, verify; trazo update between tags"
	@echo "make test-acceptance  unit tests of the acceptance harness"
	@echo "make test-fuzz       unit tests of the Bombadil UI fuzz runner"
	@echo "make fuzz            run Bombadil UI fuzz suites (FUZZ_TIME=45s, FUZZ_TARGET=preview|diagram|table)"
	@echo "make acceptance      acceptance n1 + n2 (CHANGED_FROM=<ref> limits it; ACCEPTANCE_ARGS=--online makes the seed)"
	@echo "make acceptance-auto  automatic acceptance: AUTO=push|tag (pre-push runs it); cached"
	@echo "make test-linux      the CI steps in a Debian container (needs Docker)"
	@echo "make template-agents refresh template/.agents and template/.claude skills"
	@echo "make template-diagrams  re-export template/figures/diagrams"
	@echo "make template-reference rewrite template/.trazo/templates/reference_universal.docx"
	@echo "make template-variants  store the rendered template variants in trazo"
