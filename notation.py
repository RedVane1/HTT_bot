"""notation.py - HTT (Hexagonal Tic-Tac-Toe) notation v1 parser and serializer.

Grammar:
  <game>       ::= <metadata>? <turn>*
  <metadata>   ::= <data>* ";"
  <data>       ::= <key> "[" <value> "]"
  <turn>       ::= <coordinate> <coordinate> ";"
  <coordinate> ::= "[" <integer> "," <integer> "]"

The first move (X at [0,0]) is implicit and never recorded.
All subsequent turns start with circle (O) as the first player.

Valid metadata keys: version, name, platform, utcdatetime, playercross,
playercircle, timecontrol, endreason, winner.
"""

import re
from dataclasses import dataclass, field
from typing import Optional

_COORD_RE = re.compile(r'\[(-?\d+),\s*(-?\d+)\]')
_DATA_RE  = re.compile(r'([a-zA-Z]+)\[([^\]]*)\]')

_META_KEYS = frozenset({
    'version', 'name', 'platform', 'utcdatetime',
    'playercross', 'playercircle', 'timecontrol', 'endreason', 'winner',
})


@dataclass
class GameMetadata:
    version:      Optional[str] = None
    name:         Optional[str] = None
    platform:     Optional[str] = None
    utcdatetime:  Optional[str] = None
    playercross:  Optional[str] = None
    playercircle: Optional[str] = None
    timecontrol:  Optional[str] = None
    endreason:    Optional[str] = None
    winner:       Optional[str] = None
    extra:        dict = field(default_factory=dict)


@dataclass
class GameRecord:
    metadata: GameMetadata = field(default_factory=GameMetadata)
    # turns[i] = [(q1, r1), (q2, r2)]; turn 0 = circle's first turn
    turns: list[list[tuple[int, int]]] = field(default_factory=list)


def parse(notation: str) -> GameRecord:
    """Parse an HTT notation string into a GameRecord."""
    notation = notation.strip()
    record = GameRecord()

    first_semi = notation.find(';')
    if first_semi == -1:
        return record  # no turns found

    meta_str = notation[:first_semi]
    rest = notation[first_semi + 1:]

    # Parse metadata
    if meta_str:
        for m in _DATA_RE.finditer(meta_str):
            key = m.group(1).lower()
            val = m.group(2)
            if key in _META_KEYS:
                setattr(record.metadata, key, val)
            else:
                record.metadata.extra[key] = val

    # Parse turns: each segment between ';' delimiters holds 2 coordinates
    for segment in rest.split(';'):
        segment = segment.strip()
        if not segment:
            continue
        coords = _COORD_RE.findall(segment)
        if len(coords) != 2:
            continue
        record.turns.append([(int(q), int(r)) for q, r in coords])

    return record


def serialize(record: GameRecord) -> str:
    """Serialize a GameRecord to an HTT notation string."""
    parts: list[str] = []

    meta = record.metadata
    for key in ('version', 'name', 'platform', 'utcdatetime',
                'playercross', 'playercircle', 'timecontrol', 'endreason', 'winner'):
        val = getattr(meta, key, None)
        if val is not None:
            parts.append(f'{key}[{val}]')
    for key, val in (meta.extra or {}).items():
        parts.append(f'{key}[{val}]')

    parts.append(';')

    for turn in record.turns:
        coords = ''.join(f'[{q},{r}]' for q, r in turn)
        parts.append(coords + ';')

    return ''.join(parts)


def board_from_record(record: GameRecord):
    """Reconstruct a Board from a GameRecord.

    Returns (board, current_player) where current_player is the next player
    to move, or (board, None) if the game has already ended.
    """
    from board import Board
    board = Board(initial=True)  # X placed at (0, 0)
    player = 'O'  # first recorded turn is always circle

    for turn in record.turns:
        for q, r in turn:
            if not board.place(q, r, player):
                raise ValueError(f"Invalid move in notation: ({q}, {r}) is already occupied")
            if board.winner:
                return board, None
        player = 'X' if player == 'O' else 'O'

    return board, player