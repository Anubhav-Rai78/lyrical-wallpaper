.PHONY: help install uninstall test lint restart-plasma clean

help:
	@echo "LyricalWallpaper (lyrical-wallpaper) Makefile"
	@echo ""
	@echo "Targets:"
	@echo "  install         Run install.sh"
	@echo "  uninstall       Run uninstall.sh"
	@echo "  test            Run pytest test suite"
	@echo "  lint            Run Python compile and QML lint checks"
	@echo "  restart-plasma  Restart Plasma Shell user service"
	@echo "  clean           Clean up python bytecode and cache artifacts"

install:
	./install.sh

uninstall:
	./uninstall.sh

test:
	PYTHONPATH=daemon pytest -v

lint:
	python3 -m py_compile cli/lyricwallctl cli/lyricwall-gui daemon/lyricwalld/*.py daemon/lyricwalld/providers/*.py daemon/lyricwalld/romanize/*.py
	@if command -v qmllint >/dev/null 2>&1; then qmllint plasma/wallpaper/contents/ui/*.qml plasma/controls/contents/ui/*.qml plasma/dock/contents/ui/*.qml; fi

restart-plasma:
	systemctl --user restart plasma-plasmashell || true

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

