"""evaluator.py - Position evaluation heuristic for Hexagonal Tic-Tac-Toe.

Strategy: scan every window of WIN_LENGTH (6) consecutive cells along each of
the 3 hex axes that overlaps at least one placed piece. Score each window:
  - Mixed (both X and O): 0  (blocked for both players)
  - Only X pieces: +WINDOW_SCORES[count]
  - Only O pieces: -WINDOW_SCORES[count] * DEFENSE_MULTIPLIER

Score is from X's perspective (positive = good for X, negative = good for O).

See strategy.md for detailed design rationale.
"""

from board import Board, AXES, WIN_LENGTH

# Exponential threat weights; 6 in a row = effectively infinite (capped at 100k)
WINDOW_SCORES: dict[int, float] = {
    0: 0.0,
    1: 1.0,
    2: 5.0,
    3: 30.0,
    4: 200.0,
    5: 2000.0,
    WIN_LENGTH: 100_000.0,
}

# O threats worth slightly more than X's to encourage defensive urgency
DEFENSE_MULTIPLIER = 1.1


def evaluate(board: Board) -> float:
    """Return a numeric score of the position from X's perspective."""
    if board.winner == 'X':
        return 1_000_000.0
    if board.winner == 'O':
        return -1_000_000.0

    score = 0.0
    seen: set[tuple] = set()

    # For every occupied cell, generate all 6-windows along each axis that
    # include it (i.e., windows starting at offsets -5 to 0 from this cell).
    for (q, r) in board.cells:
        for dq, dr in AXES:
            for i in range(WIN_LENGTH):
                start = (q - i * dq, r - i * dr)
                key = (start, dq, dr)
                if key in seen:
                    continue
                seen.add(key)

                x_cnt = o_cnt = 0
                for j in range(WIN_LENGTH):
                    cell = board.cells.get((start[0] + j * dq, start[1] + j * dr))
                    if cell == 'X':
                        x_cnt += 1
                    elif cell == 'O':
                        o_cnt += 1

                if x_cnt > 0 and o_cnt == 0:
                    score += WINDOW_SCORES[x_cnt]
                elif o_cnt > 0 and x_cnt == 0:
                    score -= WINDOW_SCORES[o_cnt] * DEFENSE_MULTIPLIER

    return score


def cell_score(board: Board, q: int, r: int, player: str) -> float:
    """Estimate the gain from placing player's piece at empty cell (q, r).

    Used for move ordering: higher-scored cells are explored first.
    Considers both direct progress on own lines and blocking opponent threats.
    """
    score = 0.0

    for dq, dr in AXES:
        for i in range(WIN_LENGTH):
            sq = q - i * dq
            sr = r - i * dr
            x_cnt = o_cnt = 0
            for j in range(WIN_LENGTH):
                cell = board.cells.get((sq + j * dq, sr + j * dr))
                if cell == 'X':
                    x_cnt += 1
                elif cell == 'O':
                    o_cnt += 1

            # Gain from improving own line
            if player == 'X' and o_cnt == 0:
                delta = WINDOW_SCORES.get(x_cnt + 1, 0) - WINDOW_SCORES.get(x_cnt, 0)
                score += delta
            elif player == 'O' and x_cnt == 0:
                delta = WINDOW_SCORES.get(o_cnt + 1, 0) - WINDOW_SCORES.get(o_cnt, 0)
                score += delta

            # Gain from blocking opponent's existing threat
            if player == 'X' and x_cnt == 0 and o_cnt > 0:
                score += WINDOW_SCORES.get(o_cnt, 0) * 0.9
            elif player == 'O' and o_cnt == 0 and x_cnt > 0:
                score += WINDOW_SCORES.get(x_cnt, 0) * 0.9

    return score