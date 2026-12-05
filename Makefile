.PHONY: install run test benchmark docker-up docker-down clean

install:
	pip install -e ".[dev]"
	cd frontend && npm install

run:
	docker compose up --build

test:
	pytest tests/

benchmark:
	python -m wealthpilot.monitoring.benchmarks

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down -v

clean:
	rm -rf .pytest_cache data/*.db frontend/dist
