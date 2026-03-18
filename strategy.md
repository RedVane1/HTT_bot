# HTT Bot Strategy

## Overview

The HTT Bot evaluates positions using a **threat-based window heuristic** and searches the game tree with **minimax + alpha-beta pruning**, parallelized across root moves. The design is heavily influenced by the game's unique mechanic: **each player places 2 pieces per turn**, which makes fork creation the dominant winning strategy.

---

## Position Evaluation

### Window Scanning

The evaluator scans every **window of 6 consecutive cells** along each of the 3 hex axes (q-axis: direction `(1,0)`, r-axis: `(0,1)`, s-axis: `(1,-1)`) that overlaps at least one occupied cell. For each window:

| Window contents | Score contribution |
|---|---|
| Mixed (X and O both present) | 0 — blocked for both players |
| Only X pieces (count = k) | `+WINDOW_SCORES[k]` |
| Only O pieces (count = k) | `−WINDOW_SCORES[k] × DEFENSE_MULTIPLIER` |

Score is always expressed from **X's perspective** (positive = good for X).

### Threat Weights

The scores grow **exponentially** to reflect the urgency of near-wins:

| Pieces in window | Score |
|---|---|
| 1 | 1 |
| 2 | 5 |
| 3 | 30 |
| 4 | 200 |
| 5 | 2 000 |
| 6 (win) | 100 000 |

A 5-in-a-row (open on at least one end) scores 2000, which dwarfs all other threats. This means the bot will always prioritize creating or blocking imminent 5-in-a-row threats.

### Defense Multiplier

O's threats are weighted at `1.1×` compared to equivalent X threats. This slight asymmetry encourages the bot to be *somewhat more defensive* — appropriate because with 2 moves per turn, you can partially block while also extending your own line. Without this bias, an engine playing O would undervalue threats and give X an edge.

---

## The Two-Move Fork Advantage

The most important strategic insight for this game variant is that **2 placements per turn enables fork creation**:

- Placing 2 pieces simultaneously can create **2 independent 5-in-a-row threats**.
- The opponent has only 2 blocking moves, so one double-5 threat **cannot be stopped**.
- Even a single open 5-in-a-row is very strong: the opponent must use one of their two moves to block it, giving you the other move "for free".

**Implications:**
1. **Value fork setups highly.** A position that creates two simultaneous 4-in-a-row threats (each needing extension to 5) forces the opponent into defense.
2. **Centralize.** Pieces near existing clusters threaten multiple axes simultaneously. The marginal cost of switching between attacks is lower from a central position.
3. **Don't waste moves on isolated pieces.** A lone piece far from the action contributes to no existing threats. Both placements should reinforce the same cluster or create two nearby threats.

The minimax search **discovers forks automatically** because the branching factor considers all pairs of candidate cells, including those that create threats on different axes simultaneously.

---

## Search Algorithm

### Minimax with Alpha-Beta Pruning

Standard minimax from X's perspective (X maximizes, O minimizes). Each **node in the tree is one full turn** (2 placements). This is important: searching at the "turn" level rather than the "placement" level captures the synergy of two-piece combos naturally.

### Move Generation

1. **Candidate cells**: all empty cells within hex-distance `radius` of any existing piece. The board is infinite, so we must bound the search.
2. **Pruning candidates**: cells are scored by `cell_score()` (see below) and only the top N are kept.
3. **Move pairs**: `itertools.combinations(candidates, 2)` — order within a turn doesn't matter.

| Search depth | Candidate radius | Max candidates | Max pairs |
|---|---|---|---|
| Root (≥ 3) | 3 | 18 | C(18,2) = 153 |
| Mid (2) | 2 | 12 | C(12,2) = 66 |
| Deep (1) | 2 | 8 | C(8,2) = 28 |

### Per-Cell Heuristic (`cell_score`)

Before generating pairs, each candidate cell is scored individually to guide move ordering. The score estimates the **delta in evaluation** from placing there:

- For own lines: compute the marginal window-score gain across all 6-windows touching this cell.
- For opponent threats: add a blocking bonus (90% of the threat value removed).

Better move ordering at the top of the search tree is the single most impactful optimization for alpha-beta pruning efficiency.

### Parallel Search

Root moves are dispatched to `ProcessPoolExecutor` workers. Each process runs a fully independent alpha-beta search on its assigned subtree with initial bounds `[-∞, +∞]`. Results are collected and the best move selected.

This sacrifices root-level alpha-beta pruning (no shared bound state across processes) but achieves near-linear CPU utilization for the most expensive part of the search (the first ply has the most work).

---

## Limitations and Future Improvements

- **Transposition table**: board states reached via different move orderings would be looked up instead of re-evaluated. Especially effective in this game where many paths converge.
- **Iterative deepening with time control**: search depth 1, 2, 3… until a time budget is exhausted. Always returns the best-so-far move.
- **Better candidate selection**: a shallow NN or MCTS rollouts to identify more promising candidate cells rather than pure heuristic scoring.
- **Opening book**: the game is relatively well-structured in the first few turns (near origin); pre-computed optimal early responses would improve play quality at low depth settings.
- **Shared alpha-beta at root**: instead of independent searches per worker, use a shared-memory structure (e.g. `multiprocessing.Value`) to propagate alpha/beta updates across workers.