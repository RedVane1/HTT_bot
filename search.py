"""search.py - Minimax with alpha-beta pruning for Hexagonal Tic-Tac-Toe.

Design overview:
  - Each node represents one full turn (exactly 2 placements by the current player).
  - Move generation: pairs of empty candidate cells within a radius of existing pieces.
    Candidates are pre-scored and pruned to the top N for tractability.
  - Alpha-beta pruning within each subtree.
  - Root moves are dispatched to a ProcessPoolExecutor for parallel evaluation.
    Workers run independent alpha-beta searches (no shared bound state across processes).
  - Radius and candidate count shrink at deeper levels to control branching factor.

Branching factor estimate (radius=3, 20 candidates): C(20,2) = 190 root branches.
With alpha-beta and good move ordering, effective BF ≈ sqrt(190) ≈ 14 per ply.
"""

import itertools
from concurrent.futures import ProcessPoolExecutor, as_completed
from typing import Optional

from board import Board
from evaluator import evaluate, cell_score

# ── Tuning parameters ─────────────────────────────────────────────────────────
MAX_CANDIDATES_ROOT = 18   # candidate cells evaluated at depth >= 2
MAX_CANDIDATES_MID  = 12   # candidate cells at depth 1
MAX_CANDIDATES_DEEP = 8    # candidate cells at depth 0 (leaf heuristic bypass)
RADIUS_ROOT = 3
RADIUS_DEEP = 2
# ──────────────────────────────────────────────────────────────────────────────


def _top_candidates(
    cells: dict, player: str, radius: int, max_count: int
) -> list[tuple[int, int]]:
    """Return the top candidate empty cells scored by per-cell heuristic."""
    board = Board.from_cells(cells)
    cands = board.candidates(radius)
    if len(cands) <= max_count:
        return cands
    scored = [(cell_score(board, q, r, player), (q, r)) for q, r in cands]
    scored.sort(reverse=True)
    return [c for _, c in scored[:max_count]]


def _apply_turn(
    cells: dict,
    winner: Optional[str],
    q1: int, r1: int,
    q2: int, r2: int,
    player: str,
) -> tuple[dict, Optional[str]]:
    """Apply a 2-placement turn. Returns (new_cells, winner_or_None)."""
    b = Board.from_cells(dict(cells), winner)
    b.place(q1, r1, player)
    if b.winner:
        return b.cells, b.winner
    b.place(q2, r2, player)
    return b.cells, b.winner


def _alphabeta(
    cells: dict,
    winner: Optional[str],
    player: str,
    depth: int,
    alpha: float,
    beta: float,
) -> float:
    """Recursive minimax with alpha-beta pruning. Returns score from X's POV."""
    if winner == 'X':
        return 1_000_000.0
    if winner == 'O':
        return -1_000_000.0

    board = Board.from_cells(cells, winner)

    if depth == 0:
        return evaluate(board)

    # Choose search radius and candidate count by depth
    if depth >= 3:
        radius, max_cands = RADIUS_ROOT, MAX_CANDIDATES_ROOT
    elif depth == 2:
        radius, max_cands = RADIUS_DEEP, MAX_CANDIDATES_MID
    else:
        radius, max_cands = RADIUS_DEEP, MAX_CANDIDATES_DEEP

    cands = _top_candidates(cells, player, radius, max_cands)
    if len(cands) < 2:
        # Fallback: expand radius to get at least 2 candidates
        cands = board.candidates(radius + 2)[:max_cands]
    if len(cands) < 2:
        return evaluate(board)

    moves = list(itertools.combinations(cands, 2))
    opponent = 'O' if player == 'X' else 'X'

    if player == 'X':
        best = float('-inf')
        for (q1, r1), (q2, r2) in moves:
            new_cells, new_winner = _apply_turn(cells, winner, q1, r1, q2, r2, player)
            score = _alphabeta(new_cells, new_winner, opponent, depth - 1, alpha, beta)
            if score > best:
                best = score
            if best > alpha:
                alpha = best
            if alpha >= beta:
                break
        return best
    else:
        best = float('inf')
        for (q1, r1), (q2, r2) in moves:
            new_cells, new_winner = _apply_turn(cells, winner, q1, r1, q2, r2, player)
            score = _alphabeta(new_cells, new_winner, opponent, depth - 1, alpha, beta)
            if score < best:
                best = score
            if best < beta:
                beta = best
            if alpha >= beta:
                break
        return best


def _evaluate_root_move(
    cells: dict,
    winner: Optional[str],
    move: tuple[tuple[int, int], tuple[int, int]],
    player: str,
    depth: int,
) -> float:
    """Worker: evaluate a single root move and return its minimax score."""
    (q1, r1), (q2, r2) = move
    new_cells, new_winner = _apply_turn(cells, winner, q1, r1, q2, r2, player)
    opponent = 'O' if player == 'X' else 'X'
    return _alphabeta(
        new_cells, new_winner, opponent, depth - 1,
        float('-inf'), float('inf'),
    )


def get_best_move(
    board: Board,
    player: str,
    depth: int = 3,
    num_workers: int = 4,
) -> tuple[tuple[int, int], tuple[int, int]]:
    """Find the best 2-placement move for `player` via parallel alpha-beta.

    Returns ((q1, r1), (q2, r2)).
    """
    cands = _top_candidates(board.cells, player, RADIUS_ROOT, MAX_CANDIDATES_ROOT)
    if len(cands) < 2:
        cands = board.candidates(RADIUS_ROOT + 2)[:MAX_CANDIDATES_ROOT]
    if len(cands) < 2:
        raise ValueError("No valid moves available")

    moves = list(itertools.combinations(cands, 2))
    cells_snapshot = dict(board.cells)
    winner_snapshot = board.winner

    results: list[tuple[float, tuple]] = []
    try:
        with ProcessPoolExecutor(max_workers=num_workers) as executor:
            future_to_move = {
                executor.submit(
                    _evaluate_root_move,
                    cells_snapshot, winner_snapshot, move, player, depth,
                ): move
                for move in moves
            }
            for future in as_completed(future_to_move):
                move = future_to_move[future]
                try:
                    score = future.result()
                except Exception:
                    score = float('-inf') if player == 'X' else float('inf')
                results.append((score, move))
    except Exception:
        # Fallback to sequential if multiprocessing unavailable
        for move in moves:
            score = _evaluate_root_move(cells_snapshot, winner_snapshot, move, player, depth)
            results.append((score, move))

    results.sort(key=lambda x: x[0], reverse=(player == 'X'))
    return results[0][1]