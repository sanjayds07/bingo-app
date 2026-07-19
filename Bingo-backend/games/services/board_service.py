"""
Board Generation Service.

Generates unique randomized 5×5 Bingo boards for each player.
Uses Python's secrets module for cryptographically-secure shuffling.
"""

import secrets
from typing import List


def generate_bingo_board() -> List[List[int]]:
    """
    Generate a unique randomized 5×5 Bingo board with numbers 1–25.

    Each number appears exactly once.
    Uses Fisher-Yates shuffle via secrets.SystemRandom for secure randomization.

    Returns:
        List[List[int]]: 5×5 matrix e.g.
        [
            [4, 19, 8, 23, 12],
            [15, 1, 21, 7, 10],
            [25, 13, 3, 18, 6],
            [9, 22, 16, 5, 24],
            [17, 11, 2, 20, 14]
        ]
    """
    numbers = list(range(1, 26))  # 1 to 25 inclusive

    # Fisher-Yates shuffle using cryptographically secure RNG
    rng = secrets.SystemRandom()
    for i in range(len(numbers) - 1, 0, -1):
        j = rng.randint(0, i)
        numbers[i], numbers[j] = numbers[j], numbers[i]

    # Convert flat list to 5×5 matrix
    board = []
    for row in range(5):
        board.append(numbers[row * 5: row * 5 + 5])

    return board


def validate_board(board: List[List[int]]) -> bool:
    """
    Validate that a board contains exactly the numbers 1–25, each exactly once.

    Args:
        board: 5×5 matrix

    Returns:
        bool: True if valid
    """
    if len(board) != 5:
        return False
    if any(len(row) != 5 for row in board):
        return False

    flat = [cell for row in board for cell in row]
    return sorted(flat) == list(range(1, 26))


def get_number_position(board: List[List[int]], number: int):
    """
    Find the (row, col) position of a number on the board.

    Returns:
        tuple: (row_index, col_index) or None if not found
    """
    for r, row in enumerate(board):
        for c, cell in enumerate(row):
            if cell == number:
                return (r, c)
    return None
