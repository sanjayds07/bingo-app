"""
Tests for the Bingo line detection and BINGO progress service.
"""

import pytest
from games.services.bingo_service import (
    get_completed_lines,
    get_new_lines,
    calculate_bingo_progress,
    has_bingo,
    ALL_LINE_IDS,
)

# Fixed test board for deterministic testing
TEST_BOARD = [
    [1,  2,  3,  4,  5],
    [6,  7,  8,  9,  10],
    [11, 12, 13, 14, 15],
    [16, 17, 18, 19, 20],
    [21, 22, 23, 24, 25],
]


class TestLineDetection:
    def test_no_completed_lines_empty_marks(self):
        result = get_completed_lines(TEST_BOARD, [])
        assert result == []

    def test_horizontal_row_0(self):
        marked = [1, 2, 3, 4, 5]
        result = get_completed_lines(TEST_BOARD, marked)
        assert 'ROW_0' in result

    def test_horizontal_row_4(self):
        marked = [21, 22, 23, 24, 25]
        result = get_completed_lines(TEST_BOARD, marked)
        assert 'ROW_4' in result

    def test_vertical_column_0(self):
        marked = [1, 6, 11, 16, 21]
        result = get_completed_lines(TEST_BOARD, marked)
        assert 'COL_0' in result

    def test_vertical_column_4(self):
        marked = [5, 10, 15, 20, 25]
        result = get_completed_lines(TEST_BOARD, marked)
        assert 'COL_4' in result

    def test_main_diagonal(self):
        # Board positions [0][0],[1][1],[2][2],[3][3],[4][4] = 1,7,13,19,25
        marked = [1, 7, 13, 19, 25]
        result = get_completed_lines(TEST_BOARD, marked)
        assert 'DIAG_MAIN' in result

    def test_anti_diagonal(self):
        # Board positions [0][4],[1][3],[2][2],[3][1],[4][0] = 5,9,13,17,21
        marked = [5, 9, 13, 17, 21]
        result = get_completed_lines(TEST_BOARD, marked)
        assert 'DIAG_ANTI' in result

    def test_multiple_lines_simultaneously(self):
        """When all 25 numbers marked, all 12 lines should complete."""
        marked = list(range(1, 26))
        result = get_completed_lines(TEST_BOARD, marked)
        assert len(result) == 12
        assert set(result) == set(ALL_LINE_IDS)

    def test_partial_row_not_counted(self):
        marked = [1, 2, 3, 4]  # Missing 5
        result = get_completed_lines(TEST_BOARD, marked)
        assert 'ROW_0' not in result

    def test_row_and_column_simultaneously(self):
        """Row 0 + Column 0 complete at same time."""
        marked = [1, 2, 3, 4, 5, 6, 11, 16, 21]  # Row 0 + Col 0 (1 already counted)
        result = get_completed_lines(TEST_BOARD, marked)
        assert 'ROW_0' in result
        assert 'COL_0' in result


class TestNewLines:
    def test_new_lines_with_no_previous(self):
        marked = [1, 2, 3, 4, 5]
        new = get_new_lines(TEST_BOARD, marked, [])
        assert 'ROW_0' in new

    def test_no_new_lines_when_already_counted(self):
        marked = [1, 2, 3, 4, 5]
        new = get_new_lines(TEST_BOARD, marked, ['ROW_0'])
        assert 'ROW_0' not in new

    def test_only_newly_completed_returned(self):
        # Row 0 was already counted; Row 1 is new
        marked = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        new = get_new_lines(TEST_BOARD, marked, ['ROW_0'])
        assert 'ROW_0' not in new
        assert 'ROW_1' in new


class TestBingoProgress:
    def test_zero_lines(self):
        assert calculate_bingo_progress(0) == ''

    def test_one_line(self):
        assert calculate_bingo_progress(1) == 'B'

    def test_two_lines(self):
        assert calculate_bingo_progress(2) == 'BI'

    def test_three_lines(self):
        assert calculate_bingo_progress(3) == 'BIN'

    def test_four_lines(self):
        assert calculate_bingo_progress(4) == 'BING'

    def test_five_lines(self):
        assert calculate_bingo_progress(5) == 'BINGO'

    def test_more_than_five_caps_at_bingo(self):
        assert calculate_bingo_progress(12) == 'BINGO'

    def test_has_bingo_true(self):
        assert has_bingo(5) is True
        assert has_bingo(6) is True
        assert has_bingo(12) is True

    def test_has_bingo_false(self):
        assert has_bingo(0) is False
        assert has_bingo(4) is False
