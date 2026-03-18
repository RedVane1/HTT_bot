"""Tests for notation.py"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from notation import parse, serialize, board_from_record, GameRecord, GameMetadata


EXAMPLE = (
    "name[GameName 0]platform[WebsiteXY 0]"
    "playercross[BlueWhale 0]playercircle[GreenSnake 0]"
    "timecontrol[Fischer 60+5]endreason[win]winner[cross];"
    "[-5,1][-1,-1];[-2,-1][-3,-1];"
)


class TestParse:
    def test_example_metadata(self):
        r = parse(EXAMPLE)
        assert r.metadata.name == 'GameName 0'
        assert r.metadata.platform == 'WebsiteXY 0'
        assert r.metadata.playercross == 'BlueWhale 0'
        assert r.metadata.playercircle == 'GreenSnake 0'
        assert r.metadata.timecontrol == 'Fischer 60+5'
        assert r.metadata.endreason == 'win'
        assert r.metadata.winner == 'cross'

    def test_example_turns(self):
        r = parse(EXAMPLE)
        assert len(r.turns) == 2
        assert r.turns[0] == [(-5, 1), (-1, -1)]
        assert r.turns[1] == [(-2, -1), (-3, -1)]

    def test_empty_notation(self):
        r = parse('')
        assert r.turns == []

    def test_no_metadata(self):
        r = parse(';[1,0][0,1];')
        assert len(r.turns) == 1
        assert r.turns[0] == [(1, 0), (0, 1)]
        assert r.metadata.name is None

    def test_negative_coords(self):
        r = parse(';[-10,-5][-1,3];')
        assert r.turns[0] == [(-10, -5), (-1, 3)]

    def test_extra_metadata_key(self):
        r = parse('unknown[hello];')
        assert r.metadata.extra.get('unknown') == 'hello'

    def test_trailing_semicolons_ignored(self):
        r = parse(';[1,0][0,1];;;')
        assert len(r.turns) == 1

    def test_spaces_in_coordinates(self):
        r = parse(';[1, 0][0, 1];')
        assert r.turns[0] == [(1, 0), (0, 1)]


class TestSerialize:
    def test_round_trip_example(self):
        r = parse(EXAMPLE)
        s = serialize(r)
        r2 = parse(s)
        assert r2.turns == r.turns
        assert r2.metadata.name == r.metadata.name
        assert r2.metadata.winner == r.metadata.winner

    def test_empty_record(self):
        r = GameRecord()
        s = serialize(r)
        assert s.endswith(';')

    def test_turns_serialized(self):
        r = GameRecord()
        r.turns.append([(1, 2), (-3, 4)])
        s = serialize(r)
        assert '[1,2][-3,4];' in s

    def test_metadata_serialized(self):
        r = GameRecord(metadata=GameMetadata(name='Test', winner='circle'))
        s = serialize(r)
        assert 'name[Test]' in s
        assert 'winner[circle]' in s

    def test_none_metadata_omitted(self):
        r = GameRecord(metadata=GameMetadata(name=None))
        s = serialize(r)
        assert 'name[' not in s


class TestBoardFromRecord:
    def test_initial_state(self):
        r = GameRecord()
        board, player = board_from_record(r)
        assert board.get(0, 0) == 'X'
        assert player == 'O'

    def test_after_one_turn(self):
        r = GameRecord()
        r.turns.append([(1, 0), (-1, 0)])  # O's first turn
        board, player = board_from_record(r)
        assert board.get(1, 0) == 'O'
        assert board.get(-1, 0) == 'O'
        assert player == 'X'

    def test_player_alternates(self):
        r = GameRecord()
        r.turns.append([(1, 0), (2, 0)])   # O
        r.turns.append([(3, 0), (4, 0)])   # X
        board, player = board_from_record(r)
        assert board.get(3, 0) == 'X'
        assert board.get(4, 0) == 'X'
        assert player == 'O'

    def test_game_over_returns_none_player(self):
        # Build a winning game for O along r-axis
        r = GameRecord()
        # O places 6 in a row along (0, r) for r = 1..6
        r.turns.append([(0, 1), (0, 2)])
        r.turns.append([(5, 5), (6, 5)])  # X moves away
        r.turns.append([(0, 3), (0, 4)])
        r.turns.append([(7, 5), (8, 5)])  # X moves away
        r.turns.append([(0, 5), (0, 6)])  # O wins
        board, player = board_from_record(r)
        assert board.winner == 'O'
        assert player is None

    def test_invalid_move_raises(self):
        r = GameRecord()
        r.turns.append([(0, 0), (1, 0)])  # (0,0) already has X
        with pytest.raises(ValueError):
            board_from_record(r)