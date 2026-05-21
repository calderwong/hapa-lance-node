.PHONY: install start test self-test

install:
	python3 -m venv .venv
	. .venv/bin/activate && python -m pip install -U pip && python -m pip install -r requirements.txt

start:
	. .venv/bin/activate && python -m hapa_lance_node start

test:
	. .venv/bin/activate && python -m pytest tests

self-test:
	. .venv/bin/activate && python -m hapa_lance_node self-test

