# Run inside the pinned dev shell, for example: nix develop -c make test
.PHONY: build test bench

build:
	./scripts/build.sh

test:
	./scripts/test.sh

# make bench FILE=path/to/big.txt
bench: build
	python3 -B -I tests/bench/bench.py kite-out/kite $(FILE)
