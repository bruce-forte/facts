# Development tasks. Nothing here ships: the plugin is solution/.
# Run `make` for the list.

PYTHON ?= python3
TESTS = -B -m unittest discover -s tests

.PHONY: help test test-fast test39 check validate try try-nopython vendor clean

help:  ## this list
	@awk -F':.*## ' '/^[a-z0-9-]+:.*## /{printf "  make %-13s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

test:  ## tests on the system Python
	$(PYTHON) $(TESTS)

test-fast:  ## the same tests, one file per process, eight at a time; fails when any file does
	cd tests && ls test_*.py | xargs -P 8 -n 1 $(PYTHON) -B -m unittest -q

test39:  ## tests on Python 3.9, the oldest we support (needs uv)
	uv run --no-project --python 3.9 python $(TESTS)

validate:  ## claude plugin validate, for the plugin and the marketplace file
	claude plugin validate solution
	claude plugin validate .

check: test test39  ## both test runs, then ./check
	./check

try:  ## try the plugin on another project: make try P=~/some-project
	@test -n "$(P)" || { echo "usage: make try P=~/some-project"; exit 2; }
	@test -d "$(P)" || { echo "Folder not found: $(P)"; exit 2; }
	./try-plugin "$(P)"

try-nopython:  ## the same with python3 hidden, to see the one warning: make try-nopython P=~/some-project
	@test -n "$(P)" || { echo "usage: make try-nopython P=~/some-project"; exit 2; }
	@test -d "$(P)" || { echo "Folder not found: $(P)"; exit 2; }
	tests/without-python3 ./try-plugin "$(P)"

vendor:  ## fetch the pinned validator again (the one network call, development only)
	rm -rf solution/vendor/fastjsonschema build/vendor
	uv pip install --quiet --no-compile --target build/vendor fastjsonschema==2.21.2
	cp -R build/vendor/fastjsonschema solution/vendor/fastjsonschema
	cp build/vendor/fastjsonschema-2.21.2.dist-info/licenses/LICENSE build/vendor/fastjsonschema-2.21.2.dist-info/licenses/AUTHORS solution/vendor/fastjsonschema/
	rm -rf build

clean:  ## remove caches
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
