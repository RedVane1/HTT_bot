#!/usr/bin/env python3
"""interface.py - Pygame GUI for Hexagonal Tic-Tac-Toe (human vs bot).

Controls:
  Left-click      : Place a piece (2 per turn; click again to deselect)
  Middle/Right-drag: Pan the board
  Scroll wheel    : Zoom in/out
  R / F2          : New game
  Escape          : Quit

Run with:
  python interface.py [--play X|O] [--depth N] [--workers N]
"""

import argparse
import math
import os
import sys
import threading

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from board import Board, AXES, WIN_LENGTH
from notation import GameRecord, GameMetadata, serialize
from search import get_best_move

# ── Palette ───────────────────────────────────────────────────────────────
BG          = (28,  28,  38)
HEX_EMPTY   = (45,  48,  62)
HEX_BORDER  = (68,  72,  92)
HEX_HOVER   = (62,  70,  95)
HEX_PENDING = (55,  95,  60)    # first placement this turn (selected)
HEX_LAST    = (80,  95,  50)    # last-move highlight
HEX_WIN     = (155, 135,  28)   # winning-line cells
X_FILL      = (210,  72,  72)
X_DARK      = (145,  35,  35)
O_FILL      = (72,  128, 215)
O_DARK      = (38,   80, 158)
TEXT_COL    = (205, 212, 228)
DIM_COL     = (110, 116, 138)
STATUS_BG   = (18,  18,  28)
PANEL_H     = 54


# ── Hex geometry ──────────────────────────────────────────────────────────

def _corners(cx: float, cy: float, size: float) -> list[tuple[float, float]]:
    """Return the 6 pixel corners of a pointy-top hexagon."""
    return [
        (cx + size * math.cos(math.radians(60 * i - 30)),
         cy + size * math.sin(math.radians(60 * i - 30)))
        for i in range(6)
    ]


def axial_to_pixel(q: int, r: int, size: float, ox: float, oy: float) -> tuple[float, float]:
    x = size * (math.sqrt(3) * q + math.sqrt(3) / 2 * r) + ox
    y = size * 1.5 * r + oy
    return x, y


def pixel_to_axial(px: float, py: float, size: float, ox: float, oy: float) -> tuple[int, int]:
    px -= ox
    py -= oy
    fq = (math.sqrt(3) / 3 * px - 1 / 3 * py) / size
    fr = (2 / 3 * py) / size
    return _hex_round(fq, fr)


def _hex_round(fq: float, fr: float) -> tuple[int, int]:
    fs = -fq - fr
    rq, rr, rs = round(fq), round(fr), round(fs)
    dq, dr, ds = abs(rq - fq), abs(rr - fr), abs(rs - fs)
    if dq > dr and dq > ds:
        rq = -rr - rs
    elif dr > ds:
        rr = -rq - rs
    return int(rq), int(rr)


def visible_range(w: int, h: int, size: float, ox: float, oy: float, margin: int = 3):
    """Return (q_min, q_max, r_min, r_max) of hex cells that may appear on screen."""
    q_range = int(w / (math.sqrt(3) * size)) + margin
    r_range = int(h / (1.5 * size)) + margin
    q_cen = int(round(-ox / (math.sqrt(3) * size)))
    r_cen = int(round(-oy / (1.5 * size)))
    return q_cen - q_range, q_cen + q_range, r_cen - r_range, r_cen + r_range


# ── Win detection helper ──────────────────────────────────────────────────

def find_winning_cells(board: Board) -> set[tuple[int, int]]:
    """Return the set of cells that form the winning line."""
    if not board.winner:
        return set()
    player = board.winner
    for (q, r), p in board.cells.items():
        if p != player:
            continue
        for dq, dr in AXES:
            line = [(q, r)]
            nq, nr = q + dq, r + dr
            while board.cells.get((nq, nr)) == player:
                line.append((nq, nr))
                nq += dq
                nr += dr
            if len(line) >= WIN_LENGTH:
                return set(line)
    return set()


# ── Drawing helpers ───────────────────────────────────────────────────────

def draw_hex(surf, fill, border, corners, border_w: int = 2):
    pygame.draw.polygon(surf, fill, corners)
    pygame.draw.polygon(surf, border, corners, border_w)


def draw_piece(surf, player: str, cx: float, cy: float, size: float, alpha: int = 255):
    """Draw an X or O piece centred at (cx, cy)."""
    icx, icy = int(cx), int(cy)
    if player == 'X':
        d = int(size * 0.31)
        lw = max(3, int(size * 0.17))
        # Shadow
        pygame.draw.line(surf, X_DARK, (icx - d + 1, icy - d + 1), (icx + d + 1, icy + d + 1), lw + 2)
        pygame.draw.line(surf, X_DARK, (icx + d + 1, icy - d + 1), (icx - d + 1, icy + d + 1), lw + 2)
        # Bright arms
        pygame.draw.line(surf, X_FILL, (icx - d, icy - d), (icx + d, icy + d), lw)
        pygame.draw.line(surf, X_FILL, (icx + d, icy - d), (icx - d, icy + d), lw)
        # Highlight dot at centre
        pygame.draw.circle(surf, (235, 160, 160), (icx, icy), max(2, lw // 2))
    else:  # 'O'
        r = int(size * 0.38)
        lw = max(3, int(size * 0.15))
        pygame.draw.circle(surf, O_DARK,  (icx, icy), r + lw // 2 + 1)
        pygame.draw.circle(surf, O_FILL,  (icx, icy), r, lw)


def draw_ghost_piece(surf, player: str, cx: float, cy: float, size: float):
    """Semi-transparent preview piece drawn onto a temporary surface."""
    dim = int(size * 2.2)
    tmp = pygame.Surface((dim, dim), pygame.SRCALPHA)
    draw_piece(tmp, player, dim / 2, dim / 2, size * 0.85)
    tmp.set_alpha(90)
    surf.blit(tmp, (int(cx) - dim // 2, int(cy) - dim // 2))


# ── Game states ───────────────────────────────────────────────────────────
HUMAN_TURN   = 'human'
BOT_THINKING = 'bot'
GAME_OVER    = 'over'


# ── Main application ──────────────────────────────────────────────────────

class HTTGame:
    def __init__(self, human_player: str = 'X', depth: int = 3, workers: int = 4):
        pygame.init()
        pygame.display.set_caption("Hexagonal Tic-Tac-Toe")

        self.W, self.H = 1100, 760
        self.surf = pygame.display.set_mode((self.W, self.H), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()

        try:
            self.font_med   = pygame.font.SysFont('segoeui,dejavusans,sans', 17)
            self.font_small = pygame.font.SysFont('segoeui,dejavusans,sans', 13)
        except Exception:
            self.font_med   = pygame.font.SysFont(None, 20)
            self.font_small = pygame.font.SysFont(None, 15)

        self.human_player = human_player
        self.bot_player   = 'O' if human_player == 'X' else 'X'
        self.depth        = depth
        self.workers      = workers

        self.size: float = 36.0   # hex radius in pixels
        self.ox: float   = self.W / 2
        self.oy: float   = (self.H - PANEL_H) / 2

        self._pan_start: tuple | None = None
        self._hover: tuple[int, int] | None = None
        self._bot_result: tuple | None = None
        self._bot_thread: threading.Thread | None = None

        self._new_game()

    # ── Game lifecycle ────────────────────────────────────────────────────

    def _new_game(self):
        self.board          = Board(initial=True)
        self.record         = GameRecord(metadata=GameMetadata(
            playercross='Human' if self.human_player == 'X' else 'Bot',
            playercircle='Human' if self.human_player == 'O' else 'Bot',
        ))
        self.current_player = 'O'   # X already placed (0,0) implicitly; O moves first
        self.pending: list[tuple[int, int]] = []
        self.last_move:  set[tuple[int, int]] = set()
        self.win_cells:  set[tuple[int, int]] = set()
        self._bot_result = None

        if self.human_player == 'O':
            self.state      = HUMAN_TURN
            self.status_msg = ''
        else:
            # Human is X; bot (O) goes first
            self.state      = BOT_THINKING
            self.status_msg = f"Bot (O) is thinking…"
            self._launch_bot()

    def _launch_bot(self):
        self._bot_result = None
        snap_cells  = self.board.cells.copy()
        snap_winner = self.board.winner
        player      = self.current_player
        depth, workers = self.depth, self.workers

        def _run():
            b = Board.from_cells(snap_cells, snap_winner)
            self._bot_result = get_best_move(b, player, depth, workers)

        self._bot_thread = threading.Thread(target=_run, daemon=True)
        self._bot_thread.start()

    def _apply_move(self, q1: int, r1: int, q2: int, r2: int):
        player = self.current_player
        self.board.place(q1, r1, player)
        self.board.place(q2, r2, player)
        self.record.turns.append([(q1, r1), (q2, r2)])
        self.last_move = {(q1, r1), (q2, r2)}
        self.pending   = []

        if self.board.winner:
            self.win_cells = find_winning_cells(self.board)
            self.state     = GAME_OVER
            self.record.metadata.endreason = 'win'
            self.record.metadata.winner = 'cross' if self.board.winner == 'X' else 'circle'
            who = 'You win!' if self.board.winner == self.human_player else 'Bot wins!'
            self.status_msg = f"{who}   Press R to play again."
        else:
            self.current_player = 'O' if self.current_player == 'X' else 'X'
            if self.current_player == self.human_player:
                self.state      = HUMAN_TURN
                self.status_msg = ''
            else:
                self.state      = BOT_THINKING
                self.status_msg = f"Bot ({self.current_player}) is thinking…"
                self._launch_bot()

    # ── Input handlers ────────────────────────────────────────────────────

    def handle_click(self, mx: int, my: int):
        if self.state != HUMAN_TURN:
            return
        W, H = self.surf.get_size()
        if my >= H - PANEL_H:
            return
        q, r = pixel_to_axial(mx, my, self.size, self.ox, self.oy)
        coord = (q, r)

        if coord in self.board.cells:
            return  # occupied

        if coord in self.pending:
            self.pending.remove(coord)   # deselect
            return

        self.pending.append(coord)

        if len(self.pending) == 2:
            (q1, r1), (q2, r2) = self.pending
            self._apply_move(q1, r1, q2, r2)

    def handle_scroll(self, mx: int, my: int, direction: int):
        """Zoom in/out centred on the mouse position."""
        factor = 1.12 if direction > 0 else 1 / 1.12
        new_size = max(10.0, min(90.0, self.size * factor))
        ratio = new_size / self.size
        self.ox = mx - (mx - self.ox) * ratio
        self.oy = my - (my - self.oy) * ratio
        self.size = new_size

    # ── Status text ───────────────────────────────────────────────────────

    def _status_text(self) -> str:
        if self.status_msg:
            return self.status_msg
        if self.state == HUMAN_TURN:
            sym = self.human_player
            n   = len(self.pending)
            if n == 0:
                return f"Your turn ({sym}) — click 2 hexes to place"
            sel = '  '.join(f'[{q},{r}]' for q, r in self.pending)
            return f"Your turn ({sym}) — click 1 more   (selected: {sel})"
        return ''

    # ── Rendering ─────────────────────────────────────────────────────────

    def _draw_board(self):
        surf = self.surf
        W, H = surf.get_size()
        board_h = H - PANEL_H
        surf.fill(BG, (0, 0, W, board_h))

        size  = self.size
        ox, oy = self.ox, self.oy
        hover  = self._hover
        cells  = self.board.cells

        q_min, q_max, r_min, r_max = visible_range(W, board_h, size, ox, oy)

        for r in range(r_min, r_max + 1):
            for q in range(q_min, q_max + 1):
                cx, cy = axial_to_pixel(q, r, size, ox, oy)
                if cy < -size or cy > board_h + size:
                    continue

                coord = (q, r)
                cell  = cells.get(coord)

                # Hex fill colour
                if coord in self.win_cells:
                    fill = HEX_WIN
                elif coord in self.last_move:
                    fill = HEX_LAST
                elif coord in self.pending:
                    fill = HEX_PENDING
                elif coord == hover and self.state == HUMAN_TURN and cell is None:
                    fill = HEX_HOVER
                else:
                    fill = HEX_EMPTY

                corners = _corners(cx, cy, size - 1.5)
                draw_hex(surf, fill, HEX_BORDER, corners)

                if cell:
                    draw_piece(surf, cell, cx, cy, size)
                elif coord in self.pending:
                    # Ghost of the human's piece (confirmed selection)
                    draw_piece(surf, self.human_player, cx, cy, size * 0.80)
                elif coord == hover and self.state == HUMAN_TURN and len(self.pending) < 2:
                    # Faint hover preview
                    draw_ghost_piece(surf, self.human_player, cx, cy, size)

    def _draw_panel(self):
        surf = self.surf
        W, H = surf.get_size()
        panel_y = H - PANEL_H

        pygame.draw.rect(surf, STATUS_BG, (0, panel_y, W, PANEL_H))
        pygame.draw.line(surf, HEX_BORDER, (0, panel_y), (W, panel_y), 1)

        # Colour dot for the current player
        dot_col = X_FILL if self.current_player == 'X' else O_FILL
        cy_dot  = panel_y + PANEL_H // 2
        pygame.draw.circle(surf, dot_col, (26, cy_dot), 10)
        if self.state == GAME_OVER:
            pygame.draw.circle(surf, (255, 215, 0), (26, cy_dot), 10, 2)

        # Status label
        label = self.font_med.render(self._status_text(), True, TEXT_COL)
        surf.blit(label, (48, cy_dot - label.get_height() // 2))

        # Hint text (right-aligned)
        hint_txt = 'R = new game   Scroll = zoom   Middle/Right-drag = pan'
        hint = self.font_small.render(hint_txt, True, DIM_COL)
        surf.blit(hint, (W - hint.get_width() - 12, cy_dot - hint.get_height() // 2))

    # ── Main loop ─────────────────────────────────────────────────────────

    def run(self):
        while True:
            self.clock.tick(60)

            # Collect bot result
            if self.state == BOT_THINKING and self._bot_result is not None:
                (q1, r1), (q2, r2) = self._bot_result
                self._bot_result = None
                self._apply_move(q1, r1, q2, r2)

            # Event processing
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()

                elif ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        pygame.quit()
                        sys.exit()
                    elif ev.key in (pygame.K_r, pygame.K_F2):
                        self._new_game()

                elif ev.type == pygame.MOUSEWHEEL:
                    mx, my = pygame.mouse.get_pos()
                    self.handle_scroll(mx, my, ev.y)

                elif ev.type == pygame.MOUSEBUTTONDOWN:
                    if ev.button == 1:
                        self.handle_click(*ev.pos)
                    elif ev.button in (2, 3):
                        self._pan_start = (*ev.pos, self.ox, self.oy)

                elif ev.type == pygame.MOUSEBUTTONUP:
                    if ev.button in (2, 3):
                        self._pan_start = None

                elif ev.type == pygame.MOUSEMOTION:
                    mx, my = ev.pos
                    W, H = self.surf.get_size()
                    self._hover = (
                        pixel_to_axial(mx, my, self.size, self.ox, self.oy)
                        if my < H - PANEL_H else None
                    )
                    if self._pan_start and (ev.buttons[1] or ev.buttons[2]):
                        sx, sy, sox, soy = self._pan_start
                        self.ox = sox + (mx - sx)
                        self.oy = soy + (my - sy)

            # Draw
            self._draw_board()
            self._draw_panel()
            pygame.display.flip()


# ── Entry point ───────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description='HTT Pygame Interface')
    parser.add_argument('--play',    type=str, default='X', choices=['X', 'O', 'x', 'o'],
                        help='Which side you play (default: X)')
    parser.add_argument('--depth',   type=int, default=3,
                        help='Bot search depth in turns (default: 3)')
    parser.add_argument('--workers', type=int, default=4,
                        help='Parallel worker threads (default: 4)')
    args = parser.parse_args()
    HTTGame(human_player=args.play.upper(), depth=args.depth, workers=args.workers).run()


if __name__ == '__main__':
    main()
