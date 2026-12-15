#!/bin/bash
# push.sh <surah 3-digit> <commit message>   -- pushes /tmp/out/<surah>*.mp3 to main
set -e
S="$1"; MSG="$2"
cd /tmp/wrepo
git fetch -q origin && git reset -q --hard origin/main
FILES=$(ls /tmp/out/${S}*.mp3)
cp $FILES .
# shellcheck disable=SC2086
git add $(for f in $FILES; do basename "$f"; done)
git -c user.name="Instinct QA" -c user.email="qa@instinct.local" commit -q -m "$MSG"
GIT_ASKPASS=/tmp/askpass.sh GIT_TERMINAL_PROMPT=0 git push -q origin HEAD:main
echo "pushed: $(git rev-parse HEAD)"
GIT_ASKPASS=/tmp/askpass.sh GIT_TERMINAL_PROMPT=0 git fetch -q origin
echo "remote: $(git ls-remote origin main | cut -c1-40)"
echo "files for ${S} on origin/main: $(git ls-tree -r --name-only origin/main | grep -c "^${S}")"
