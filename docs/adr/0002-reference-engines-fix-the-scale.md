# Reference engines from a public rating list fix the scale

Ratings from our own pool are only comparable inside the pool, yet the headline needs a number a reader can place. We include open-source engines at pinned versions from the CCRL rating list as reference engines, let one of them fix the scale, and state the headline as the strongest reference engine beaten. Their published ratings are shown next to their Harness Elo and never mixed with it.

## Considered Options

- **Stockfish's strength limiter as the scale.** Rejected as the primary reference: it weakens play by injecting random mistakes, which makes a noisy opponent, and its labels were calibrated at a much slower time control. It stays in the pool as a secondary reference.
- **Human ratings and famous machines as reference lines.** Rejected for the plot: they are on a different scale that the harness cannot measure. They belong in prose with that caveat.

## Consequences

Published ratings come from a slower time control than ours, so measured gaps between reference engines will differ from published gaps. That difference is reported, not corrected.
