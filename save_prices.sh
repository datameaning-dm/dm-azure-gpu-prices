#!/usr/bin/env bash
# Save this week's data/ as one new commit on the branch weekly-prices. main takes changes only through a pull
# request, so the weekly run never pushes there. The new commit holds main's current scripts with the new data, and
# always follows the branch's last commit, so nothing is ever overwritten and the push is never forced.
#   ./save_prices.sh "Prices fetched 2026-12-21"
set -euo pipefail
branch=weekly-prices
git add data
tree=$(git write-tree)
git reset -q
if git fetch -q origin "+refs/heads/$branch:refs/remotes/origin/$branch" 2>/dev/null; then parent="refs/remotes/origin/$branch"; else parent=HEAD; fi
commit=$(git commit-tree "$tree" -p "$parent" -m "$1")
git push origin "$commit:refs/heads/$branch"
echo "saved $commit on $branch"
