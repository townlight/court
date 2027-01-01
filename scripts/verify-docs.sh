#!/usr/bin/env bash
set -euo pipefail
for file in README.md README.txt USER-MANUAL.md USER-MANUAL.txt CHANGELOG.md docs/index.html AGENTS.md MILESTONE_0_7_DONE.md; do
  if [[ ! -f "$file" ]]; then
    echo "VERIFY-DOCS: FAILED missing $file"
    exit 1
  fi
  for pattern in CivicUtility civicutility CivicElections civicelections "0.1.1.dev0" "~=0.2" "MIT License" "MIT license" "Shipping v0.1.2" "product-ready" "product ready" "production-ready" "production ready" "1.3.0.dev4" "Ã¢" "â"; do
    if grep -Fq "$pattern" "$file"; then
      echo "VERIFY-DOCS: FAILED stale marker '$pattern' found in $file"
      exit 1
    fi
  done
done
for file in CONTRIBUTING.md LICENSE LICENSE-CODE LICENSE-DOCS SECURITY.md SUPPORT.md CODE_OF_CONDUCT.md docs/architecture.md docs/architecture-civiccourt.svg docs/github-discussions-seed.md install-manifest.json docs/AGENT-API.md docs/llms.txt; do
  if [[ ! -f "$file" ]]; then
    echo "VERIFY-DOCS: FAILED missing $file"
    exit 1
  fi
done
echo "VERIFY-DOCS: PASSED"
