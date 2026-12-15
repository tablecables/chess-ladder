# Intervals come from resampling opening pairs, not from the rating tool

Ordo fits the ratings, and it can also simulate error bars. We do not use that. The 95% intervals come from refitting many resampled copies of the results, where the unit resampled is an opening pair: the two games two players played from one opening, one with each colour.

Three reasons. The two games of a pair are not independent, and resampling whole pairs respects that for any number of players, which a per-game simulation does not. The resampling assumes nothing about how often games are drawn. And Ordo's simulation loops forever on a two-player pool when it is also asked to fit the draw rate, which we hit on 2026-12-15.

## Consequences

A resample can lose the handful of results that linked two groups of players. The gap is then unbounded in that resample, and if this happens often enough the interval is reported as having no limit on that side. That is the honest answer when a gap rests on a few upsets, and it shows where the pool needs players in between.

Ordo's default scale puts a 76% score at 202 points, slightly off the standard Elo curve. We set it to `400 * log10(0.76 / 0.24)`, which makes Ordo match the standard curve and the Stage 0 kernel exactly.
