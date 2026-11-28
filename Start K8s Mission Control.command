#!/bin/bash
# Double-click in Finder. First run installs everything; later runs just open the lab.
cd "$(dirname "$0")"
exec ./scripts/install-mac.sh "$@"
