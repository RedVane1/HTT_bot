#!/usr/bin/env python3
"""engine.py - CLI engine for the HTT bot.

Usage:
  python engine.py [--notation "<HTT notation>"] [--depth N] [--workers N]

If no notation is provided, starts from the initial state (X at [0,0] implicit,
O to move first).

Outputs the best move in HTT coordinate format and the updated game notation
to stdout. Progress/timing info goes to stderr.
"""

import argparse
import sys
import time

from board import Board
from notation import GameRecord, GameMetadata, parse, serialize, board_from_record
from search import get_best_move


def main() -> None:
    parser = argparse.ArgumentParser(description='HTT Bot Engine')
    parser.add_argument('--notation', type=str, default=None,
                        help='HTT notation string of the current game state')
    parser.add_argument('--depth',   type=int, default=3,
                        help='Search depth in turns (default: 3)')
    parser.add_argument('--workers', type=int, default=4,
                        help='Parallel worker processes (default: 4)')
    parser.add_argument('--player',  type=str, default=None,
                        help='Force the bot to play as X or O')
    args = parser.parse_args()

    if args.notation:
        record = parse(args.notation)
        board, current_player = board_from_record(record)
        if current_player is None:
            print("Game is already over.", file=sys.stderr)
            sys.exit(1)
    else:
        board = Board(initial=True)
        record = GameRecord()
        current_player = 'O'  # X's first move is already placed implicitly

    if args.player:
        current_player = args.player.upper()

    if board.winner:
        print(f"Game over. Winner: {board.winner}", file=sys.stderr)
        sys.exit(1)

    print(f"Bot ({current_player}) thinking at depth {args.depth}...", file=sys.stderr)
    t0 = time.time()
    (q1, r1), (q2, r2) = get_best_move(board, current_player, args.depth, args.workers)
    elapsed = time.time() - t0

    print(f"Thought for {elapsed:.2f}s", file=sys.stderr)

    board.place(q1, r1, current_player)
    board.place(q2, r2, current_player)
    record.turns.append([(q1, r1), (q2, r2)])

    if board.winner:
        record.metadata.endreason = 'win'
        record.metadata.winner = 'cross' if board.winner == 'X' else 'circle'

    print(f"Move: [{q1},{r1}] [{q2},{r2}]")
    print(f"Notation: {serialize(record)}")


if __name__ == '__main__':
    main()