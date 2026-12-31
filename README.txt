CHESS MACHINE - COMPLETE WEB STARTER

This ZIP contains a browser-based rebuild of Chess Machine, plus your original main.py preserved as a reference. It includes:
- Responsive dashboard and navigation
- Local two-player chess with legal moves, move list, undo, board flip and resignation
- Built-in sample tactical puzzles
- Analysis board with FEN loading and move exploration
- Registration/login with hashed passwords
- SQLite-backed stats and board theme settings

RUN LOCALLY (Python 3.10+):
1. Extract this ZIP.
2. Open a terminal in the extracted folder.
3. Run: pip install -r requirements.txt
4. Run: python app.py
5. Open http://127.0.0.1:5000

RENDER:
Build command: pip install -r requirements.txt
Start command: gunicorn app:app
Set environment variable SECRET_KEY to a long random secret.
For persistent accounts/stats on Render, attach a persistent disk and set DATABASE_PATH to a file on that disk, e.g. /var/data/chess_machine.db.

IMPORTANT LIMITATIONS:
- The original Pygame main.py is preserved but is not directly executable as a web app.
- This web rebuild currently includes sample puzzles, not the full Lichess CSV puzzle database.
- Stockfish engine integration is not yet included; the Analysis Board currently supports legal move exploration and FEN loading.
- Keep main.py; do not overwrite it.
