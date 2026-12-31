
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
            const name = "abcdefgh"[col] + (8 - row);

            square.className =
                "square " + ((row + col) % 2 === 0 ? "light" : "dark");

            const piece = position[row][col];

            if (piece) {
                square.textContent = symbols[piece.color + piece.type];
            }

            if (selectedSquare === name) {
                square.classList.add("selected");
            }

            if (legalMoves.some(move => move.to === name)) {
                square.classList.add("legal-move");
            }

            square.addEventListener("click", () => handleClick(name));
            board.appendChild(square);
        }
    }

    updateStatus();
}

function handleClick(square) {
    if (selectedSquare) {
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
    }

    const piece = game.get(square);

    if (piece && piece.color === game.turn()) {
        selectedSquare = square;
        legalMoves = game.moves({ square, verbose: true });
    } else {
        selectedSquare = null;
        legalMoves = [];
    }

    renderBoard();
}

function updateStatus() {
    if (game.in_checkmate()) {
        statusText.textContent = "Checkmate!";
    } else if (game.in_draw()) {
        statusText.textContent = "Draw!";
    } else if (game.in_check()) {
        statusText.textContent = "Check!";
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
startNewGame();
