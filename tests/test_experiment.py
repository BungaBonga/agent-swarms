"""Проверка без сетевых запросов и внешних тестовых фреймворков."""

import csv
import math
import statistics
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import experiment as ex


def scalar(raw, masked, schedules):
    """Эталон по отдельным агентам, не использующий плоских индексов симулятора."""
    answer = []
    for method in ex.METHODS:
        initial = list(map(int, masked if method == 'mask' else raw))
        votes = initial.copy()
        totals = initial.copy()
        for t, indexes in enumerate(schedules):
            ring = list(schedules[0] if method == 'static' else indexes)
            previous = votes.copy()
            for pos, node in enumerate(ring):
                a, b = ring[pos-1], ring[(pos+1) % ex.N]
                if method in ('pool','mask') and t < ex.POOL:
                    totals[node] += initial[a] + initial[b]
                    if t == ex.POOL-1:
                        votes[node] = int(totals[node] > ex.POOL)
                else:
                    votes[node] = int(previous[node]+previous[a]+previous[b] >= 2)
        answer.append(votes)
    return np.asarray(answer)


class SwarmTest(unittest.TestCase):
    def test_independent_reference(self):
        rng = np.random.default_rng(50)
        _, raw, masked = ex.signals(rng, 4)
        ids = np.arange(4*ex.N).reshape(4, ex.N)
        schedule = [rng.permuted(ids, axis=1) for _ in range(ex.ROUNDS)]
        actual = ex.play(raw, masked, schedule)
        for a in range(len(ex.ALPHAS)):
            for i in range(4):
                ref = scalar(raw[a,i], masked[a,i], [v[i] % ex.N for v in schedule])
                np.testing.assert_array_equal(actual[:,a,i], ref)

    def test_zero_one_and_complement(self):
        r = np.random.default_rng(12)
        common, raw, masked = ex.signals(r, 10)
        np.testing.assert_array_equal(raw[0], masked[0])
        self.assertTrue(np.all(raw[-1] == common[:,None]))
        ids = np.arange(10*ex.N).reshape(10, ex.N)
        schedule = [r.permuted(ids,axis=1) for _ in range(ex.ROUNDS)]
        bits = ex.play(raw, masked, schedule)
        np.testing.assert_array_equal(ex.play(1-raw, 1-masked, schedule), 1-bits)
        self.assertTrue(np.all(bits[:3, -1] == common[:,None]))
        np.testing.assert_array_equal(bits[2, 0], bits[3, 0])

    def test_ring_neighbours_and_budget(self):
        rng = np.random.default_rng(901)
        ids = np.arange(8*ex.N).reshape(8,ex.N)
        left,right = ex.neighbours(rng.permuted(ids,axis=1))
        self.assertTrue(np.all(left!=right))
        self.assertTrue(np.all(left!=ids.ravel()))
        np.testing.assert_array_equal(left[right], ids.ravel())
        np.testing.assert_array_equal(right // ex.N, ids.ravel() // ex.N)
        self.assertEqual(ex.N*ex.ROUNDS*2,1632)

    def test_pair_estimate_and_analytic_control(self):
        d = [1,-1,0,1,0,-1,1,1]
        plus, minus = d.count(1), d.count(-1)
        mean = 100 * statistics.mean(d)
        width = 100 * ex.Z * statistics.stdev(d)/math.sqrt(len(d))
        np.testing.assert_allclose(ex.paired(plus, minus, len(d)), [mean, mean-width, mean+width])
        self.assertAlmostEqual(ex.majority_reference(1),60)
        self.assertAlmostEqual(ex.majority_reference(0),92.64708,places=5)
        self.assertAlmostEqual(ex.wilson(0,30)[1],0)
        self.assertAlmostEqual(ex.wilson(30,30)[2],100)

    def test_reproducible_and_disjoint(self):
        first, second = ex.simulate(773, 0, 12), ex.simulate(773, 0, 12)
        other = ex.simulate(773, 1, 12)
        for x,y in zip(first,second):
            np.testing.assert_array_equal(x, y)
        self.assertFalse(np.array_equal(first[1], other[1]))

    def test_summaries_from_raw_counts(self):
        with tempfile.TemporaryDirectory(dir=ex.ROOT/'results') as tmp:
            root = Path(tmp)
            ex.summarize(root, 773, 2)
            def load(name):
                with (root/name).open(encoding='utf-8') as stream:
                    return list(csv.DictReader(stream))
            by_key = {}
            for r in load('summary.csv'):
                self.assertEqual(sum(int(r[k]) for k in 'RWU'), int(r['n']))
                by_key[r['alpha'],r['protocol'],r['group']] = r
            for r in load('paired.csv'):
                votes = lambda method: int(by_key[r['alpha'],r[method],'all'][r['outcome']])
                self.assertEqual(votes('new') - votes('base'), int(r['plus']) - int(r['minus']))
            for r in load('batches.csv'):
                self.assertEqual(sum(int(r[k]) for k in r if k.startswith('B')), ex.BATCH_SIZE)


if __name__ == '__main__':
    unittest.main()
