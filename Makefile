TF_DIRS := bootstrap modules/vpc modules/security environments/dev

.PHONY: fmt validate lint
fmt:
	@for dir in $(TF_DIRS); do terraform -chdir=$$dir fmt -recursive; done

validate:
	@set -e; for dir in $(TF_DIRS); do terraform -chdir=$$dir init -backend=false -input=false; terraform -chdir=$$dir validate; done

lint:
	@command -v tflint >/dev/null || { echo "tflint is required"; exit 1; }
	@for dir in $(TF_DIRS); do tflint --chdir=$$dir; done
