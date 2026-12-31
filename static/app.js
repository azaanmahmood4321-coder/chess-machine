
const board = document.getElementById("chessboard");
const newGameButton = document.getElementById("new-game");
const statusText = document.getElementById("game-status");

const game = new Chess();

let selectedSquare = null;
let legalMoves = [];

const symbols = {
    wk: "♔", wq: "♕", wr: "♖",
    wb: "♗", wn: "♘", wp: "♙",
    bk: "♚", bq: "♛", br: "♜",
    bb: "♝", bn: "♞", bp: "♟"
};

function renderBoard() {
    board.innerHTML = "";

    const position = game.board();

    for (let row = 0; row < 8; row++) {
        for (let col = 0; col < 8; col++) {
            const square = document.createElement("div");
            const squareName =
                "abcdefgh"[col] + (8 - row);

            square.classList.add("square");
            square.classList.add(
                (row + col) % 2 === 0 ? "light" : "dark"
            );

            const piece = position[row][col];

            if (piece) {
                const key = piece.color + piece.type;
                square.textContent = symbols[key];
            }

            if (selectedSquare === squareName) {
                square.classList.add("selected");
            }

            if (legalMoves.some(move => move.to === squareName)) {
                square.classList.add("legal-move");
            }

            square.addEventListener("click", () => {
                handleSquareClick(squareName);
            });

            board.appendChild(square);
        }
    }

    updateStatus();
}

function handleSquareClick(square) {
    if (selectedSquare) {
        try {
            const move = game.move({
                from: selectedSquare,
                to: square,
                promotion: "q"
            });

            if (move) {
                selectedSquare = null;
                legalMoves = [];
                renderBoard();
                return;
            }
        } catch (error) {
            // Invalid move: allow selecting another piece.
        }
    }

    const piece = game.get(square);

    if (piece && piece.color === game.turn()) {
        selectedSquare = square;
        legalMoves = game.moves({
            square: square,
            verbose: true
        });
    } else {
        selectedSquare = null;
        legalMoves = [];
    }

    renderBoard();
}

function updateStatus() {
    if (game.isCheckmate()) {
        statusText.textContent =
            "Checkmate! " +
            (game.turn() === "w" ? "Black" : "White") +
            " wins!";
    } else if (game.isDraw()) {
        statusText.textContent = "Draw!";
    } else if (game.isCheck()) {
        statusText.textContent =
            (game.turn() === "w" ? "White" : "Black") +
            " is in check!";
    } else {
        statusText.textContent =
            game.turn() === "w" ? "White to move" : "Black to move";
    }
}

function startNewGame() {
    game.reset();
    selectedSquare = null;
    legalMoves = [];
    renderBoard();
}

newGameButton.addEventListener("click", startNewGame);

renderBoard();
