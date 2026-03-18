# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Stockfish-style bot for **Hexagonal Tic-Tac-Toe** (HTT), plus a human-vs-bot interface. The project is greenfield — build it from scratch.

## Game Rules

- Played on an **infinite hexagonal grid** using **axial coordinates** `(q, r)`.
- Hexagons are **pointy-side up**.
- Win condition: **6 in a row** along any of the 3 hexagonal axes (q, r, or s where s = -q-r).
- **First move**: X always places at `(0,0)` — this move is implicit and never recorded in notation.
- **Turn structure**: After the first move, turns alternate X/O. Each turn consists of **exactly 2 placements** for the active player.

## HTT Notation (v1)

```
<game>       ::= <metadata>? <turn>*
<metadata>   ::= <data>* ";" "\n"?
<data>       ::= <key> "[" <value> "]"
<turn>       ::= <coordinate> <coordinate> ";" "\n"?
<coordinate> ::= "[" <integer> "," <integer> "]"
```

- Metadata ends with `;`. Metadata keys: `version`, `name`, `platform`, `utcdatetime`, `playercross`, `playercircle`, `timecontrol`, `endreason` (`win`|`time`|`resign`|`draw`), `winner` (`cross`|`circle`).
- `timecontrol` format: `<basetime>[+<increment>]` (absolute or Fischer).
- After the implicit X `[0,0]`, the **first recorded turn is O**.
- Coordinates are `[q, r]` in axial order.

Example: `name[GameName]playercross[Alice]playercircle[Bob];[-5,1][-1,-1];[-2,-1][-3,-1];`

## Architecture

### Language & Build
- Use **Python 3.10+** (or C++ if performance demands it — decide early).
- Entry points: `engine.py` (bot logic), `interface.py` (human-vs-bot UI).
- The bot should emit valid HTT notation for completed games.

### Core Modules

1. **`board.py`** — Board state using axial coordinates. Supports infinite extent (use a dict/hashmap). Implements win detection along all 3 hex axes.

2. **`notation.py`** — HTT notation parser and serializer. Reconstructs game state from notation strings.

3. **`evaluator.py`** — Position evaluation heuristic (see `strategy.md`). Returns a numeric score from X's perspective.

4. **`search.py`** — Minimax with alpha-beta pruning, multithreaded across root moves. Bounded search space: only consider moves within a configurable radius (e.g., 5 cells) of existing pieces — do not search the full infinite grid.

5. **`engine.py`** — CLI entry point for the bot. Accepts board state (HTT notation), returns best move(s) in HTT notation.

6. **`interface.py`** — Interactive human-vs-bot game loop. Renders the board, accepts coordinate input, calls the engine.

### Strategy

Document the evaluation heuristic in **`strategy.md`**. Key ideas to implement:
- Count open lines of length 1–5 along each axis, weighted exponentially.
- Penalize opponent threats heavily (defensive urgency).
- Bonus for central clustering and flexibility (multiple axes threatened simultaneously).
- The two-moves-per-turn mechanic means combo threats (fork setups) are disproportionately strong — weight 2-ply forks accordingly.

### Search Design

- **Multithreading**: parallelize over candidate root moves using `concurrent.futures.ThreadPoolExecutor` (or `ProcessPoolExecutor` for CPU-bound Python).
- **Move generation**: generate moves only within a bounding box of existing pieces + a configurable expansion radius. At depth > 2, tighten the radius.
- **Turn representation**: each "turn" in the game tree is a pair of placements, so the branching factor is `O(n²)` where n = candidates in radius. Prune aggressively.

## Commands

```bash
python engine.py --notation "<HTT notation string>" --depth 4   # get best move
python engine.py --depth 3 --workers 4                          # start from scratch (O to move)
python interface.py                                              # play as X vs bot
python interface.py --play O --depth 4                          # play as O, deeper search
python -m pytest tests/                                         # run all tests
python -m pytest tests/test_board.py                            # run single test file
```
