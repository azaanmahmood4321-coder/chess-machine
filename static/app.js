const board = document.getElementById("chessboard");
const newGameButton = document.getElementById("new-game");

const startingPosition = [
    ["♜", "♞", "♝", "♛", "♚", "♝", "♞", "♜"],
    ["♟", "♟", "♟", "♟", "♟", "♟", "♟", "♟"],
    ["", "", "", "", "", "", "", ""],
    ["", "", "", "", "", "", "", ""],
    ["", "", "", "", "", "", "", ""],
    ["", "", "", "", "", "", "", ""],
    ["♙", "♙", "♙", "♙", "♙", "♙", "♙", "♙"],
    ["♖", "♘", "♗", "♕", "♔", "♗", "♘", "♖"]
];

let position = [];
let selectedSquare = null;

function startNewGame() {
    position = startingPosition.map(row => [...row]);
    selectedSquare = null;
    renderBoard();
}

function renderBoard() {
    board.innerHTML = "";

    for (let row = 0; row < 8; row++) {
        for (let col = 0; col < 8; col++) {
            const square = document.createElement("div");

            square.classList.add("square");
            square.classList.add(
                (row + col) % 2 === 0 ? "light" : "dark"
            );

            if (
                selectedSquare &&
                selectedSquare.row === row &&
                selectedSquare.col === col
            ) {
                square.classList.add("selected");
            }

            square.textContent = position[row][col];

            square.addEventListener("click", () => {
                handleSquareClick(row, col);
            });

            board.appendChild(square);
        }
    }
}

function handleSquareClick(row, col) {
    const piece = position[row][col];

    if (selectedSquare) {
        const previousRow = selectedSquare.row;
        const previousCol = selectedSquare.col;

        if (previousRow === row && previousCol === col) {
            selectedSquare = null;
        } else if (piece !== "") {
            selectedSquare = { row, col };
        } else {
            selectedSquare = null;
        }
    } else if (piece !== "") {
        selectedSquare = { row, col };
    }

    renderBoard();
}

newGameButton.addEventListener("click", startNewGame);

startNewGame();
