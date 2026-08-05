COMPOSE_FILE := .qapsule/docker-compose.yml

.PHONY: test validate generate run down

test: ## Run domain unit tests in Docker
	docker run --rm \
		-v "$(PWD)/spo2:/app" \
		-w /app \
		python:3.12-slim \
		sh -c "pip install -q -r requirements-dev.txt && pytest tests/ -v"

validate: ## Validate qapsule.yaml
	./qapsule validate

generate: ## Generate .qapsule/ artifacts
	./qapsule generate

run: ## Start the full Qapsule stack
	./qapsule run

down: ## Stop the stack
	docker compose --project-directory "$(PWD)" -f "$(COMPOSE_FILE)" down
