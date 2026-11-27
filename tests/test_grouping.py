import random
import unittest

from core.grouping import (
    HIGH,
    LOW,
    MEDIUM,
    NONE,
    generate_groups,
    group_count,
    group_sizes,
    pair_penalties,
    move_student,
    swap_students,
    violations,
)


def levels_18():
    levels = {}
    for number in range(1, 19):
        if number <= 5:
            levels[number] = HIGH
        elif number <= 9:
            levels[number] = LOW
        elif number <= 14:
            levels[number] = MEDIUM
        else:
            levels[number] = NONE
    return levels


def too_many_low_levels():
    """12 estudiantes en 4 grupos de 3, con 5 de nivel bajo."""
    levels = {n: LOW for n in range(1, 6)}
    levels.update({n: HIGH for n in range(6, 12)})
    levels[12] = NONE
    return levels


def arrangement_key(groups):
    return frozenset(frozenset(group) for group in groups)


class GroupSizeTests(unittest.TestCase):
    def test_group_count_examples(self):
        examples = [
            (17, 3, 6), (17, 2, 8), (17, 4, 4), (18, 3, 6), (9, 2, 4),
            (2, 3, 1), (1, 3, 1), (12, 3, 4), (10, 3, 3), (5, 2, 2),
        ]
        for students, size, expected in examples:
            self.assertEqual(group_count(students, size), expected, (students, size))

    def test_sizes_are_balanced(self):
        for students in range(1, 31):
            for size in range(1, 9):
                sizes = group_sizes(students, group_count(students, size))
                self.assertEqual(sum(sizes), students)
                self.assertLessEqual(max(sizes) - min(sizes), 1)
                self.assertGreaterEqual(min(sizes), 1)


class RulesTests(unittest.TestCase):
    def assert_valid(self, groups, levels):
        self.assertEqual(sorted(sum(groups, [])), sorted(levels))
        sizes = [len(group) for group in groups]
        self.assertLessEqual(max(sizes) - min(sizes), 1)
        self.assertEqual(violations(groups, levels), [])

    def test_valid_arrangements_for_a_full_class(self):
        levels = levels_18()
        for seed in range(40):
            result = generate_groups(levels, 3, rng=random.Random(seed), tries=100)
            self.assertTrue(result.ok)
            self.assertEqual(len(result.groups), 6)
            self.assert_valid(result.groups, levels)

    def test_tight_case_puts_one_low_and_one_high_in_every_group(self):
        levels = {n: HIGH for n in range(1, 5)}
        levels.update({n: LOW for n in range(5, 9)})
        levels.update({n: MEDIUM for n in range(9, 13)})
        for seed in range(30):
            result = generate_groups(levels, 3, rng=random.Random(seed), tries=100)
            self.assertTrue(result.ok)
            for group in result.groups:
                self.assertEqual(sum(levels[m] == LOW for m in group), 1)
                self.assertEqual(sum(levels[m] == HIGH for m in group), 1)

    def test_too_many_low_students_is_explained(self):
        result = generate_groups(too_many_low_levels(), 3, rng=random.Random(1))
        self.assertFalse(result.ok)
        self.assertEqual(result.groups, [])
        problem = result.problems[0]
        self.assertEqual(problem.code, "too_many_low")
        self.assertEqual(problem.suggested_groups, 5)

    def test_not_enough_high_students_is_explained(self):
        levels = {n: LOW for n in range(1, 4)}
        levels.update({n: HIGH for n in range(4, 6)})
        levels.update({n: MEDIUM for n in range(6, 13)})
        result = generate_groups(levels, 3, rng=random.Random(1))
        self.assertFalse(result.ok)
        self.assertIn("not_enough_high", [p.code for p in result.problems])

    def test_groups_too_small_is_explained(self):
        levels = {1: LOW, 2: HIGH, 3: NONE, 4: NONE, 5: NONE, 6: NONE}
        result = generate_groups(levels, 1, rng=random.Random(1))
        problem = result.problems[0]
        self.assertEqual(problem.code, "groups_too_small")
        self.assertEqual(problem.suggested_groups, 5)

    def test_rules_can_be_ignored_on_request(self):
        result = generate_groups(
            too_many_low_levels(), 3, rng=random.Random(1),
            enforce_rules=False, tries=50,
        )
        self.assertTrue(result.ok)
        self.assertEqual(len(result.groups), 4)
        self.assertEqual(sorted(sum(result.groups, [])), list(range(1, 13)))

    def test_medium_and_unclassified_are_neutral(self):
        levels = {n: MEDIUM if n % 2 else NONE for n in range(1, 8)}
        result = generate_groups(levels, 3, rng=random.Random(3), tries=50)
        self.assertTrue(result.ok)
        self.assertEqual(sorted(len(group) for group in result.groups), [3, 4])

    def test_violations_are_detected(self):
        levels = {1: LOW, 2: LOW, 3: HIGH, 4: NONE, 5: LOW, 6: NONE}
        found = violations([[1, 2], [3, 4], [5, 6]], levels)
        self.assertEqual(
            found,
            [(0, "two_low"), (0, "low_without_high"), (2, "low_without_high")],
        )

class ExplicitGroupCountTests(unittest.TestCase):
    def test_a_fixed_number_of_groups_can_solve_a_problem(self):
        levels = too_many_low_levels()  # 5 de nivel bajo: con 4 grupos no se puede
        result = generate_groups(
            levels, 3, group_total=5, rng=random.Random(1), tries=100
        )
        self.assertTrue(result.ok)
        self.assertEqual(sorted(len(group) for group in result.groups), [2, 2, 2, 3, 3])
        self.assertEqual(violations(result.groups, levels), [])

    def test_group_total_must_fit_the_students(self):
        with self.assertRaises(ValueError):
            generate_groups(too_many_low_levels(), 3, group_total=13)

class HistoryTests(unittest.TestCase):
    def test_pair_penalties_weigh_recent_classes_more(self):
        history = [[[1, 2], [3, 4]], [[1, 2], [3, 5]]]  # del más antiguo al reciente
        penalties = pair_penalties(history)
        self.assertAlmostEqual(penalties[frozenset((1, 2))], 1.8)
        self.assertAlmostEqual(penalties[frozenset((3, 4))], 0.8)
        self.assertAlmostEqual(penalties[frozenset((3, 5))], 1.0)

    def test_pairs_from_history_are_avoided(self):
        levels = {n: NONE for n in range(1, 7)}
        history = [[[1, 2], [3, 4], [5, 6]]] * 3
        forbidden = {frozenset((1, 2)), frozenset((3, 4)), frozenset((5, 6))}
        for seed in range(30):
            result = generate_groups(
                levels, 2, history=history, rng=random.Random(seed), tries=200
            )
            for group in result.groups:
                self.assertNotIn(frozenset(group), forbidden)

    def test_an_identical_arrangement_is_avoided(self):
        levels = {n: NONE for n in range(1, 7)}
        previous = [[1, 2], [3, 4], [5, 6]]
        for seed in range(30):
            result = generate_groups(
                levels, 2, avoid=[previous], rng=random.Random(seed), tries=200
            )
            self.assertNotEqual(arrangement_key(result.groups), arrangement_key(previous))

    def test_without_history_the_result_is_random(self):
        levels = {n: NONE for n in range(1, 13)}
        seen = {
            arrangement_key(
                generate_groups(levels, 3, rng=random.Random(seed), tries=50).groups
            )
            for seed in range(30)
        }
        self.assertGreaterEqual(len(seen), 5)

    def test_the_same_seed_gives_the_same_result(self):
        levels = levels_18()
        first = generate_groups(levels, 3, rng=random.Random(7), tries=100)
        second = generate_groups(levels, 3, rng=random.Random(7), tries=100)
        self.assertEqual(first.groups, second.groups)

class ManualEditTests(unittest.TestCase):
    GROUPS = [[1, 2, 3], [4, 5, 6], [7, 8]]

    def test_move_student_changes_only_that_student(self):
        result = move_student(self.GROUPS, 2, 2)
        self.assertEqual(result, [[1, 3], [4, 5, 6], [2, 7, 8]])

    def test_edits_do_not_modify_the_original(self):
        original = [list(group) for group in self.GROUPS]
        move_student(self.GROUPS, 2, 2)
        swap_students(self.GROUPS, 1, 4)
        self.assertEqual(self.GROUPS, original)

    def test_a_group_cannot_be_left_empty(self):
        with self.assertRaises(ValueError):
            move_student([[1], [2, 3]], 1, 1)

    def test_move_rejects_unknown_student_or_group(self):
        with self.assertRaises(ValueError):
            move_student(self.GROUPS, 99, 0)
        with self.assertRaises(ValueError):
            move_student(self.GROUPS, 1, 5)
        with self.assertRaises(ValueError):
            move_student(self.GROUPS, 1, -1)

    def test_moving_to_the_same_group_changes_nothing(self):
        self.assertEqual(move_student(self.GROUPS, 1, 0), self.GROUPS)

    def test_swap_keeps_group_sizes(self):
        result = swap_students(self.GROUPS, 1, 7)
        self.assertEqual(result, [[2, 3, 7], [4, 5, 6], [1, 8]])
        self.assertEqual([len(group) for group in result], [3, 3, 2])

    def test_swap_inside_the_same_group_changes_nothing(self):
        self.assertEqual(swap_students(self.GROUPS, 1, 2), self.GROUPS)

    def test_swap_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            swap_students(self.GROUPS, 1, 1)
        with self.assertRaises(ValueError):
            swap_students(self.GROUPS, 1, 99)

    def test_a_manual_move_can_break_a_rule_and_violations_report_it(self):
        levels = {1: HIGH, 2: LOW, 3: NONE, 4: LOW, 5: HIGH, 6: NONE, 7: MEDIUM, 8: NONE}
        groups = [[1, 2, 3], [4, 5, 6], [7, 8]]
        self.assertEqual(violations(groups, levels), [])
        moved = move_student(groups, 4, 0)  # un estudiante de nivel bajo al equipo 0
        self.assertEqual(violations(moved, levels), [(0, "two_low")])

class InputTests(unittest.TestCase):
    def test_unknown_level_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_groups({1: "genio"}, 2)

    def test_bad_group_size_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_groups({1: NONE}, 0)

    def test_no_students_is_reported(self):
        result = generate_groups({}, 3)
        self.assertFalse(result.ok)
        self.assertEqual(result.problems[0].code, "no_students")


if __name__ == "__main__":
    unittest.main()