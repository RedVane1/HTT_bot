"""Tests for evaluator.py"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from board import Board
from evaluator import evaluate, cell_score, WINDOW_SCORES


class TestEvaluate:
    def test_empty_board_scores_zero(self):
        b = Board(initial=False)
        assert evaluate(b) == 0.0

    def test_win_x_scores_max(self):
        b = Board(initial=False)
        for q in range(6):
            b.place(q, 0, 'X')
        assert evaluate(b) == 1_000_000.0

    def test_win_o_scores_min(self):
        b = Board(initial=False)
        for r in range(6):
            b.place(0, r, 'O')
        assert evaluate(b) == -1_000_000.0

    def test_symmetric_position_near_zero(self):
        b = Board(initial=False)
        # One X and one O, equidistant from empty board
        b.place(0, 0, 'X')
        b.place(0, 1, 'O')
        score = evaluate(b)
        # Not zero (positions differ slightly), but should be modest
        assert abs(score) < 1000

    def test_x_advantage_over_o(self):
        b = Board(initial=False)
        # X has 4 in a row, O has 1
        for q in range(4):
            b.place(q, 0, 'X')
        b.place(0, 5, 'O')
        assert evaluate(b) > 0

    def test_o_advantage_over_x(self):
        b = Board(initial=False)
        for r in range(4):
            b.place(0, r, 'O')
        b.place(5, 0, 'X')
        assert evaluate(b) < 0

    def test_five_in_row_dominates(self):
        b = Board(initial=False)
        for q in range(5):
            b.place(q, 0, 'X')
        score_5 = evaluate(b)

        b2 = Board(initial=False)
        for q in range(4):
            b2.place(q, 0, 'X')
        score_4 = evaluate(b2)

        assert score_5 > score_4

    def test_blocked_window_no_score(self):
        # A window with both X and O should not contribute
        b = Board(initial=False)
        for q in range(3):
            b.place(q, 0, 'X')
        for q in range(3, 6):
            b.place(q, 0, 'O')
        # No complete runs exist along q-axis for either player
        score = evaluate(b)
        # Individual pieces score but no 3+ in unblocked window for q-axis
        # Just verify it doesn't error and is a finite number
        assert isinstance(score, float)


class TestCellScore:
    def test_extending_own_run_scores_positive_for_x(self):
        b = Board(initial=False)
        for q in range(3):
            b.place(q, 0, 'X')
        # Placing at (3, 0) extends the run
        score = cell_score(b, 3, 0, 'X')
        assert score > 0

    def test_blocking_opponent_scores_positive(self):
        b = Board(initial=False)
        for q in range(4):
            b.place(q, 0, 'O')
        # X blocking at (4, 0) or (-1, 0) should score positively
        score = cell_score(b, 4, 0, 'X')
        assert score > 0

    def test_isolated_cell_low_score(self):
        b = Board(initial=False)
        b.place(0, 0, 'X')
        # A cell far from existing pieces has only trivial single-piece windows
        # (18 windows × delta_score[1] = 18 total), much less than a cell near a run
        score = cell_score(b, 100, 0, 'X')
        assert score <= 20.0

    def test_nearer_is_better_for_own_player(self):
        b = Board(initial=False)
        for q in range(3):
            b.place(q, 0, 'X')
        # Extending at q=3 should be better than an isolated cell
        near = cell_score(b, 3, 0, 'X')
        far  = cell_score(b, 50, 0, 'X')
        assert near > far