# ChessMate

Point it at a Chess.com username and it fetches your latest game, runs Stockfish over
every move, and tells you where you actually lost the game — with the board drawn at the
exact position you got it wrong, your move in red and the engine's move in green.

Streamlit app, Portuguese UI.

## What it looks at

**The advantage curve.** Every half-move is evaluated and plotted from White's point of
view. The Y axis is clamped to ±10 pawns on purpose: a forced mate scores in the
thousands, and without the clamp that single spike flattens the rest of the game into a
flat line — which is precisely the part you need to read.

**Blunders.** A move is flagged when the evaluation drops 180 centipawns or more *from
your side* — opponent mistakes are not your lesson. Each one gets a board diagram, the
move you played, the move Stockfish wanted, and how much it cost you. Moves that hand
over a forced mate are called out separately.

If nothing gets flagged, you get confetti.

## Running it

You need [Stockfish](https://stockfishchess.org/download/) installed. Either leave the
binary somewhere on your `PATH`, or point `STOCKFISH_PATH` at it:

```bash
pip install -r requirements.txt
export STOCKFISH_PATH=/path/to/stockfish   # Windows: set STOCKFISH_PATH=C:\path\to\stockfish.exe
streamlit run src/app.py
```

Type a Chess.com username in the sidebar and hit **Analisar Última Partida**.

## Known limits

- Reads only the **current month's** archive from the Chess.com public API. No games this
  month, no analysis.
- 0.1s of engine time per position. Fast, and good enough to catch a hung queen — not
  good enough to argue about a quiet positional move.
- Long games take a while: two engine calls per half-move, run one at a time.
