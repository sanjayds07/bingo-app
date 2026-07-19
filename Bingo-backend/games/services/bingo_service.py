"""
Bingo Line Detection and Progress Service.

Determines which lines are completed on a player's board,
calculates BINGO progress, and detects winners.

Line identifiers (stable, used for storage and deduplication):
    ROW_0 … ROW_4
    COL_0 … COL_4
    DIAG_MAIN   (top-left → bottom-right)
    DIAG_ANTI   (top-right → bottom-left)

Total valid lines: 12
"""

from typing import List, Set


# ── Constants ──────────────────────────────────────────────────────────────────

BINGO_LETTERS = ['B', 'I', 'N', 'G', 'O']

ALL_LINE_IDS = [
    'ROW_0', 'ROW_1', 'ROW_2', 'ROW_3', 'ROW_4',
    'COL_0', 'COL_1', 'COL_2', 'COL_3', 'COL_4',
    'DIAG_MAIN', 'DIAG_ANTI',
]


# ── Core Logic ─────────────────────────────────────────────────────────────────

def get_completed_lines(board: List[List[int]], marked_numbers: List[int]) -> List[str]:
    """
    Calculate ALL currently completed lines on the board.

    Args:
        board:          5×5 matrix of numbers
        marked_numbers: list of numbers that have been called

    Returns:
        List of completed line identifiers (e.g. ['ROW_0', 'DIAG_MAIN'])
    """
    marked_set: Set[int] = set(marked_numbers)
    completed: List[str] = []

    # ── Rows ──────────────────────────────────────────────────────────────────
    for r in range(5):
        if all(board[r][c] in marked_set for c in range(5)):
            completed.append(f'ROW_{r}')

    # ── Columns ───────────────────────────────────────────────────────────────
    for c in range(5):
        if all(board[r][c] in marked_set for r in range(5)):
            completed.append(f'COL_{c}')

    # ── Main Diagonal (↘) ────────────────────────────────────────────────────
    if all(board[i][i] in marked_set for i in range(5)):
        completed.append('DIAG_MAIN')

    # ── Anti Diagonal (↙) ────────────────────────────────────────────────────
    if all(board[i][4 - i] in marked_set for i in range(5)):
        completed.append('DIAG_ANTI')

    return completed


def get_new_lines(
    board: List[List[int]],
    marked_numbers: List[int],
    previously_completed: List[str],
) -> List[str]:
    """
    Returns only the lines that are newly completed (not seen before).

    Args:
        board:                5×5 matrix
        marked_numbers:       all marked numbers including the new one
        previously_completed: line IDs already counted for this player

    Returns:
        List of newly completed line identifiers
    """
    all_completed = set(get_completed_lines(board, marked_numbers))
    previous_set = set(previously_completed)
    return list(all_completed - previous_set)


def calculate_bingo_progress(completed_lines_count: int) -> str:
    """
    Calculate BINGO progress string based on completed line count.

    0 → ""
    1 → "B"
    2 → "BI"
    3 → "BIN"
    4 → "BING"
    5+ → "BINGO"

    Args:
        completed_lines_count: Number of unique completed lines

    Returns:
        Progress string
    """
    count = min(completed_lines_count, 5)
    return ''.join(BINGO_LETTERS[:count])


def has_bingo(completed_lines_count: int) -> bool:
    """Return True if player has completed 5+ unique lines."""
    return completed_lines_count >= 5
