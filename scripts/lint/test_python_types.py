"""The mypy baseline blocks what is new, forgets what is fixed and never grows."""

import unittest
from collections import Counter

import python_types

OLD = ("preview.py", 'Item "None" has no attribute "x"')


def output(*errors: tuple[str, str], line: int = 1) -> list[tuple[str, str, str]]:
    return python_types.errors("\n".join(f"src/trazo/{file}:{line}: error: {message}" for file, message in errors))


class BaselineTests(unittest.TestCase):
    def test_a_known_error_passes_wherever_it_moves_in_its_file(self) -> None:
        self.assertEqual(python_types.compare(output(OLD, line=90), Counter([OLD]), set()), ([], Counter()))

    def test_an_error_is_new_with_another_message_file_or_count(self) -> None:
        for new in ((OLD[0], "Another"), ("table.py", OLD[1]), OLD):
            with self.subTest(new=new):
                blocking, _ = python_types.compare(output(OLD, new), Counter([OLD]), set())
                self.assertTrue(blocking)

    def test_no_error_is_known_in_a_strict_module(self) -> None:
        blocking, _ = python_types.compare(output(OLD), Counter([OLD]), {OLD[0]})
        self.assertEqual(len(blocking), 1)

    def test_a_fixed_error_leaves_the_baseline_and_a_new_one_never_enters(self) -> None:
        _, gone = python_types.compare(output(("table.py", "New")), Counter([OLD, OLD]), set())
        self.assertEqual(python_types.shrunk(Counter([OLD, OLD]), gone), {})

    def test_mypy_output_is_read(self) -> None:
        read = python_types.errors("src/trazo/a.py:3:5: error: Bad (see line 7)  [x]\nsrc/trazo/a.py:3: note: Hint\nFound 1 error")
        self.assertEqual([(file, message) for file, message, _ in read], [("a.py", "Bad (see line N)  [x]")])

    def test_the_strict_modules_of_the_package_exist(self) -> None:
        self.assertGreater(len(python_types.strict_modules()), 5)


if __name__ == "__main__":
    unittest.main()
