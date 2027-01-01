#!/bin/sh
# Healthy while /sync/status is younger than three sync intervals (#1799). A stopped or hanging sync leaves
# the old file behind; the page only notices three intervals after that, this check one.
set -eu
limit=$(( ${SYNC_SECONDS:-600} * 3 ))
test -s /sync/status
test $(( $(date +%s) - $(stat -c %Y /sync/status) )) -lt "$limit"
