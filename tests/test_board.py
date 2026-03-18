"""Tests for board.py"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from board import Board, AXES, WIN_LENGTH


class TestInitialization:
    def test_initial_x_at_origin(self):
        b = Board()
        assert b.get(0, 0) == 'X'

    def test_initial_no_winner(self):
        b = Board()
        assert b.winner is None

    def test_no_initial_placement(self):
        b = Board(initial=False)
        assert (0, 0) not in b.cells

    def test_from_cells(self):
        cells = {(0, 0): 'X', (1, 0): 'O'}
        b = Board.from_cells(cells, winner=None)
        assert b.get(0, 0) == 'X'
        assert b.get(1, 0) == 'O'


class TestPlacement:
    def test_place_on_empty(self):
        b = Board()
        assert b.place(1, 0, 'O') is True
        assert b.get(1, 0) == 'O'

    def test_place_on_occupied_returns_false(self):
        b = Board()
        assert b.place(0, 0, 'O') is False
        assert b.get(0, 0) == 'X'  # unchanged

    def test_place_does_not_modify_original_on_false(self):
        b = Board()
        b.place(0, 0, 'O')
        assert b.get(0, 0) == 'X'


class TestWinDetection:
    def _make_six_in_row(self, dq, dr, player='X'):
        """Create a board with 6 in a row along axis (dq, dr)."""
        b = Board(initial=False)
        for i in range(WIN_LENGTH):
            b.place(i * dq, i * dr, player)
        return b

    def test_win_q_axis(self):
        b = Board(initial=False)
        for q in range(6):
            b.place(q, 0, 'X')
        assert b.winner == 'X'

    def test_win_r_axis(self):
        b = Board(initial=False)
        for r in range(6):
            b.place(0, r, 'X')
        assert b.winner == 'X'

    def test_win_s_axis(self):
        # s-axis direction is (1, -1)
        b = Board(initial=False)
        for i in range(6):
            b.place(i, -i, 'X')
        assert b.winner == 'X'

    def test_five_in_row_no_win(self):
        b = Board(initial=False)
        for q in range(5):
            b.place(q, 0, 'X')
        assert b.winner is None

    def test_win_detected_on_last_piece(self):
        b = Board(initial=False)
        for q in range(5):
            b.place(q, 0, 'X')
        assert b.winner is None
        b.place(5, 0, 'X')
        assert b.winner == 'X'

    def test_win_for_o(self):
        b = Board(initial=False)
        for r in range(6):
            b.place(0, r, 'O')
        assert b.winner == 'O'

    def test_mixed_pieces_no_win(self):
        b = Board(initial=False)
        for q in range(3):
            b.place(q, 0, 'X')
        for q in range(3, 6):
            b.place(q, 0, 'O')
        assert b.winner is None

    def test_win_in_negative_direction(self):
        b = Board(initial=False)
        for q in range(-5, 1):
            b.place(q, 0, 'X')
        assert b.winner == 'X'

    def test_win_spanning_negative_and_positive(self):
        b = Board(initial=False)
        for q in range(-2, 4):  # -2, -1, 0, 1, 2, 3
            b.place(q, 0, 'X')
        assert b.winner == 'X'

    def test_each_axis_independently(self):
        for dq, dr in AXES:
            b = self._make_six_in_row(dq, dr, 'X')
            assert b.winner == 'X', f"Expected win on axis ({dq},{dr})"


class TestCopy:
    def test_copy_is_independent(self):
        b = Board()
        b2 = b.copy()
        b2.place(1, 0, 'O')
        assert b.get(1, 0) is None

    def test_copy_winner_propagated(self):
        b = Board(initial=False)
        for q in range(6):
            b.place(q, 0, 'X')
        b2 = b.copy()
        assert b2.winner == 'X'


class TestCandidates:
    def test_candidates_exclude_occupied(self):
        b = Board()
        cands = b.candidates(radius=1)
        assert (0, 0) not in cands

    def test_candidates_radius_1_has_6_neighbors(self):
        b = Board()
        cands = b.candidates(radius=1)
        assert len(cands) == 6

    def test_candidates_are_within_radius(self):
        b = Board()
        b.place(3, 0, 'O')
        for (q, r) in b.candidates(radius=2):
            # hex distance from nearest piece
            d = min(
                max(abs(q), abs(r), abs(q + r)),        # distance from (0,0)
                max(abs(q - 3), abs(r), abs(q - 3 + r)) # distance from (3,0)
            )
            assert d <= 2


class TestBounds:
    def test_bounds_single_piece(self):
        b = Board()
        assert b.bounds() == (0, 0, 0, 0)

    def test_bounds_multiple_pieces(self):
        b = Board(initial=False)
        b.place(-2, 3, 'X')
        b.place(4, -1, 'O')
        min_q, max_q, min_r, max_r = b.bounds()
        assert min_q == -2
        assert max_q == 4
        assert min_r == -1
        assert max_r == 3