"""Bitboard chess board representation.

Squares are indexed 0..63 with a1 = 0, h1 = 7, a8 = 56, h8 = 63.
Each piece type for each color is stored as a 64-bit integer (bitboard)
where bit ``s`` is set when a piece of that type stands on square ``s``.

The board supports ``make_move`` / ``unmake_move`` with a full undo stack,
tracks castling rights, en-passant square, halfmove clock and fullmove number.
"""

WHITE = 0
BLACK = 1

PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING = range(6)

PIECE_CHARS = "PNBRQK"
PIECE_NAMES = ["pawn", "knight", "bishop", "rook", "queen", "king"]

# Castling right bits.
CASTLE_WK, CASTLE_WQ, CASTLE_BK, CASTLE_BQ = 1, 2, 4, 8

# Move flags.
NORMAL, DOUBLE_PAWN, EN_PASSANT, CASTLE_K, CASTLE_Q, PROMOTION = range(6)

A1, B1, C1, D1, E1, F1, G1, H1 = range(8)
A8, B8, C8, D8, E8, F8, G8, H8 = range(56, 64)

# Precomputed geometry -------------------------------------------------------

def _file_wrap_ok(frm, to):
    """True when the file distance between squares is at most 1 (no wrap)."""
    return abs((frm % 8) - (to % 8)) <= 1


def _ray(square, d_file, d_rank):
    """Squares from ``square`` outward along (d_file, d_rank), exclusive."""
    out = []
    f, r = square % 8, square // 8
    while True:
        f += d_file
        r += d_rank
        if not (0 <= f < 8 and 0 <= r < 8):
            return out
        out.append(r * 8 + f)


KNIGHT_DELTAS = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
KING_DELTAS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
BISHOP_DIRS = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
ROOK_DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1)]

KNIGHT_MOVES = []
KING_MOVES = []
RAYS = []  # RAYS[square] = list of (dir_dx, dir_dy, [squares...]) for all 8 dirs

for _s in range(64):
    _f, _r = _s % 8, _s // 8
    KNIGHT_MOVES.append([(_r + dr) * 8 + (_f + df)
                         for df, dr in KNIGHT_DELTAS
                         if 0 <= _f + df < 8 and 0 <= _r + dr < 8])
    KING_MOVES.append([(_r + dr) * 8 + (_f + df)
                       for df, dr in KING_DELTAS
                       if 0 <= _f + df < 8 and 0 <= _r + dr < 8])
    _rays = []
    for _df, _dr in BISHOP_DIRS + ROOK_DIRS:
        _path = _ray(_s, _df, _dr)
        if _path:
            _rays.append((_df, _dr, _path))
    RAYS.append(_rays)

# Pawn attack tables: PAWN_ATTACKS[color][square] = squares a pawn of that
# color standing on ``square`` attacks.
PAWN_ATTACKS = {WHITE: [], BLACK: []}
for _s in range(64):
    _f, _r = _s % 8, _s // 8
    PAWN_ATTACKS[WHITE].append([(_r + 1) * 8 + nf
                                for nf in (_f - 1, _f + 1)
                                if 0 <= nf < 8 and _r + 1 < 8])
    PAWN_ATTACKS[BLACK].append([(_r - 1) * 8 + nf
                               for nf in (_f - 1, _f + 1)
                               if 0 <= nf < 8 and _r - 1 >= 0])


# The same tables as bitmasks, for fast attack tests.
KNIGHT_MASKS = [sum(1 << t for t in KNIGHT_MOVES[s]) for s in range(64)]
KING_MASKS = [sum(1 << t for t in KING_MOVES[s]) for s in range(64)]
PAWN_MASKS = {c: [sum(1 << t for t in PAWN_ATTACKS[c][s]) for s in range(64)]
              for c in (WHITE, BLACK)}
# Rays split by kind: ORTHO_RAYS / DIAG_RAYS[square] = list of square lists.
ORTHO_RAYS = [[p for df, dr, p in RAYS[s] if df == 0 or dr == 0] for s in range(64)]
DIAG_RAYS = [[p for df, dr, p in RAYS[s] if df != 0 and dr != 0] for s in range(64)]


# Zobrist keys, generated from a fixed seed so hashes are reproducible.
def _zobrist_keys():
    import random
    rng = random.Random(0x5EED)
    pieces = [[[rng.getrandbits(64) for _ in range(64)] for _ in range(6)]
              for _ in range(2)]
    castling = [rng.getrandbits(64) for _ in range(16)]
    ep_file = [rng.getrandbits(64) for _ in range(8)]
    side = rng.getrandbits(64)
    return pieces, castling, ep_file, side


Z_PIECE, Z_CASTLE, Z_EP, Z_SIDE = _zobrist_keys()


def sq_name(square):
    """Return algebraic square name, e.g. 0 -> 'a1'."""
    return chr(ord('a') + square % 8) + str(square // 8 + 1)


def parse_square(name):
    """Parse an algebraic square name like 'e4' into its index."""
    name = name.strip().lower()
    if len(name) != 2 or not ('a' <= name[0] <= 'h') or not ('1' <= name[1] <= '8'):
        raise ValueError("bad square: %r" % name)
    return (int(name[1]) - 1) * 8 + (ord(name[0]) - ord('a'))


def popcount(bb):
    return bin(bb).count('1')


def lsb(bb):
    """Index of the least significant set bit (bb must be nonzero)."""
    return (bb & -bb).bit_length() - 1


class Move(object):
    """A move from ``frm`` to ``to`` with optional promotion / flag."""

    __slots__ = ("frm", "to", "promotion", "flag")

    def __init__(self, frm, to, promotion=None, flag=NORMAL):
        self.frm = frm
        self.to = to
        self.promotion = promotion  # piece type index or None
        self.flag = flag

    def uci(self):
        s = sq_name(self.frm) + sq_name(self.to)
        if self.promotion is not None:
            s += PIECE_CHARS[self.promotion].lower()
        return s

    def __eq__(self, other):
        return (isinstance(other, Move) and
                (self.frm, self.to, self.promotion, self.flag) ==
                (other.frm, other.to, other.promotion, other.flag))

    def __hash__(self):
        return hash((self.frm, self.to, self.promotion, self.flag))

    def __repr__(self):
        return "Move(%s)" % self.uci()


class Board(object):
    """Mutable chess position backed by 64-bit integer bitboards."""

    def __init__(self):
        self.pieces = [[0] * 6, [0] * 6]   # pieces[color][piece_type]
        self.side = WHITE
        self.castling = 0
        self.ep = None                     # en-passant target square or None
        self.halfmove = 0
        self.fullmove = 1
        self._undo = []
        self.hash = 0          # Zobrist key; see compute_hash()
        self.history = []      # hashes of earlier positions, oldest first

    # -- basic queries -------------------------------------------------------

    def piece_at(self, square):
        """Return (color, piece_type) at ``square`` or None if empty."""
        bit = 1 << square
        for color in (WHITE, BLACK):
            pcs = self.pieces[color]
            if (pcs[0] | pcs[1] | pcs[2] | pcs[3] | pcs[4] | pcs[5]) & bit:
                for pt in range(6):
                    if pcs[pt] & bit:
                        return (color, pt)
        return None

    def occupied(self, color):
        p = self.pieces[color]
        return p[0] | p[1] | p[2] | p[3] | p[4] | p[5]

    def all_occupied(self):
        return self.occupied(WHITE) | self.occupied(BLACK)

    def _ep_key(self, ep, side):
        """Zobrist contribution of an en-passant square: only counted when a
        pawn of ``side`` could actually capture there, so positions that
        differ only by an unusable ep square hash identically."""
        if ep is not None and (self.pieces[side][PAWN] &
                               PAWN_MASKS[BLACK if side == WHITE else WHITE][ep]):
            return Z_EP[ep % 8]
        return 0

    def compute_hash(self):
        """Recompute the Zobrist key from scratch (used after FEN parsing and
        to verify the incremental updates)."""
        h = 0
        for color in (WHITE, BLACK):
            for pt in range(6):
                bb = self.pieces[color][pt]
                while bb:
                    s = (bb & -bb).bit_length() - 1
                    bb &= bb - 1
                    h ^= Z_PIECE[color][pt][s]
        h ^= Z_CASTLE[self.castling]
        h ^= self._ep_key(self.ep, self.side)
        if self.side == BLACK:
            h ^= Z_SIDE
        return h

    def king_square(self, color):
        return lsb(self.pieces[color][KING])

    # -- make / unmake -------------------------------------------------------

    def make_move(self, move):
        """Apply ``move`` and push undo state onto the history stack."""
        us = self.side
        them = BLACK if us == WHITE else WHITE
        frm, to = move.frm, move.to
        frm_bb, to_bb = 1 << frm, 1 << to

        captured = self.piece_at(to)
        self._undo.append((move, captured, self.castling, self.ep,
                           self.halfmove, self.hash))
        self.history.append(self.hash)
        h = self.hash ^ self._ep_key(self.ep, us) ^ Z_CASTLE[self.castling] ^ Z_SIDE

        pt = self.piece_at(frm)[1]
        self.pieces[us][pt] &= ~frm_bb
        h ^= Z_PIECE[us][pt][frm]

        # Clear any captured piece (en passant clears a different square).
        if move.flag == EN_PASSANT:
            cap_sq = to - 8 if us == WHITE else to + 8
            self.pieces[them][PAWN] &= ~(1 << cap_sq)
            h ^= Z_PIECE[them][PAWN][cap_sq]
        elif captured is not None:
            self.pieces[captured[0]][captured[1]] &= ~to_bb
            h ^= Z_PIECE[captured[0]][captured[1]][to]

        # Place the moving piece (promoted piece if applicable).
        placed = move.promotion if move.promotion is not None else pt
        self.pieces[us][placed] |= to_bb
        h ^= Z_PIECE[us][placed][to]

        # Castling also moves the rook.
        if move.flag == CASTLE_K:
            rank = 0 if us == WHITE else 7
            rook_bb = 1 << (rank * 8 + 7)
            self.pieces[us][ROOK] &= ~rook_bb
            self.pieces[us][ROOK] |= 1 << (rank * 8 + 5)
            h ^= Z_PIECE[us][ROOK][rank * 8 + 7] ^ Z_PIECE[us][ROOK][rank * 8 + 5]
        elif move.flag == CASTLE_Q:
            rank = 0 if us == WHITE else 7
            rook_bb = 1 << (rank * 8)
            self.pieces[us][ROOK] &= ~rook_bb
            self.pieces[us][ROOK] |= 1 << (rank * 8 + 3)
            h ^= Z_PIECE[us][ROOK][rank * 8] ^ Z_PIECE[us][ROOK][rank * 8 + 3]

        # Castling rights bookkeeping.
        c = self.castling
        if pt == KING:
            if us == WHITE:
                c &= ~(CASTLE_WK | CASTLE_WQ)
            else:
                c &= ~(CASTLE_BK | CASTLE_BQ)
        if frm == A1 or to == A1:
            c &= ~CASTLE_WQ
        if frm == H1 or to == H1:
            c &= ~CASTLE_WK
        if frm == A8 or to == A8:
            c &= ~CASTLE_BQ
        if frm == H8 or to == H8:
            c &= ~CASTLE_BK
        self.castling = c

        # En-passant target.
        if move.flag == DOUBLE_PAWN:
            self.ep = (frm + to) // 2
        else:
            self.ep = None

        # Clocks.
        if pt == PAWN or captured is not None or move.flag == EN_PASSANT:
            self.halfmove = 0
        else:
            self.halfmove += 1
        if us == BLACK:
            self.fullmove += 1
        self.side = them
        self.hash = h ^ Z_CASTLE[self.castling] ^ self._ep_key(self.ep, them)

    def unmake_move(self):
        """Revert the most recent ``make_move``."""
        (move, captured, self.castling, self.ep, self.halfmove,
         self.hash) = self._undo.pop()
        self.history.pop()
        them = self.side                # side that just moved
        us = WHITE if them == BLACK else BLACK
        self.side = us
        if us == BLACK:
            self.fullmove -= 1

        frm, to = move.frm, move.to
        frm_bb, to_bb = 1 << frm, 1 << to
        moving_pt = PAWN if move.promotion is not None else self.piece_at(to)[1]

        self.pieces[us][self.piece_at(to)[1]] &= ~to_bb
        self.pieces[us][moving_pt] |= frm_bb

        if move.flag == EN_PASSANT:
            cap_sq = to - 8 if us == WHITE else to + 8
            self.pieces[them][PAWN] |= 1 << cap_sq
        elif captured is not None:
            self.pieces[captured[0]][captured[1]] |= to_bb

        if move.flag == CASTLE_K:
            rank = 0 if us == WHITE else 7
            self.pieces[us][ROOK] &= ~(1 << (rank * 8 + 5))
            self.pieces[us][ROOK] |= 1 << (rank * 8 + 7)
        elif move.flag == CASTLE_Q:
            rank = 0 if us == WHITE else 7
            self.pieces[us][ROOK] &= ~(1 << (rank * 8 + 3))
            self.pieces[us][ROOK] |= 1 << (rank * 8)

    # -- attacks --------------------------------------------------------------

    def attacked_by(self, square, by_color):
        """True if ``square`` is attacked by any piece of ``by_color``."""
        pcs = self.pieces[by_color]
        # A pawn of by_color attacks ``square`` if it stands where a pawn of
        # the other color on ``square`` would attack.
        if pcs[PAWN] & PAWN_MASKS[BLACK if by_color == WHITE else WHITE][square]:
            return True
        if pcs[KNIGHT] & KNIGHT_MASKS[square]:
            return True
        if pcs[KING] & KING_MASKS[square]:
            return True

        rooks_queens = pcs[ROOK] | pcs[QUEEN]
        bishops_queens = pcs[BISHOP] | pcs[QUEEN]
        if not (rooks_queens or bishops_queens):
            return False
        w, b = self.pieces
        occupied_bb = (w[0] | w[1] | w[2] | w[3] | w[4] | w[5] |
                       b[0] | b[1] | b[2] | b[3] | b[4] | b[5])
        if rooks_queens:
            for path in ORTHO_RAYS[square]:
                for s in path:
                    bit = 1 << s
                    if occupied_bb & bit:
                        if rooks_queens & bit:
                            return True
                        break
        if bishops_queens:
            for path in DIAG_RAYS[square]:
                for s in path:
                    bit = 1 << s
                    if occupied_bb & bit:
                        if bishops_queens & bit:
                            return True
                        break
        return False

    def in_check(self, color):
        return self.attacked_by(self.king_square(color), BLACK if color == WHITE else WHITE)

    # -- misc ----------------------------------------------------------------

    # -- draw rules -----------------------------------------------------------

    def repetition_count(self):
        """How many times the current position has occurred, counting this
        occurrence.  Only positions since the last capture or pawn move (the
        halfmove clock window) can repeat."""
        window = self.history[-self.halfmove:] if self.halfmove else []
        return 1 + window.count(self.hash)

    def is_fifty_move_draw(self):
        return self.halfmove >= 100

    def insufficient_material(self):
        """True for K v K, K+minor v K and K+B v K+B with same-colored
        bishops: positions where neither side can ever mate."""
        w, b = self.pieces
        if w[PAWN] | b[PAWN] | w[ROOK] | b[ROOK] | w[QUEEN] | b[QUEEN]:
            return False
        minors = w[KNIGHT] | w[BISHOP] | b[KNIGHT] | b[BISHOP]
        count = popcount(minors)
        if count <= 1:
            return True
        if w[KNIGHT] | b[KNIGHT]:
            return False
        light = 0x55AA55AA55AA55AA  # b1, d1, ... light squares
        bishops = w[BISHOP] | b[BISHOP]
        return not (bishops & light) or not (bishops & ~light)

    def draw_reason(self):
        """Name of the draw rule that applies now (ignoring stalemate), or
        None."""
        if self.is_fifty_move_draw():
            return "fifty-move rule"
        if self.repetition_count() >= 3:
            return "threefold repetition"
        if self.insufficient_material():
            return "insufficient material"
        return None

    def ascii(self):
        """Return an ASCII rendering of the board, rank 8 first."""
        rows = []
        for r in range(7, -1, -1):
            row = []
            for f in range(8):
                pc = self.piece_at(r * 8 + f)
                if pc is None:
                    row.append('.')
                else:
                    ch = PIECE_CHARS[pc[1]]
                    row.append(ch if pc[0] == WHITE else ch.lower())
            rows.append(str(r + 1) + ' ' + ' '.join(row))
        rows.append('  a b c d e f g h')
        return '\n'.join(rows)

    def copy(self):
        b = Board()
        b.pieces = [list(self.pieces[0]), list(self.pieces[1])]
        b.side = self.side
        b.castling = self.castling
        b.ep = self.ep
        b.halfmove = self.halfmove
        b.fullmove = self.fullmove
        b.hash = self.hash
        b.history = list(self.history)
        return b
