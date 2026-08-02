.PHONY: run run-demo train test lint format typecheck check clean

run-demo:
	docker compose up --build

train:
	@echo "Chạy script huấn luyện..."
	cd training && python scripts/train.py

run-backend:
	cd web_demo/backend && uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

test:
	pytest web_demo/backend/tests/ -v

lint:
	ruff check web_demo/backend/src/ web_demo/backend/tests/

format:
	ruff format web_demo/backend/src/ web_demo/backend/tests/

typecheck:
	mypy web_demo/backend/src/

check: lint format test

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name .pytest_cache -exec rm -rf {} +
	find . -type d -name .ruff_cache -exec rm -rf {} +
