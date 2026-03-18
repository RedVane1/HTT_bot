"""board.py - Hexagonal Tic-Tac-Toe board using axial (q, r) coordinates.

Axial coordinate system with pointy-top hexagons:
  - q increases to the right
  - r increases down-right
  - s = -q - r (implicit third axis, s-axis direction is (1, -1))

Win condition: 6 consecutive pieces along any of the 3 hex axes.
The board is infinite; cells are stored in a dict mapping (q, r) -> 'X' or 'O'.

X always starts at (0, 0) on board initialization (implicit first move).
"""

from typing import Optional

# The 3 independent hex axes (each covers its own direction and its opposite)
AXES = [(1, 0), (0, 1), (1, -1)]

WIN_LENGTH = 6


class Board:
    def __init__(self, initial: bool = True):
        """Create a new board. If initial=True, place X at (0, 0)."""
        self.cells: dict[tuple[int, int], str] = {}
        self.winner: Optional[str] = None
        if initial:
            self.cells[(0, 0)] = 'X'

    @classmethod
    def from_cells(cls, cells: dict, winner: Optional[str] = None) -> 'Board':
        """Construct a Board from an existing cells dict (used in search workers)."""
        b = cls(initial=False)
        b.cells = cells
        b.winner = winner
        return b

    def place(self, q: int, r: int, player: str) -> bool:
        """Place player's piece at (q, r). Returns False if cell is occupied."""
        if (q, r) in self.cells:
            return False
        self.cells[(q, r)] = player
        if self._check_win(q, r, player):
            self.winner = player
        return True

    def _check_win(self, q: int, r: int, player: str) -> bool:
        """Check if placing at (q, r) created a win for player."""
        for dq, dr in AXES:
            count = 1
            # Extend in positive direction
            nq, nr = q + dq, r + dr
            while self.cells.get((nq, nr)) == player:
                count += 1
                nq += dq
                nr += dr
            # Extend in negative direction
            nq, nr = q - dq, r - dr
            while self.cells.get((nq, nr)) == player:
                count += 1
                nq -= dq
                nr -= dr
            if count >= WIN_LENGTH:
                return True
        return False

    def copy(self) -> 'Board':
        b = Board(initial=False)
        b.cells = self.cells.copy()
        b.winner = self.winner
        return b

    def candidates(self, radius: int = 3) -> list[tuple[int, int]]:
        """Return empty cells within hex-distance `radius` of any placed piece.

        Hex distance in axial coords: max(|dq|, |dr|, |dq+dr|) <= radius,
        which iterates dq in [-radius, radius] and dr in [max(-r,-r-dq), min(r,r-dq)].
        """
        if not self.cells:
            return [(0, 0)]
        nearby: set[tuple[int, int]] = set()
        for (q, r) in self.cells:
            for dq in range(-radius, radius + 1):
                dr_lo = max(-radius, -radius - dq)
                dr_hi = min(radius, radius - dq)
                for dr in range(dr_lo, dr_hi + 1):
                    c = (q + dq, r + dr)
                    if c not in self.cells:
                        nearby.add(c)
        return list(nearby)

    def get(self, q: int, r: int) -> Optional[str]:
        return self.cells.get((q, r))

    def bounds(self) -> tuple[int, int, int, int]:
        """Return (min_q, max_q, min_r, max_r) of all placed pieces."""
        if not self.cells:
            return 0, 0, 0, 0
        qs = [q for q, _ in self.cells]
        rs = [r for _, r in self.cells]
        return min(qs), max(qs), min(rs), max(rs)