# على Windows: make PYTHON=python <command>
PYTHON ?= python3
PORT ?= 8000

.PHONY: add validate serve

add:
	$(PYTHON) scripts/add_prompt.py

validate:
	$(PYTHON) scripts/validate.py

serve:
	@echo "http://localhost:$(PORT)"
	$(PYTHON) -m http.server $(PORT) --bind 127.0.0.1
