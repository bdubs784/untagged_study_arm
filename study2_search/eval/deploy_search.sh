#!/usr/bin/env bash
# Deploy the search experiment's code to the Pi's study folder (~/untagged_study_arm). Run from the setup repo in Git
# Bash, with Blaine's OK (it changes the Pi):   bash study2_search/eval/deploy_search.sh
#
# Refuses unless the Pi still has exactly the Nov 16 study versions of the three files it changes (so nothing else gets
# overwritten). Backs those up as *.bak_nov17 first, copies, checks every md5, then runs the arm tests on the Pi.
# Undo:   bash study2_search/eval/deploy_search.sh --rollback
set -euo pipefail
PI=blaine@raspberrypi
DST=untagged_study_arm
cd "$(dirname "$0")/../.."
SRC=arm/pi
CHANGED="armlab/modes/grasp.py armlab/cli.py armlab/modes/lab.py"
SYNC="tests/test_locator.py"      # the Pi's copy lacks the Nov 16 search test (checked Nov 17: it passes either way)
NEW="armlab/modes/searchtest.py armlab/modes/relocate.py tests/test_search_strategy.py tests/test_searchtest.py \
     tests/test_relocate.py tests/test_lab_search.py"
declare -A WAS=( [armlab/modes/grasp.py]=b2b4afcadecdc68c6f63a9d252435c08
                 [armlab/cli.py]=d2c743d728827a7f5779b72e65582fce
                 [armlab/modes/lab.py]=661b5b64bd98f236a523dd5edf476c00 )

if [ "${1:-}" = "--rollback" ]; then
  for f in $CHANGED $SYNC; do ssh "$PI" "cp ~/$DST/$f.bak_nov17 ~/$DST/$f"; done
  for f in $NEW; do ssh "$PI" "rm -f ~/$DST/$f"; done
  ssh "$PI" "rm -f ~/$DST/search_eval.py; rm -rf ~/$DST/example_strategy ~/$DST/check_strategy"
  echo "Rolled back to the Nov 16 study code."
  exit 0
fi

for f in $CHANGED; do
  have="$(ssh "$PI" "md5sum ~/$DST/$f" | cut -d' ' -f1)"
  [ "$have" = "${WAS[$f]}" ] || { echo "NOT DEPLOYED: the Pi's $f is $have, not the Nov 16 study version ${WAS[$f]}" >&2; exit 1; }
done
# Deploy exactly what is committed (LF line endings, no uncommitted edits), not the Windows working copy.
[ -z "$(git status --porcelain -- "$SRC" study2_search/eval/search_eval.py study2_search/eval/example_strategy study2_search/eval/check_strategy)" ]   || { echo "NOT DEPLOYED: uncommitted changes under $SRC or study2_search/eval/: commit them first" >&2; exit 1; }
TMP="$(mktemp -d)"
for f in $CHANGED $SYNC $NEW; do mkdir -p "$TMP/$(dirname "$f")"; git show "HEAD:$SRC/$f" > "$TMP/$f"; done
git show HEAD:study2_search/eval/search_eval.py > "$TMP/search_eval.py"
git show HEAD:study2_search/eval/example_strategy/search_strategy.py > "$TMP/example_search_strategy.py"
for f in $CHANGED $SYNC; do ssh "$PI" "cp ~/$DST/$f ~/$DST/$f.bak_nov17"; done
for f in $CHANGED $SYNC $NEW; do scp -q "$TMP/$f" "$PI:$DST/$f"; done
scp -q "$TMP/search_eval.py" "$PI:$DST/search_eval.py"
ssh "$PI" "mkdir -p ~/$DST/example_strategy"
scp -q "$TMP/example_search_strategy.py" "$PI:$DST/example_strategy/search_strategy.py"
ssh "$PI" "mkdir -p ~/$DST/check_strategy"
git show HEAD:study2_search/eval/check_strategy/search_strategy.py > "$TMP/check_search_strategy.py"
scp -q "$TMP/check_search_strategy.py" "$PI:$DST/check_strategy/search_strategy.py"
for f in $CHANGED $SYNC $NEW; do
  want="$(md5sum "$TMP/$f" | cut -d' ' -f1)"
  have="$(ssh "$PI" "md5sum ~/$DST/$f" | cut -d' ' -f1)"
  [ "$want" = "$have" ] || { echo "md5 mismatch on $f after copying: $have vs $want" >&2; exit 1; }
done
echo "Copied; md5s match. Running the arm tests on the Pi..."
ssh "$PI" "cd ~/$DST && python3 -m pytest -q tests 2>&1 | tail -3"
echo "Deployed. Undo with: bash study2_search/eval/deploy_search.sh --rollback"
