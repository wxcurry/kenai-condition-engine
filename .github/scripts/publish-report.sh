#!/usr/bin/env bash
# Run the supplied build command in a clean checkout for each publication attempt.
set -euo pipefail
: "${RUNNER_TEMP:?}" "${GITHUB_OUTPUT:?}"
scratch=$(mktemp -d "$RUNNER_TEMP/kenai-publish.XXXXXXXX")
tree="$scratch/checkout"
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'

for attempt in 1 2 3; do
  git fetch --no-tags origin refs/heads/main
  base=$(git rev-parse FETCH_HEAD)
  git worktree add --detach "$tree" "$base"
  (cd "$tree" && "$@")
  git -C "$tree" add -- data/public/v1/latest.json data/public/v1/run-history.json data/public/.nojekyll
  if ! git -C "$tree" diff --cached --quiet; then
    git -C "$tree" commit -m 'Update live public report [skip ci]'
  fi
  commit=$(git -C "$tree" rev-parse HEAD)
  pushed=false
  if git push origin "$commit:refs/heads/main"; then
    pushed=true
  fi
  # A push may reach GitHub even if the runner loses its acknowledgement.
  git fetch --no-tags origin refs/heads/main
  tip=$(git rev-parse FETCH_HEAD)
  if [[ "$tip" == "$commit" && ( "$pushed" == true || "$commit" != "$base" ) ]]; then
    echo "public_dir=$tree/data/public" >> "$GITHUB_OUTPUT"
    exit 0
  fi
  git worktree remove --force "$tree"
  if [[ "$tip" == "$base" ]]; then
    echo "Report push failed without a change to main." >&2
    exit 1
  fi
  echo "main changed during attempt $attempt; discarding the obsolete build." >&2
done
echo "main changed on all three attempts; skipping deployment." >&2
exit 1
