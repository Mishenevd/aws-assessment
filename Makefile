.PHONY: help init validate plan apply test destroy clean security-scan fmt lint all check \
        venv venv-clean test-setup unit-test

VENV_DIR := .venv
PY       := $(VENV_DIR)/bin/python
PIP      := $(PY) -m pip

# Create venv if missing, and ensure pip is up to date
$(VENV_DIR)/bin/activate:
	@echo "🐍 Creating virtual environment in $(VENV_DIR)..."
	@python3 -m venv $(VENV_DIR)
	@echo "⬆️  Upgrading pip..."
	@$(PIP) install -q --upgrade pip setuptools wheel
	@echo "✅ Virtual environment ready"

venv: $(VENV_DIR)/bin/activate ## Create local Python virtual environment

venv-clean: ## Remove local Python virtual environment
	@echo "🧹 Removing virtual environment..."
	@rm -rf $(VENV_DIR)
	@echo "✅ Removed $(VENV_DIR)"

# Default target
help: ## Show this help message
	@echo "Unleash Assessment - Available targets:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "Quick Start:"
	@echo "  1. make init         - Initialize Terraform"
	@echo "  2. make plan         - Review changes"
	@echo "  3. make apply        - Deploy infrastructure"
	@echo "  4. make set-password - Configure Cognito password"
	@echo "  5. make test         - Run integration tests"
	@echo "  6. make destroy      - Tear down infrastructure"
	@echo ""
	@echo "Python env:"
	@echo "  - make venv          - Create .venv"
	@echo "  - make venv-clean    - Remove .venv"

init: ## Initialize Terraform
	@echo "🔧 Initializing Terraform..."
	terraform init

validate: init ## Validate Terraform configuration
	@echo "🔍 Validating Terraform..."
	terraform validate
	@echo "🎨 Checking formatting..."
	terraform fmt -check -recursive || terraform fmt -recursive

plan: validate ## Generate Terraform plan
	@echo "📋 Generating Terraform plan..."
	@if [ ! -f terraform.tfvars ]; then \
		echo "❌ terraform.tfvars not found!"; \
		echo "   Create it from terraform.tfvars.example"; \
		exit 1; \
	fi
	terraform plan -out=tfplan

apply: plan ## Deploy infrastructure
	@echo "🚀 Deploying infrastructure..."
	terraform apply tfplan
	@rm -f tfplan
	@echo ""
	@echo "✅ Deployment complete!"
	@echo ""
	@$(MAKE) outputs

outputs: ## Show Terraform outputs
	@echo "📊 Infrastructure Outputs:"
	@echo "=========================="
	@terraform output
	@echo ""
	@echo "⚠️  NEXT STEPS:"
	@echo "1. Run 'make set-password' to configure Cognito password"
	@echo "2. Run 'make test' to verify deployment"

set-password: ## Set Cognito user password (interactive)
	@echo "🔐 Setting Cognito password..."
	@echo ""
	@USER_POOL_ID=$$(terraform output -raw cognito_user_pool_id 2>/dev/null); \
	if [ -z "$$USER_POOL_ID" ]; then \
		echo "❌ Cannot get User Pool ID. Is infrastructure deployed?"; \
		exit 1; \
	fi; \
	read -p "Enter username (email): " USERNAME; \
	read -sp "Enter new password: " PASSWORD; \
	echo ""; \
	aws cognito-idp admin-set-user-password \
		--user-pool-id $$USER_POOL_ID \
		--username $$USERNAME \
		--password $$PASSWORD \
		--permanent \
		--region us-east-1
	@echo ""
	@echo "✅ Password set successfully!"

test-setup: venv ## Install test dependencies (in venv)
	@echo "📦 Installing Python dependencies (venv)..."
	@$(PIP) install -q -r test/requirements.txt
	@echo "✅ Dependencies installed"

unit-test: venv ## Run Lambda unit tests (in venv)
	@echo "🧪 Running Lambda unit tests..."
	@$(PIP) install -q -r lambda/requirements-test.txt
	@echo ""
	@echo "Testing dispatcher Lambda..."
	@cd lambda/dispatcher && $(PY) -m pytest test_handler.py -v --cov=handler --cov-report=term
	@echo ""
	@echo "Testing greeter Lambda..."
	@cd lambda/greeter && $(PY) -m pytest test_handler.py -v --cov=handler --cov-report=term
	@echo ""
	@echo "✅ Unit tests complete!"

test: test-setup ## Run integration tests
	@echo "🧪 Running integration tests..."
	@echo ""
	@USER_POOL_ID=$$(terraform output -raw cognito_user_pool_id 2>/dev/null); \
	CLIENT_ID=$$(terraform output -raw cognito_user_pool_client_id 2>/dev/null); \
	US_EAST_1_URL=$$(terraform output -raw us_east_1_api_endpoint 2>/dev/null); \
	EU_WEST_1_URL=$$(terraform output -raw eu_west_1_api_endpoint 2>/dev/null); \
	if [ -z "$$USER_POOL_ID" ]; then \
		echo "❌ Cannot get outputs. Is infrastructure deployed?"; \
		exit 1; \
	fi; \
	read -p "Enter username (email): " USERNAME; \
	read -sp "Enter password: " PASSWORD; \
	echo ""; \
	echo ""; \
	$(PY) test/test_deployment.py \
		--user-pool-id $$USER_POOL_ID \
		--client-id $$CLIENT_ID \
		--username $$USERNAME \
		--password $$PASSWORD \
		--us-east-1-url $$US_EAST_1_URL \
		--eu-west-1-url $$EU_WEST_1_URL

destroy: ## Destroy all infrastructure
	@echo "⚠️  WARNING: This will destroy all infrastructure!"
	@echo ""
	@read -p "Are you sure? (type 'yes' to confirm): " CONFIRM; \
	if [ "$$CONFIRM" = "yes" ]; then \
		echo "🗑️  Destroying infrastructure..."; \
		terraform destroy; \
		echo "✅ Infrastructure destroyed"; \
	else \
		echo "❌ Destroy cancelled"; \
	fi

clean: ## Clean temporary files
	@echo "🧹 Cleaning temporary files..."
	@rm -f tfplan
	@rm -rf .terraform/
	@rm -f .terraform.lock.hcl
	@rm -rf test/__pycache__/
	@rm -rf lambda/**/__pycache__/
	@echo "✅ Cleanup complete"

security-scan: ## Run security scans (requires tfsec, checkov)
	@echo "🔒 Running security scans..."
	@echo ""
	@echo "Running tfsec..."
	@if command -v tfsec >/dev/null 2>&1; then \
		tfsec . --minimum-severity MEDIUM; \
	else \
		echo "⚠️  tfsec not installed. Install: brew install tfsec"; \
	fi
	@echo ""
	@echo "Running Checkov..."
	@if command -v checkov >/dev/null 2>&1; then \
		checkov -d . --framework terraform --quiet; \
	else \
		echo "⚠️  checkov not installed. Install: $(PIP) install checkov (or pipx install checkov)"; \
	fi

fmt: ## Format Terraform files
	@echo "🎨 Formatting Terraform files..."
	terraform fmt -recursive
	@echo "✅ Formatting complete"

lint: venv ## Lint Python code (requires pylint in venv)
	@echo "🔍 Linting Python code..."
	@if $(PY) -c "import pylint" >/dev/null 2>&1; then \
		$(PY) -m pylint lambda/greeter/handler.py lambda/dispatcher/handler.py test/test_deployment.py || true; \
	else \
		echo "⚠️  pylint not installed in venv. Install: $(PIP) install pylint"; \
	fi

all: init validate unit-test plan apply test ## Run complete deployment and test workflow

# Verify prerequisites
check: ## Check prerequisites
	@echo "🔍 Checking prerequisites..."
	@echo ""
	@command -v terraform >/dev/null 2>&1 && echo "✅ Terraform installed" || echo "❌ Terraform not found"
	@command -v python3 >/dev/null 2>&1 && echo "✅ Python 3 installed" || echo "❌ Python 3 not found"
	@command -v aws >/dev/null 2>&1 && echo "✅ AWS CLI installed" || echo "❌ AWS CLI not found"
	@aws sts get-caller-identity >/dev/null 2>&1 && echo "✅ AWS credentials configured" || echo "❌ AWS credentials not configured"
	@[ -f terraform.tfvars ] && echo "✅ terraform.tfvars exists" || echo "⚠️  terraform.tfvars not found (copy from terraform.tfvars.example)"