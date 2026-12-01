CC := gcc
CFLAGS := -O3 -Wall -Wextra -pthread
PREFIX ?= $(HOME)/.local
BINDIR := $(PREFIX)/bin
DATADIR := $(PREFIX)/share
LIBDIR := $(DATADIR)/veloclick

all: veloclick

veloclick: src/veloclick.c
	$(CC) $(CFLAGS) -o $@ $<

install: veloclick
	mkdir -p $(BINDIR) $(LIBDIR) $(DATADIR)/applications $(DATADIR)/icons/hicolor/scalable/apps
	install -m 755 veloclick $(BINDIR)/veloclick
	install -m 755 gui/veloclick_gui.py $(LIBDIR)/veloclick_gui.py
	install -m 644 gui/theme.py $(LIBDIR)/theme.py
	install -m 644 gui/tray.py $(LIBDIR)/tray.py
	install -m 644 gui/i18n.py $(LIBDIR)/i18n.py
	ln -sf $(LIBDIR)/veloclick_gui.py $(BINDIR)/veloclick-gui
	install -m 644 assets/veloclick.svg $(DATADIR)/icons/hicolor/scalable/apps/veloclick.svg
	sed "s|^Exec=.*|Exec=$(BINDIR)/veloclick-gui|" assets/veloclick.desktop > $(DATADIR)/applications/veloclick.desktop
	chmod 644 $(DATADIR)/applications/veloclick.desktop
	@update-desktop-database $(DATADIR)/applications 2>/dev/null || true
	@gtk-update-icon-cache -f -t $(DATADIR)/icons/hicolor 2>/dev/null || true

uninstall:
	rm -f $(BINDIR)/veloclick $(BINDIR)/veloclick-gui
	rm -rf $(LIBDIR)
	rm -f $(DATADIR)/applications/veloclick.desktop
	rm -f $(DATADIR)/icons/hicolor/scalable/apps/veloclick.svg
	@update-desktop-database $(DATADIR)/applications 2>/dev/null || true

clean:
	rm -f veloclick

.PHONY: all install uninstall clean
