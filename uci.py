"""Universal Chess Interface (UCI) front end, so the engine can be used
from chess GUIs (Cute Chess, Arena, BanksiaGUI...) and match runners.

Supported: uci, isready, ucinewgame, position [startpos|fen ...] [moves
...], go [depth N | movetime MS | wtime/btime/winc/binc/movestogo],
stop, quit.  Search is synchronous, so ``stop`` has nothing to interrupt."""

import sys

from board import WHITE
from fen import parse_fen, START_FEN
from moves import legal_moves
from search import Searcher, mate_in

ENGINE_NAME = "bitboard-chess-engine"
ENGINE_AUTHOR = "Cole Parsons"
MAX_DEPTH = 64


def _uci_score(score):
    m = mate_in(score)
    return "mate %d" % m if m is not None else "cp %d" % score


def parse_position(tokens):
    """Board from the arguments of a ``position`` command."""
    if not tokens:
        raise ValueError("position needs startpos or fen")
    if tokens[0] == "startpos":
        board, rest = parse_fen(START_FEN), tokens[1:]
    elif tokens[0] == "fen":
        if "moves" in tokens:
            i = tokens.index("moves")
            fen, rest = " ".join(tokens[1:i]), tokens[i:]
        else:
            fen, rest = " ".join(tokens[1:]), []
        board = parse_fen(fen)
    else:
        raise ValueError("position needs startpos or fen")
    if rest and rest[0] == "moves":
        for uci in rest[1:]:
            move = next((m for m in legal_moves(board) if m.uci() == uci), None)
            if move is None:
                raise ValueError("illegal move in position: %s" % uci)
            board.make_move(move)
    return board


def budget_seconds(args, side):
    """(max depth, time limit in seconds or None) for a ``go`` command."""
    opts = {}
    i = 0
    while i < len(args):
        if i + 1 < len(args) and args[i] in ("depth", "movetime", "wtime", "btime",
                                             "winc", "binc", "movestogo", "nodes"):
            try:
                opts[args[i]] = int(args[i + 1])
            except ValueError:
                pass
            i += 2
        else:
            i += 1
    depth = opts.get("depth", MAX_DEPTH)
    if "movetime" in opts:
        return depth, max(opts["movetime"], 1) / 1000.0
    clock = opts.get("wtime" if side == WHITE else "btime")
    if clock is not None:
        inc = opts.get("winc" if side == WHITE else "binc", 0)
        moves_left = opts.get("movestogo", 30)
        # Spend an even share of the clock plus most of the increment, and
        # never more than a third of what is left.
        spend = min(clock / max(moves_left, 1) + inc * 0.8, clock / 3.0)
        return depth, max(spend, 10) / 1000.0
    if "depth" in opts:
        return depth, None
    return 4, None   # bare "go": a quick fixed-depth answer


class UciEngine(object):
    def __init__(self, out=None):
        self.out = out or sys.stdout
        self.board = parse_fen(START_FEN)
        self.searcher = Searcher()

    def send(self, line):
        self.out.write(line + "\n")
        self.out.flush()

    def handle(self, line):
        """Process one command line; returns False on ``quit``."""
        tokens = line.split()
        if not tokens:
            return True
        cmd, args = tokens[0], tokens[1:]
        if cmd == "uci":
            self.send("id name %s" % ENGINE_NAME)
            self.send("id author %s" % ENGINE_AUTHOR)
            self.send("uciok")
        elif cmd == "isready":
            self.send("readyok")
        elif cmd == "ucinewgame":
            self.searcher = Searcher()
            self.board = parse_fen(START_FEN)
        elif cmd == "position":
            try:
                self.board = parse_position(args)
            except (ValueError, IndexError) as exc:
                self.send("info string error: %s" % exc)
        elif cmd == "go":
            self.go(args)
        elif cmd == "quit":
            return False
        elif cmd == "stop":
            pass
        else:
            self.send("info string unknown command: %s" % cmd)
        return True

    def go(self, args):
        if not legal_moves(self.board):
            self.send("bestmove 0000")
            return
        depth, limit = budget_seconds(args, self.board.side)
        result = self.searcher.search(self.board, depth, limit)
        pv = self.searcher.principal_variation(self.board, result.move)
        self.send("info depth %d score %s nodes %d time %d pv %s" % (
            result.depth, _uci_score(result.score), result.nodes,
            int(result.elapsed * 1000), " ".join(m.uci() for m in pv)))
        self.send("bestmove %s" % result.move.uci())


def main(stdin=None, stdout=None):
    engine = UciEngine(stdout)
    for line in (stdin or sys.stdin):
        if not engine.handle(line.strip()):
            break


if __name__ == "__main__":
    main()
