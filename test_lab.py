import json
from pathlib import Path
import unittest
from lab import anonymize, compare, measure


def sample():
    return [dict(case=str(i), run=run, rate=rate*scale, finish='stop', output=1)
            for run,scale in [('baseline',1),('draft',2)]
            for i,rate in enumerate([1,4,20])]


class Tests(unittest.TestCase):
    def test_rate(self):
        self.assertEqual(compare(sample())['draft']['median'], 8)
        self.assertEqual(compare(sample())['draft']['gain_pct'], 100)

    def test_reordered(self):
        self.assertEqual(compare(sample()), compare(sample()[::-1]))

    def test_quality(self):
        rows=sample()
        rows[-1].update(output=2,finish='length')
        rows[-2].update(output=2)
        self.assertEqual(compare(rows)['draft']['differences'], {'stop':1,'length':0,'mixed':1})

    def test_unmatched(self):
        for rows in [[], sample()[:3], sample()[:-1], sample()+sample()[:1]]:
            with self.assertRaises(ValueError): compare(rows)

    def test_malformed(self):
        for bad in [dict(rate=0),dict(rate=True),dict(rate=float('nan')),dict(rate=float('inf')),
                    dict(output=False),dict(finish='error'),dict(case=''),dict(extra='x')]:
            rows=sample();rows[0].update(bad)
            with self.assertRaises(ValueError): compare(rows)

    def test_warmup_and_repeat(self):
        calls=[]
        def fake(prompt):
            calls.append(prompt)
            return 20,2,'stop','test reply'
        rows=measure(fake, ['one','two'], 2)
        self.assertEqual(calls[1:],['one','two','one','two'])
        self.assertEqual(len(rows),4)
        self.assertEqual(rows[0]['rate'],10)

    def test_empty_reply(self):
        with self.assertRaises(ValueError): measure(lambda p:(12,1,'stop',''),['one'],1)

class Replay(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(Path(__file__).with_name('measurements.json').read_text())

    def test_reported_rates(self):
        report = compare(self.rows)
        self.assertEqual(report['baseline']['median'], 93.5)
        for run, rate, gain in [('draft', 135.4, 44.8), ('repeat', 134.4, 43.7)]:
            r = report[run]
            self.assertEqual((r['median'], r['gain_pct'], r['faster']), (rate, gain, 12))
            self.assertEqual(r['pairs'], dict(stop=6, length=6, mixed=0))
            self.assertEqual(r['differences'], dict(stop=0, length=2, mixed=0))

    def test_same_capped_cases(self):
        def labels(run):
            return {r['case']: r['output'] for r in self.rows if r['run'] == run}
        base, draft = labels('baseline'), labels('draft')
        self.assertEqual(draft, labels('repeat'))
        self.assertEqual({k for k in base if base[k] != draft[k]}, {'p3-r1', 'p3-r2'})

    def test_labels_are_local_to_case(self):
        def records(text):
            return [dict(case=k, answer=a, rate=1, finish='stop') for k, a in zip('ab', text)]
        rows = anonymize({'baseline': records(['private A', 'private B']),
                          'draft': records(['private B', 'private B'])})
        self.assertNotIn('private', json.dumps(rows))
        self.assertEqual([r['output'] for r in rows], [1, 1, 2, 1])
