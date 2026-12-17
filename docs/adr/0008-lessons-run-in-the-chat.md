# Lessons run in the chat, with two panes open and no extra steps after a pass

The first lesson was built around terminal commands the learner ran himself: a hand-case prompt in one pane, a hint command with a wait and a written line before and after, a learn note behind another command, then a written explanation and a separate tutor session once the tests passed. In practice he asked every question in the chat, never used the hint command, and found three panes and several tabs confusing. So a lesson now runs from the chat. He keeps the editor and a tests pane open, the agent asks the hand-case questions, gives the help, runs every command and records what happened.

This changes parts of decision 7. Attempt before explanation stays, and so does the rule that no agent writes kernel code. The cost on hints, a wait and two written lines, is dropped: in a conversation he already says what he thinks is wrong, and the agent logs the level of help it gave. The written explanation and the separate tutor session are dropped as too much process this early in the project.

## Considered Options

- **Keep the terminal flow and add a chat alongside it.** Rejected: two places to look, and the log would keep saying no help was used when a great deal was.
- **Keep the written explanation and the tutor session as gates.** Rejected for now. They can come back for a later stage if passing the tests stops being a good sign of understanding.

## Consequences

Help is cheaper to get than decision 7 intended, so the safeguard is the agent's own discipline: Socratic by default, plain only for forgotten facts and syntax, never the code. Python syntax turned out to block more than the algorithm did, so each lesson now opens with a toolbox of the syntax it needs, and the syntax that mattered goes onto flashcards. The later rewrite from decision 7 is kept as the one check on what was retained, and the agent resets the file for it. Flashcards are capped at four per stage, after a first draft of sixteen proved far too many to keep up.

## Amended 2026-12-17

The chat is now a tutor agent in a third pane of the same tab, under the tests, so a lesson needs only that one tab. The session that runs matches and builds stays separate as the orchestrator, and its context is no longer spent on lesson talk. The tutor follows `lessons/tutor.md`, which is now the one place the rules for running a lesson are written, and it is started without tools that edit files.
