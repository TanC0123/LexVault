pipeline {
    agent {
        label 'wsl2-qa'
    }

    options {
        disableConcurrentBuilds()
        timestamps()
        ansiColor('xterm')
        buildDiscarder(logRotator(numToKeepStr: '20', artifactNumToKeepStr: '10'))
        timeout(time: 15, unit: 'MINUTES')
    }

    environment {
        NO_PROXY                = '127.0.0.1,localhost,::1,gitea,jenkins'
        no_proxy                = '127.0.0.1,localhost,::1,gitea,jenkins'
        LEXVAULT_MAIN_REPO      = '/home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计'
        STAGING_PYTHON_VENV     = '/home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计/services/ai-python/.venv'
        QA_JAVA_BASE_URL        = 'http://127.0.0.1:18081'
        QA_AI_BASE_URL          = 'http://127.0.0.1:18001'
        QA_WEB_BASE_URL         = 'http://127.0.0.1:15173'
        QA_EXPECTED_POSTGRES_DB = 'lexvault_staging'
        QA_EXPECTED_REDIS_DB    = '1'
        STAGING_LLM_PROVIDER    = 'mock'
        STAGING_EMBEDDING_PROVIDER = 'hash_semantic'
        MAVEN_OPTS              = '-Xms128m -Xmx512m'
    }

    stages {
        stage('1. Checkout & Offline Toolchain Guard') {
            steps {
                sh '''#!/usr/bin/env bash
                    set -euo pipefail
                    unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true
                    rm -rf tests_qa/allure-results tests_qa/allure-report
                    mkdir -p tests_qa/allure-results

                    echo "=== Build Info ==="
                    echo "Build #${BUILD_NUMBER} | Commit: $(git rev-parse --short HEAD) | Branch: $(git rev-parse --abbrev-ref HEAD)"
                    echo "Commit Msg: $(git log -1 --pretty=%s)"

                    echo "=== Offline Toolchain Verification ==="
                    java -version 2>&1 | head -n 1
                    mvn -v | head -n 1
                    node -v
                    pnpm -v
                    k6 version
                    allure --version
                    "${STAGING_PYTHON_VENV}/bin/pytest" --version
                    "${STAGING_PYTHON_VENV}/bin/playwright" --version

                    if [ -L frontend/node_modules ]; then
                        rm -f frontend/node_modules
                    fi
                '''
            }
        }

        stage('2. L0 DevSecOps Static & Secret Hygiene Gate') {
            steps {
                sh '''#!/usr/bin/env bash
                    set -euo pipefail
                    unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true

                    # 1. Verify .env is never tracked in git
                    if git ls-files --error-unmatch .env >/dev/null 2>&1; then
                        echo "[FATAL] .env file is tracked in Git!" >&2
                        exit 1
                    fi

                    # 2. Scan all Git-tracked text files for hardcoded secrets
                    "${STAGING_PYTHON_VENV}/bin/python" - <<'PY'
import pathlib, re, subprocess, sys

root = pathlib.Path(".").resolve()
tracked = subprocess.check_output(["git", "ls-files"], text=True).splitlines()
patterns = [
    ("API_KEY_SK", re.compile(r"\\bsk-[A-Za-z0-9]{20,}\\b")),
    ("GITHUB_TOKEN", re.compile(r"\\bgh[pousr]_[A-Za-z0-9]{20,}\\b")),
    ("PRIVATE_KEY", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]
skip_ext = (".png", ".jpg", ".jpeg", ".gif", ".pdf", ".docx", ".xlsx", ".zip", ".jar", ".woff2")
findings = []
for rel in tracked:
    rel = rel.strip()
    if not rel or rel.lower().endswith(skip_ext):
        continue
    p = root / rel
    if not p.is_file() or p.stat().st_size > 2_000_000:
        continue
    text = p.read_text(encoding="utf-8", errors="ignore")
    for label, pat in patterns:
        if pat.search(text):
            findings.append(f"{label} in {rel}")
if findings:
    print("[FATAL] Hardcoded secrets detected:", findings, file=sys.stderr)
    sys.exit(1)
print(f"[OK] DevSecOps static secret scan passed across {len(tracked)} tracked files (0 leaks).")
PY

                    # 3. Validate k6 script syntax
                    k6 inspect tests_qa/perf/k6_core_read_slo.js >/dev/null
                    k6 inspect tests_qa/perf/k6_finance_concurrency.js >/dev/null
                    echo "[OK] k6 inspect syntax validation passed."
                '''
            }
        }

        stage('3. L1 Build & Frontend Vitest Gate') {
            steps {
                sh '''#!/usr/bin/env bash
                    set -euo pipefail
                    unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true

                    echo "=== Frontend Offline Install + TypeScript Lint + Vitest Unit Gate + Production Build ==="
                    cd frontend
                    if [ ! -d node_modules/.pnpm ]; then
                        pnpm install --offline --frozen-lockfile
                    fi
                    pnpm run lint
                    pnpm run test:unit
                    pnpm run build
                    cd ..

                    echo "=== Java Spring Boot Offline Package (Fat JAR) ==="
                    cd services/core-java
                    mvn -B -o package -DskipTests || mvn -B package -DskipTests
                '''
            }
        }

        stage('4. Staging Isolated Boot (lexvault_staging + Redis DB 1)') {
            steps {
                sh '''#!/usr/bin/env bash
                    set -euo pipefail
                    unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true
                    bash infra/scripts/staging_env.sh init-db
                    bash infra/scripts/staging_env.sh up
                    bash infra/scripts/staging_env.sh health
                '''
            }
        }

        stage('5. L2 API Matrix & Schemathesis Contract Fuzz') {
            steps {
                sh '''#!/usr/bin/env bash
                    set -euo pipefail
                    unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true
                    "${STAGING_PYTHON_VENV}/bin/pytest" tests_qa/api -v --alluredir=tests_qa/allure-results
                '''
            }
        }

        stage('6. L3 OWASP API/LLM Security & Offline AI Evals Gate') {
            steps {
                sh '''#!/usr/bin/env bash
                    set -euo pipefail
                    unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true
                    "${STAGING_PYTHON_VENV}/bin/pytest" tests_qa/security tests_qa/ai_eval/test_rag_offline_gate.py -v --alluredir=tests_qa/allure-results
                '''
            }
        }

        stage('7. L3 k6 Performance & Concurrency SLO Gate') {
            steps {
                sh '''#!/usr/bin/env bash
                    set -euo pipefail
                    unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true
                    mkdir -p tests_qa/perf/results
                    K6_SUMMARY_OUT="tests_qa/perf/results/k6_core_read_slo_ci.json" \
                        k6 run tests_qa/perf/k6_core_read_slo.js
                    K6_SUMMARY_OUT="tests_qa/perf/results/k6_finance_concurrency_ci.json" \
                        k6 run tests_qa/perf/k6_finance_concurrency.js
                    bash infra/scripts/staging_env.sh reset-data
                '''
            }
        }

        stage('8. L4 Playwright E2E Critical Journeys') {
            steps {
                sh '''#!/usr/bin/env bash
                    set -euo pipefail
                    unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true
                    "${STAGING_PYTHON_VENV}/bin/pytest" tests_qa/e2e -v --alluredir=tests_qa/allure-results
                '''
            }
        }

        stage('9. Safe Deploy to Live Stack (Auto-Rollback Protected)') {
            environment {
                JENKINS_NODE_COOKIE = 'dontKillMe'
            }
            steps {
                sh '''#!/usr/bin/env bash
                    set -euo pipefail
                    unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true
                    bash infra/scripts/deploy_lexvault_safe.sh deploy "${WORKSPACE}"
                '''
            }
        }
    }

    post {
        always {
            sh '''#!/usr/bin/env bash
                set +e
                unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true
                echo "=== [Post] Cleaning up isolated Staging services (Live stack untouched) ==="
                bash infra/scripts/staging_env.sh down || true

                # Ensure Allure always has at least one result entry even if build broke at L0/L1,
                # so the Jenkins Allure History Trend accurately records red-gate builds too.
                mkdir -p tests_qa/allure-results
                if [ -z "$(find tests_qa/allure-results -maxdepth 1 -name '*-result.json' 2>/dev/null)" ]; then
                    "${STAGING_PYTHON_VENV}/bin/python" - <<'PY'
import json, os, time, uuid, pathlib
now = int(time.time() * 1000)
res = {
    "uuid": str(uuid.uuid4()),
    "historyId": "lexvault-ci-early-gate",
    "fullName": "ci.early_gate.static_or_unit_failure",
    "name": f"CI Early Gate Failure (Build #{os.getenv('BUILD_NUMBER', '0')})",
    "status": "failed",
    "stage": "finished",
    "start": now - 1000,
    "stop": now,
    "statusDetails": {
        "message": "Quality gate circuit-breaker tripped at L0/L1 before Staging pytest execution. Live ports untouched."
    },
    "labels": [
        {"name": "epic", "value": "LexVault CI 质量门禁熔断"},
        {"name": "feature", "value": "L0/L1 左移门禁拦截"},
    ],
}
pathlib.Path("tests_qa/allure-results/early-gate-result.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8"
)
PY
                fi
            '''
            allure([
                includeProperties: false,
                jdk: '',
                commandline: 'allure-2.32.2',
                results: [[path: 'tests_qa/allure-results']]
            ])
        }
        failure {
            echo '[CIRCUIT-BREAKER] Quality gate FAILED! Live ports (18080/8000/5173) were NOT modified.'
        }
        success {
            echo '[GATE-PASSED] All L0/L1/L2/L3/L4 gates passed and new release is verified LIVE!'
        }
    }
}
