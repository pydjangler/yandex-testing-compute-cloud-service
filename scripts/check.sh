#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
# Отдельные БД и сеть для каждого запуска. Порты на хосте не требуются.
project="compute-check-$$"
compose() { docker compose -p "$project" -f compose.yaml "$@"; }
cleanup() {
    if [ "$?" -ne 0 ]; then compose logs --tail=60 api providers db; fi
    compose down --volumes --remove-orphans --rmi local
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
export DISCOUNT_THRESHOLD_HOURS=100 DISCOUNT_PERCENT=10
compose build api
compose up -d --wait api
if [ -n "${REPORT_DIR:-}" ]; then
    mkdir -p "$REPORT_DIR"
    export PYTEST_ADDOPTS="--junitxml=/report/pytest.xml"
    compose run --rm --no-deps -e PYTEST_ADDOPTS -v "$REPORT_DIR:/report" tests
else
    compose run --rm --no-deps tests
fi
