# Bitboard Chess Engine

A chess engine written in pure Python (standard library only) that uses
**bitboards** for board representation, **perft-validated** legal move
generation, and **negamax search with alpha-beta pruning**.

## The hard system

The core engine is the **negamax alpha-beta search** running on top of
perft-exact move generation. The hard problem is *correctness AND
strength*: every one of the up to ~40 moves in a position must be legal
(pins, en-passant discovered checks, castling through check,
underpromotions), and the search must convert that correctness into
measurable playing strength.

**How it is scored** — run the suite:

```
python3 -m unittest discover -s tests -v
```

- **Move-generation correctness**: perft node counts must match the
  published references exactly — start position depths 1–4 =
  20 / 400 / 8,902 / 197,281, plus kiwipete and three other adversarial
  positions (en-passant pins, castling, promotion captures). All 25
  tests pass in ~20 s as of the last run.
- **Search correctness**: the suite asserts the engine finds mate-in-one,
  prefers a free queen, only returns legal moves, and that evaluation
  signs are from the side to move's perspective. It finds Qxf7# in a
  live Italian-game position at depth 3.
- **Playing strength today**: `cli.py match` plays paired-opening
  engine-vs-engine matches. Depth 3 scored +6 =2 -0 (87.5%, about +338
  Elo) against depth 1 over 8 games, four of the wins by checkmate; two
  wins still needed material adjudication, so converting won endgames is
  the clear weak spot.

**Scale it must handle**: full games at several seconds per move. On the
reference machine (Apple Silicon, Python 3.9) the engine searches at
~20,000 nodes/s (with quiescence and make/unmake, no board copying):

| Measurement (last run) | Result |
| --- | --- |
| Perft speed, start position | 197,281 nodes at depth 4 in 5.0 s = ~39,400 nodes/s with Zobrist updates (7.3 s before occupancy caching) |
| Perft speed, kiwipete | 97,862 nodes at depth 3 in 2.1 s = ~46,800 nodes/s (was 3.4 s) |
| Search, start position, depth 3 complete | 0.06 s (1,240 nodes) |
| Search, start position, depth 4 complete | 0.37 s (3,888 nodes; 191,250 before the transposition table and killers) |
| Search, start position, depth 5 complete | 1.5 s (30,430 nodes; 22.5 s / 589,918 nodes before killer and history ordering) |
| Search in a 5 s budget (start position) | completes depth 5 (b1c3, score 40), stops at 5.04 s inside depth 6 and discards that partial iteration |

The honest statement of the bar: at ~20k nodes/s in pure Python the
engine reaches depth 5 in a few-second budget. A competitive engine
needs depth 6+ in the same budget; the roadmap is cut so that most
milestones attack exactly that gap (see below).

## Overview

Each of the 12 piece-type/color combinations is stored as a single 64-bit
integer where bit `s` corresponds to square `s` (a1 = 0, h8 = 63). Move
generation iterates set bits and precomputed attack tables (knight/king jumps,
sliding rays, pawn attack tables). Pseudo-legal moves are filtered by a
make/unmake king-safety check, which transparently handles pins and
en-passant discovered checks. The whole generator is validated with **perft**
against known node counts, including the tricky "kiwipete" position and
positions with en-passant pins and underpromotions.

## Features implemented so far

- 64-bit bitboard representation for all piece types and colors
- Full legal move generation: all pieces, castling (with through-check
  tests), en passant, promotions and underpromotions
- Make/unmake with a complete undo stack (no board copying)
- Incremental 64-bit Zobrist hashing (fixed seed, ep square counted only
  when a capture is possible) plus a history of earlier position keys
- FEN parsing and serialization with round-trip tests
- Standard Algebraic Notation output and input (`Nbd2`, `exd6`, `b8=Q+`,
  `O-O-O`, `Re8#`)
- Perft and divide (per-root-move node counting)
- Negamax search with alpha-beta pruning and iterative deepening
- Material + piece-square evaluation (Simplified Evaluation tables), with
  the king table tapered from middlegame to endgame by non-pawn material
- Move ordering: transposition-table move, MVV-LVA captures, killer
  moves, then quiet moves by history score
- Transposition table (kept across moves in play mode); tests check it
  returns the same scores as the plain search
- Quiescence search (captures only) to dampen horizon effects
- Mate/stalemate detection with mate-distance scores (nearest mate wins)
- Draw rules: threefold repetition, fifty-move rule and insufficient
  material; the search scores repeated or dead positions as 0 and play
  mode announces the draw
- ASCII board rendering and an interactive play mode against the engine,
  with undo and PGN export
- CLI: `board`, `perft`, `eval`, `search` (per-depth principal variation),
  `play` (fixed depth or `--time` per move), `uci`, `match`

## Roadmap

Most of the remaining work attacks the hard problem — turning perft-exact
correctness into measurable strength:

- [x] **Self-play match harness** (`cli.py match`): paired openings,
      W/D/L, score and Elo difference for depth or time budgets
- [ ] **Self-play Elo ladder**: run the harness on every search change
      against the previous commit so each lands with a win-rate delta
- [ ] **Tactical test suite**: a standard set (WAC / mate-in-N positions)
      run as part of the unit tests, reporting puzzles-solved by depth
- [x] **Transposition table with Zobrist hashing**: exact/lower/upper
      bound entries, table move searched first, mate scores stored
      relative to the node
- [x] **Killer moves and history heuristic**: two killers per ply and a
      depth-squared history table; across five test positions this cut
      nodes from 235,244 to 135,061 (29.3 s to 17.7 s) with identical scores
- [ ] **Null-move pruning and late move reductions** — the biggest
      depth-per-second levers
- [ ] **Perft speed**: bulk-counting at the leaf level, then C via
      ctypes for the hot move-generation path (bar: keep 100% perft
      agreement with the Python tables)
- [x] Endgame king table blended in as material comes off: depth 3
      self-play now mates K+R v K (77 plies) and keeps the pawn in K+P v K
      (it lost it to a draw before); K+Q v K still needs adjudication
- [ ] Mop-up evaluation (drive the lone king to the edge) and pawn races
- [x] UCI protocol for use with chess GUIs (`cli.py uci`)
- [ ] Rating on a public ladder through the UCI front end (a strength
      measurement, not just a feature)

## Requirements

- Python 3.9+ (developed and tested on 3.9.6)
- No third-party packages — standard library only

## How to run

Run the test suite (perft validation, FEN round-trips, search behaviour):

```
python3 -m unittest discover -s tests -v
```

Actual output (tail):

```
test_depth_3 (test_perft.TestKiwipetePerft) ... ok
test_depths_1_and_2 (test_perft.TestKiwipetePerft) ... ok
test_make_unmake_restores_position (test_perft.TestOtherPositions) ... ok
test_position_3 (test_perft.TestOtherPositions) ... ok
test_position_4 (test_perft.TestOtherPositions) ... ok
test_position_5_promotions (test_perft.TestOtherPositions) ... ok
test_depths_1_to_4 (test_perft.TestStartPosPerft) ... ok
test_engine_moves_are_legal (test_search.TestSearch) ... ok
test_evaluation_material (test_search.TestSearch) ... ok
test_evaluation_sign (test_search.TestSearch) ... ok
test_finds_mate_in_one (test_search.TestSearch) ... ok
test_prefers_free_queen (test_search.TestSearch) ... ok

----------------------------------------------------------------------
Ran 25 tests in 20.124s

OK
```

### Perft reference numbers verified by the test suite

| Position | Depth | Nodes |
| --- | --- | --- |
| Start position | 1 / 2 / 3 / 4 | 20 / 400 / 8,902 / 197,281 |
| Kiwipete | 1 / 2 / 3 | 48 / 2,039 / 97,862 |
| Position 3 (en-passant pins) | 1 / 2 / 3 | 14 / 191 / 2,812 |
| Position 4 (castling, promotions) | 1 / 2 / 3 | 6 / 264 / 9,467 |
| Position 5 (promotion captures) | 1 / 2 | 44 / 1,486 |

Perft node counting from the start position:

```
$ python3 cli.py perft 4
197281

$ python3 cli.py perft 3 --fen "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq -"
97862
```

(`perft 4` from the start position takes about 4.5 seconds on an M-series Mac.)

Per-root-move divide breakdown:

```
$ python3 cli.py perft 2 --fen "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq -" --divide
a1b1: 43
a1c1: 43
a1d1: 43
a2a3: 44
...
h1g1: 43
total: 2039
```

Print an ASCII board from any FEN:

```
$ python3 cli.py board --fen "4k3/8/8/8/8/8/8/4K2R w - - 0 1"
8 . . . . k . . .
7 . . . . . . . .
6 . . . . . . . .
5 . . . . . . . .
4 . . . . . . . .
3 . . . . . . . .
2 . . . . . . . .
1 . . . . K . . R
  a b c d e f g h
```

Static evaluation (centipawns from the side to move's perspective):

```
$ python3 cli.py eval --fen "4k3/8/8/8/8/8/8/4K2R w - - 0 1"
(ASCII board as above)
evaluation (side to move): 500 centipawns
```

Analyse a position: one line per finished depth with the score, node
count, cumulative time and principal variation (read from the
transposition table), then the best move. `--time SECONDS` replaces the
fixed depth with a clock:

```
$ python3 cli.py search --depth 5
depth  1  +50 cp     nodes      41    0.00s  pv Nc3
depth  2  +0 cp      nodes     202    0.02s  pv Nc3 Nc6
depth  3  +50 cp     nodes    1106    0.07s  pv Nc3 Nc6 Nf3
depth  4  +0 cp      nodes    2753    0.41s  pv Nc3 Nc6 Nf3 Nf6
depth  5  +40 cp     nodes   28241    1.80s  pv Nc3 Nc6 Nf3 Nf6 d4
bestmove b1c3 (Nc3)

$ python3 cli.py search --fen "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
depth  1  +85 cp     nodes      85    0.00s  pv Qxf7#
depth  2  mate in 1  nodes     299    0.04s  pv Qxf7#
bestmove f3f7 (Qxf7#)
```

Play a game against the engine. Type moves in UCI (`e2e4`, `e7e8q`) or
SAN (`e4`, `Nf3`, `O-O`, `exd5`); the engine prints both forms and
replies automatically. `--color black` lets the engine open, `--color both`
is analysis mode where the engine only moves when you type `go [depth]`.
Other commands: `moves`, `undo` (takes back your move and the engine reply),
`pgn` (print the game so far), `board`, `fen`, `new` (back to the starting
position), `quit`.

```
$ python3 cli.py play --depth 3
...
FEN: rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1
side to move: white
> e2e4
...
engine: b8c6 Nc6  (+10 cp, depth 3, 1375 nodes, 0.11s)
8 r . b q k b n r
7 p p p p p p p p
6 . . n . . . . .
5 . . . . . . . .
4 . . . . P . . .
3 . . . . . . . .
2 P P P P . P P P
1 R N B Q K B N R
  a b c d e f g h
FEN: r1bqkbnr/pppppppp/2n5/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 2
side to move: white
> d2d4
...
engine: d7d5 d5  (+20 cp, depth 3, 1828 nodes, 0.23s)
```

Save the game as PGN (SAN movetext, `SetUp`/`FEN` tags when the game
started from a custom position) with `--pgn FILE`; the file is written
when play ends:

```
$ python3 cli.py play --depth 3 --pgn game.pgn
...
> e4
...
> d4
...
> quit
PGN written to game.pgn

$ cat game.pgn
[Event "Casual game"]
[Site "?"]
[Date "2026.12.18"]
[Round "-"]
[White "Human"]
[Black "bitboard-chess-engine"]
[Result "*"]

1. e4 Nc6 2. d4 d5 *
```

Give the engine a clock instead of a fixed depth with `--time SECONDS`;
it deepens until the budget runs out and plays the move from the last
finished iteration:

```
$ python3 cli.py play --time 2
...
> e2e4
...
engine: g8f6 Nf6  (-35 cp, depth 4, 22528 nodes, 2.02s)
```

Scores are shown in centipawns, or as a mate distance once the search
proves one:

```
$ python3 cli.py play --color both --fen "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1"
...
> go 3
engine: e1e8 Re8#  (mate in 1, depth 2, 253 nodes, 0.01s)
...
FEN: 4R1k1/5ppp/8/8/8/8/5PPP/6K1 b - - 1 1
side to move: black
checkmate.
```

Play an engine-vs-engine match. Every opening is played twice with
colors swapped; games past `--max-plies` are adjudicated on material
(a 300 cp lead wins) or as draws. `--time-a/--time-b` switch either
side to a clock:

```
$ python3 cli.py match --depth-a 3 --depth-b 1 --openings 4 --max-plies 100
game  1: A(d3) vs B(d1)  1/2-1/2  (adjudicated draw, 100 plies)
game  2: B(d1) vs A(d3)  0-1  (checkmate, 85 plies)
game  3: A(d3) vs B(d1)  1-0  (checkmate, 44 plies)
game  4: B(d1) vs A(d3)  1/2-1/2  (adjudicated draw, 100 plies)
game  5: A(d3) vs B(d1)  1-0  (checkmate, 85 plies)
game  6: B(d1) vs A(d3)  0-1  (checkmate, 68 plies)
game  7: A(d3) vs B(d1)  1-0  (material adjudication, 100 plies)
game  8: B(d1) vs A(d3)  0-1  (material adjudication, 100 plies)
A(d3) vs B(d1): +6 =2 -0  score 87.5%  Elo +338
```

(about two and a half minutes on an M-series Mac)

Run as a UCI engine (for chess GUIs such as Cute Chess or Arena, or match
runners): point the GUI at `python3 /path/to/cli.py uci`. Supported
commands are `uci`, `isready`, `ucinewgame`, `position startpos|fen ...
[moves ...]`, `go depth N | movetime MS | wtime/btime/winc/binc/movestogo`
and `quit`:

```
$ printf 'uci\nposition startpos moves e2e4\ngo movetime 1000\nquit\n' | python3 cli.py uci
id name bitboard-chess-engine
id author Cole Parsons
uciok
info depth 4 score cp -35 nodes 10240 time 1064 pv g8f6 e4e5 f6e4 d2d3 e4c5
bestmove g8f6
```

Perft is also available standalone: `python3 perft.py 3 --divide`.

This project has no visual/browser output; everything runs in the terminal.

## Package layout

| File | Contents |
| --- | --- |
| `board.py` | Bitboards, precomputed tables, make/unmake, attack detection |
| `moves.py` | Pseudo-legal and legal move generation for all pieces |
| `fen.py` | FEN parse + serialize |
| `perft.py` | Node counting and divide |
| `san.py` | SAN output (disambiguation, check/mate suffixes) and parsing |
| `pgn.py` | PGN export with result detection and 80-column movetext |
| `search.py` | Negamax alpha-beta, evaluation, quiescence |
| `uci.py` | UCI protocol loop and clock-based time allocation |
| `match.py` | Engine-vs-engine matches, adjudication, Elo difference |
| `cli.py` | ASCII board, `perft`, `search`, `uci` and interactive play |
| `tests/` | Perft, FEN, search and CLI tests (`unittest`) |

## License

This project is released under the MIT License — see [LICENSE](LICENSE).
