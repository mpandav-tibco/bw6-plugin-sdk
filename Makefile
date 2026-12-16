# Point BW_HOME at your TIBCO BusinessWorks 6 installation (environment or
# `make <target> BW_HOME=...`); targets that need BW stop with a clear error
# when it is not set. Generation and cleaning work without it.
BW_HOME ?=
DESCRIPTOR ?= examples/demo-tools/palette.yaml
OUT ?= examples/demo-tools/build
CLI := ./bin/palettekit

.PHONY: test generate build install uninstall clean demo check-bw-home

check-bw-home:
	@if [ -z "$(BW_HOME)" ]; then \
		echo "BW_HOME is not set: export it or pass BW_HOME=<path to your BW6 installation>" >&2; \
		exit 1; \
	fi

test:
	python3 -m unittest discover -s tests -v

generate:
	$(CLI) generate -d $(DESCRIPTOR) -o $(OUT)

build: check-bw-home
	$(CLI) build -d $(DESCRIPTOR) -o $(OUT) --bw-home $(BW_HOME) --no-install

install: check-bw-home
	$(CLI) install -d $(DESCRIPTOR) -o $(OUT) --bw-home $(BW_HOME)

uninstall: check-bw-home
	$(CLI) uninstall -d $(DESCRIPTOR) -o $(OUT) --bw-home $(BW_HOME) --purge

clean:
	$(CLI) clean -o $(OUT)

demo: build install
