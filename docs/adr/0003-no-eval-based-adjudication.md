# No evaluation-based adjudication in rated games

Match runners can end a game early when both players report a decisive or drawn evaluation, which saves a lot of time. We do not use this in rated games between different kinds of player, because a material-counting engine, a neural evaluation and a policy net report evaluations on different scales, or none at all. Games end by the rules of chess, a tablebase result or a fixed move cap, and every game stores why it ended.

## Consequences

Rated matches take longer, and players that cannot convert a won position lose points for it. That is intended: converting a win is part of playing strength.
