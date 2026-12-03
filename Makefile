.PHONY: lint test clean

QMLLINT := $(shell command -v qmllint || echo /usr/lib/qt6/bin/qmllint)

lint:
	$(QMLLINT) plasma/wallpaper/contents/ui/*.qml plasma/controls/contents/ui/*.qml
	python3 -m py_compile cli/lyricwallctl daemon/lyricwalld/*.py daemon/lyricwalld/providers/*.py daemon/lyricwalld/romanize/*.py

test:
	pytest -q

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
