"""
Tests for the Bingo board generation service.
"""

import pytest
from games.services.board_service import (
    generate_bingo_board,
    validate_board,
    get_number_position,
)


class TestBoardGeneration:
    def test_board_has_5_rows(self):
        board = generate_bingo_board()
        assert len(board) == 5

    def test_board_has_5_columns_per_row(self):
        board = generate_bingo_board()
        for row in board:
            assert len(row) == 5

    def test_board_contains_numbers_1_to_25(self):
        board = generate_bingo_board()
        flat = sorted([cell for row in board for cell in row])
        assert flat == list(range(1, 26))

    def test_board_contains_no_duplicates(self):
        board = generate_bingo_board()
        flat = [cell for row in board for cell in row]
        assert len(flat) == len(set(flat))

    def test_multiple_boards_are_different(self):
        """Statistical test — boards should differ almost always."""
        boards = [generate_bingo_board() for _ in range(10)]
        # Check at least one pair differs
        first = boards[0]
        assert any(b != first for b in boards[1:])

    def test_validate_board_valid(self):
        board = generate_bingo_board()
        assert validate_board(board) is True

    def test_validate_board_invalid_size(self):
        assert validate_board([[1, 2, 3]]) is False

    def test_validate_board_duplicate_numbers(self):
        bad = [[1]*5 for _ in range(5)]
        assert validate_board(bad) is False

    def test_get_number_position_found(self):
        board = [[1, 2, 3, 4, 5],
                 [6, 7, 8, 9, 10],
                 [11, 12, 13, 14, 15],
                 [16, 17, 18, 19, 20],
                 [21, 22, 23, 24, 25]]
        assert get_number_position(board, 13) == (2, 2)
        assert get_number_position(board, 1) == (0, 0)
        assert get_number_position(board, 25) == (4, 4)

    def test_get_number_position_not_found(self):
        board = [[1, 2, 3, 4, 5]] * 5
        assert get_number_position(board, 99) is None
