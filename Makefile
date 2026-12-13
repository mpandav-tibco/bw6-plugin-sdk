BW_HOME ?= /Users/milindpandav/tibco_home/bw6/6.12
DESCRIPTOR ?= examples/demo-tools/palette.yaml
OUT ?= examples/demo-tools/build
CLI := ./bin/palettekit

.PHONY: test generate build install uninstall clean demo

test:
	python3 -m unittest discover -s tests -v

generate:
	$(CLI) generate -d $(DESCRIPTOR) -o $(OUT)

build:
	$(CLI) build -d $(DESCRIPTOR) -o $(OUT) --bw-home $(BW_HOME) --no-install

install:
	$(CLI) install -d $(DESCRIPTOR) -o $(OUT) --bw-home $(BW_HOME)

uninstall:
	$(CLI) uninstall -d $(DESCRIPTOR) -o $(OUT) --bw-home $(BW_HOME) --purge

clean:
	$(CLI) clean -o $(OUT)

demo: build install
