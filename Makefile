.PHONY: check install

## check: agy's validator, the merge guard's and drift self-test, and drift against the claude repo
check:
	agy plugin validate --strict .
	python3 -I hooks/guard-main.py --test
	python3 -I scripts/drift.py --test
	python3 -I scripts/drift.py

## install: copy the plugin files (only) into agy; rerun after every change, agy copies, it doesn't link
install:
	rm -rf build && mkdir build && cp -R plugin.json hooks.json hooks skills rules build/
	agy plugin install ./build
