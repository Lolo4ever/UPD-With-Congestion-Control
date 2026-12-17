SERVERS := fixed_window_server adaptive_window_server multi_client_server
BUILD   := build

all: $(SERVERS:%=$(BUILD)/%)

$(BUILD)/%: servers/%.py
    @mkdir -p $(BUILD)
    @printf '#!/usr/bin/python3\n' > $@
    @cat $< >> $@
    @chmod 755 $@

clean:
    @rm -rf $(BUILD)