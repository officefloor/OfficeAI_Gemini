#!/usr/bin/env bash
#
# Puts the commit checked out onto main, once main's own checks pass on it. main
# takes only a commit they passed on, and a release's own commit is new, so
# pushing it straight there is refused, after the release is already out.
#
# The commit goes on a branch of its own, where this starts the workflow, as a
# push by a workflow starts none. main's protection does not count a run started
# this way, so once the checks pass, this says so on the commit, as statuses of
# the same names. Should main have moved on meanwhile, it is merged in and
# checked again. The branch is removed once main has it.
#
# The same in OfficeAssistant, each OfficeAI_<provider> and OfficeBootstrap.
#
# Usage: .github/to-main.sh <branch> <workflow> <check>...
#
#   check: the name of a job main requires, such as "Build"
#
# Needs all of the history checked out, and gh signed in, with GH_TOKEN able to
# write contents, actions and statuses.

set -euo pipefail

BRANCH="$1"
WORKFLOW="$2"
shift 2

# Within the 6 hours GitHub gives a job, as a free Mac can be long in coming
DEADLINE=$((SECONDS + 5 * 60 * 60))

for TRY in 1 2 3; do
	git fetch --quiet origin main
	git merge --quiet --no-edit origin/main
	COMMIT="$(git rev-parse HEAD)"
	git push --quiet --force origin "HEAD:refs/heads/$BRANCH"
	gh workflow run "$WORKFLOW" --ref "$BRANCH"

	# The run takes a moment to be listed
	RUN=""
	for _ in $(seq 30); do
		RUN="$(gh run list --workflow "$WORKFLOW" --branch "$BRANCH" --event workflow_dispatch --json databaseId,headSha \
			--jq "[.[] | select(.headSha == \"$COMMIT\")][0].databaseId // empty" || true)"
		[[ -z "$RUN" ]] || break
		sleep 5
	done
	if [[ -z "$RUN" ]]; then
		echo "$WORKFLOW did not start on $BRANCH. Run this job again" >&2
		exit 1
	fi
	echo "Waiting for $* on $COMMIT, run $RUN"

	# One failed look at GitHub is not a check failing
	RESULT="waiting"
	while [[ "$RESULT" == waiting && $SECONDS -lt $DEADLINE ]]; do
		sleep 20
		RESULT="$(gh run view "$RUN" --json status,jobs | jq -r '
			. as $run
			| [ $ARGS.positional[] as $name | (first($run.jobs[] | select(.name == $name)) // { status: "missing" }) ]
			| if all(.[]; .conclusion == "success") then "passed"
				elif $run.status == "completed" or any(.[]; .status == "completed" and .conclusion != "success") then "failed"
				else "waiting" end' --args "$@" || echo waiting)"
	done
	if [[ "$RESULT" != passed ]]; then
		echo "The checks on $BRANCH ended as $RESULT, so main is as it was. See run $RUN, fix main, then run this job again" >&2
		exit 1
	fi

	for CHECK in "$@"; do
		gh api "repos/$GITHUB_REPOSITORY/statuses/$COMMIT" --silent \
			-f state=success -f context="$CHECK" -f description="Passed in run $RUN" \
			-f target_url="https://github.com/$GITHUB_REPOSITORY/actions/runs/$RUN"
	done

	if git push origin HEAD:main; then
		git push --quiet origin --delete "$BRANCH"
		echo "main is now $COMMIT"
		exit 0
	fi
	git fetch --quiet origin main
	if git merge-base --is-ancestor origin/main HEAD; then
		echo "main refused $COMMIT, though its checks passed. See its branch protection" >&2
		exit 1
	fi
	echo "main moved on meanwhile, so bringing that in, and checking again"
done
echo "main kept moving on. Run this job again" >&2
exit 1
