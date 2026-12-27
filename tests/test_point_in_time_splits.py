import unittest

from src.validation.point_in_time_splits import purged_splits, mature_test_rows


class PointInTimeTests(unittest.TestCase):
    def setUp(self):
        self.d = tuple(i * 1000 for i in range(80))
        self.a = tuple(t + 3000 for t in self.d)

    def split(self, d=None, a=None, **kw):
        return purged_splits(self.d if d is None else d, self.a if a is None else a,
                             train_size=10, validation_size=5, test_size=4, **kw)

    def test_purges_and_nonoverlapping_tests(self):
        folds = self.split()
        self.assertTrue(folds)
        seen = set()
        for fold in folds:
            self.assertLess(max(self.a[i] for i in fold.train), self.d[fold.validation[0]])
            self.assertLess(max(self.a[i] for i in fold.validation), self.d[fold.test[0]])
            self.assertFalse(seen.intersection(fold.test))
            seen.update(fold.test)
            self.assertEqual(len(fold.train), 10)

    def test_immature_and_late_labels(self):
        a = list(self.a)
        a[4] = None
        a[5] = 200000
        folds = self.split(a=a)
        self.assertTrue(folds)
        self.assertTrue(all(not {4, 5}.intersection(f.train + f.validation) for f in folds))

    def test_equal_time_is_purged(self):
        f = self.split()[0]
        self.assertNotIn(f.validation[0] - 3, f.train)
        self.assertNotIn(f.test[0] - 3, f.validation)

    def test_expanding(self):
        folds = self.split(expanding=True)
        self.assertGreater(len(folds[-1].train), len(folds[0].train))

    def test_mature_scoring(self):
        f = self.split()[0]
        as_of = self.a[f.test[1]]
        self.assertEqual(mature_test_rows(f, self.a, as_of), (f.test[0],))

    def test_no_eligible_folds(self):
        self.assertEqual(self.split(a=[None] * len(self.d)), ())

    def test_invalid_inputs(self):
        for d, a in [(self.d[:-1], self.a), ((0, 0), (0, 0)), ((0, 1), (0, -1)),
                     ((0, 1), (0, float("nan"))), ((0, 1), (0, True))]:
            with self.subTest(d=d[:3], a=a[:3]):
                with self.assertRaises(ValueError):
                    self.split(d=d, a=a)

    def test_future_availability_change_does_not_change_prior_fold(self):
        f = self.split()[0]
        a = list(self.a)
        for i in range(f.test[0], len(a)):
            a[i] = None
        self.assertEqual(self.split(a=a)[0], f)
