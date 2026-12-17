"""Single-request inference replay. Python 3.10+, standard library only."""
import json
import math
import statistics
from pathlib import Path


def positive(x):
    return type(x) in (int, float) and math.isfinite(x) and x > 0


def measure(call, prompts, reps=2):
    """Adapter: call(prompt) returns completion tokens, wall seconds, finish, answer.
    This intermediate structure contains raw answers. Keep it in memory only.
    """
    if not prompts or type(reps) is not int or reps < 1:
        raise ValueError('expected prompts and positive repeat count')
    call('Say hi.')  # one excluded warm-up
    records = []
    for rep in range(reps):
        for i, prompt in enumerate(prompts):
            tokens, seconds, finish, answer = call(prompt)
            if (type(tokens) is not int or tokens <= 0 or not positive(seconds)
                    or finish not in ('stop','length') or not isinstance(answer,str)
                    or not answer.strip()):
                raise ValueError('incomplete inference result')
            records.append(dict(case=f'p{i+1}-r{rep+1}', rate=round(tokens/seconds,1),
                                finish=finish, answer=answer))
    return records


def anonymize(groups):
    """Assign equality labels separately for each case; do not export text or hashes."""
    labels, rows = {}, []
    for run, records in groups.items():
        for record in records:
            case = record['case']
            choices = labels.setdefault(case, {})
            answer = record['answer']
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError('missing answer')
            rows.append(dict(case=case, run=run, rate=record['rate'], finish=record['finish'],
                             output=choices.setdefault(answer, len(choices)+1)))
    compare(rows)
    return rows


def compare(rows):
    groups = {}
    for row in rows:
        if not isinstance(row,dict) or set(row) != {'case','run','rate','finish','output'}:
            raise ValueError('invalid schema')
        if (not positive(row['rate']) or type(row['output']) is not int or row['output'] < 1
                or row['finish'] not in ('stop','length') or row['run'] not in ('baseline','draft','repeat')
                or not isinstance(row['case'],str) or not row['case'].strip()):
            raise ValueError('invalid measurement')
        group = groups.setdefault(row['run'], {})
        if row['case'] in group:
            raise ValueError('duplicate case')
        group[row['case']] = row
    if not {'baseline','draft'} <= groups.keys():
        raise ValueError('baseline and draft required')
    base = groups['baseline']
    result = {}
    for run in ('baseline','draft','repeat'):
        if run not in groups:
            continue
        group = groups[run]
        if group.keys() != base.keys():
            raise ValueError('unpaired cases')
        median = round(statistics.median(r['rate'] for r in group.values()), 1)
        if median <= 0:
            raise ValueError('rate below reporting precision')
        reference = median if run == 'baseline' else result['baseline']['median']
        counts = dict(stop=0, length=0, mixed=0)
        diff = counts.copy()
        for case, r in group.items():
            other = base[case]
            kind = r['finish'] if r['finish'] == other['finish'] else 'mixed'
            counts[kind] += 1
            diff[kind] += int(r['output'] != other['output'])
        result[run] = dict(n=len(group), median=median, gain_pct=round(100*(median/reference-1),1),
                           pairs=counts, differences=diff,
                           faster=sum(r['rate'] > base[k]['rate'] for k,r in group.items()))
    return result


if __name__ == '__main__':
    data = json.loads(Path(__file__).with_name('measurements.json').read_text(encoding='utf8'))
    print(json.dumps(compare(data), indent=2))
