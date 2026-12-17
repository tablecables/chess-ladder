#!/bin/sh
# Start the tutor for one kernel lesson: an agent to chat to while writing the kernel.
# Usage: scripts/tutor.sh stage2
#
# The tutor follows lessons/tutor.md. It can read the repo and, without asking,
# run the lesson commands, the kernel tests and one-line Python. It has no
# tools that edit files.
set -eu
stage=${1:?usage: scripts/tutor.sh <stage>}
cd "$(git rev-parse --show-toplevel)"
if [ ! -f "lessons/$stage/sealed.json" ]; then
  echo "There is no lesson called $stage." >&2
  exit 2
fi
exec claude --name "$stage tutor" \
  --append-system-prompt "$(cat lessons/tutor.md)

The lesson you are tutoring is $stage. Wait for Colin to say he is ready, then start at step 1." \
  --disallowedTools "Edit" "Write" "NotebookEdit" \
  --allowedTools "Bash(uv run python -m lessons *)" "Bash(uv run python -m lessons.seal open *)" \
                 "Bash(uv run python -c *)" "Bash(uv run pytest kernels*)"
