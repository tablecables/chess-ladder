# Rungs are configurations of shared modules, not separate engines

The obvious layout is one self-contained engine per stage. We instead build one search with a swappable evaluator, and one net interface shared by the searchless player, the tree-search player and self-play. A rung is a named configuration of these. This isolates each stage's gain to the one part that changed, where separate engines would differ in many small ways at once.

## Consequences

No stage's code can be read in isolation as a complete engine, which costs some clarity for a reader who wants to study one method alone. The kernels fill that role.
