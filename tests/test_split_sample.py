import unittest

from tools.split_sample import split


class SampleTest(unittest.TestCase):
    def test_partition(self):
        rows = [["1", f"https://github.com/example/repo{i}", f"{i:040x}", "MIT", "SDL"]
                for i in range(60)]
        development, reserve = split(rows)
        self.assertEqual((len(development), len(reserve)), (45, 15))
        self.assertCountEqual(development + reserve, rows)
        with self.assertRaises(ValueError):
            split(rows[:-1] + rows[:1])
