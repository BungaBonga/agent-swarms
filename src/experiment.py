"""Парный эксперимент с бинарными агентами. Запуск из корня: python src/experiment.py."""

import argparse
import csv
import math
import statistics
from pathlib import Path

import numpy as np

N, ROUNDS, POOL, P = 51, 16, 4, 0.60
ALPHAS = (0., .25, .5, .75, 1.)
METHODS = ('static', 'shuffle', 'pool', 'mask')
PAIRS = (('shuffle', 'static'), ('pool', 'shuffle'),
         ('mask', 'pool'), ('mask', 'shuffle'))
OUTCOMES = ('R', 'W', 'U')  # значение индекса кодирует исход
ROOT = Path(__file__).resolve().parents[1]
BATCH_SIZE = 1000
Z = statistics.NormalDist().inv_cdf(.975)


def signals(rng, size):
    """Шкала α вложенная внутри испытания, частные биты общие между протоколами."""
    common = rng.random(size) < P
    private = rng.random((size, N)) < P
    threshold = rng.random((size, N))
    coins = rng.random((size, N)) < .5
    shared = threshold[None, :, :] < np.asarray(ALPHAS)[:, None, None]
    raw = np.where(shared, common[None, :, None], private)
    masked = np.where(shared, coins, private)
    return common, raw.astype('int8'), masked.astype('int8')


def neighbours(order):
    """Позиции соседей по исходным ID. Каждое испытание занимает собственную строку."""
    left = np.empty(order.size, dtype=np.intp)
    right = np.empty_like(left)
    left[order] = np.roll(order, 1, axis=1)
    right[order] = np.roll(order, -1, axis=1)
    return left, right


def exchange(votes, contacts):
    """Полученные биты суммируются до обновления любого состояния."""
    left, right = contacts
    return np.take(votes, left, axis=-1) + np.take(votes, right, axis=-1)


def play(raw, masked, schedule):
    """Возвращает биты протоколов с осями (метод, α, испытание, агент)."""
    a, size, n = raw.shape
    assert n == N and masked.shape == raw.shape
    # Последняя ось содержит по n последовательных адресов на каждое испытание.
    flat = raw.reshape(a, size*n)
    fixed = flat.copy()
    states = np.stack((flat, flat, masked.reshape(a, size*n)))
    scores = states[1:].copy()  # собственный исходный голос учитывается один раз
    for t, order in enumerate(schedule, start=1):
        dynamic = neighbours(order)
        if t == 1:
            permanent = dynamic
        fixed = ((fixed + exchange(fixed, permanent)) >= 2).astype('int8')
        incoming = exchange(states, dynamic)
        if t <= POOL:
            # Во время накопления в каналах pool и mask всегда передаётся исходный бит.
            states[0] = states[0] + incoming[0] >= 2
            scores += incoming[1:]
            if t == POOL:
                states[1:] = scores > POOL
        else:
            states = ((states + incoming) >= 2).astype('int8')
    assert t == ROUNDS
    return np.concatenate((fixed[None], states)).reshape(len(METHODS), a, size, n)


def simulate(key, batch, size=BATCH_SIZE):
    rng = np.random.Generator(np.random.PCG64([key, batch]))
    common, raw, masked = signals(rng, size)
    ids = np.arange(size*N).reshape(size, N)
    schedule = (rng.permuted(ids, axis=1) for _ in range(ROUNDS))
    votes = play(raw, masked, schedule)
    ones = votes.sum(axis=-1)
    outcomes = np.where(ones == N, 0, np.where(ones == 0, 1, 2)).astype('int8')
    assert np.array_equal(outcomes[2, 0], outcomes[3, 0])
    assert np.all(outcomes[:3, -1] == (~common)[None])
    return common, raw.sum(axis=-1), outcomes


def wilson(hits, n):
    """Процент и границы 95%-го интервала Уилсона."""
    p = hits/n
    center = p + Z*Z/(2*n)
    radius = Z*math.sqrt(p*(1-p)/n + Z*Z/(4*n*n))
    divisor = 1 + Z*Z/n
    return 100*p, max(0., 100*(center-radius)/divisor), min(100., 100*(center+radius)/divisor)


def paired(plus, minus, n):
    """Разность в п. п., вычисленная по двум частотам несовпадений."""
    mean = (plus-minus)/n
    se = math.sqrt(((plus+minus)/n - mean*mean)/(n-1))
    return 100*mean, 100*(mean-Z*se), 100*(mean+Z*se)


def majority_reference(alpha):
    """Точная вероятность верного централизованного большинства, в процентах."""
    def tail(q):
        return sum(math.comb(N, k)*q**k*(1-q)**(N-k) for k in range(N//2+1, N+1))
    return 100*((1-P)*tail(P*(1-alpha)) + P*tail(P*(1-alpha)+alpha))


def save(path, header, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(header.split())
        for row in rows:
            writer.writerow([f'{x:.6f}' if isinstance(x, float) else x for x in row])


def summarize(directory, key, count):
    runs = [simulate(key, i) for i in range(count)]
    batches = []
    for i, (common, _, outcomes) in enumerate(runs):
        for a, alpha in enumerate(ALPHAS):
            for m, name in enumerate(METHODS):
                y = outcomes[m, a]
                by_source = [int(((y == k) & (common == b)).sum()) for b in (0, 1) for k in range(3)]
                batches.append([key, i, alpha, name, *by_source])
    save(directory/'batches.csv', 'key batch alpha protocol B0_R B0_W B0_U B1_R B1_W B1_U', batches)

    common, ones, results = [np.concatenate(arrays, axis=-1) for arrays in zip(*runs)]
    n = common.size
    rates, changes, inputs = [], [], []
    for a, alpha in enumerate(ALPHAS):
        k = ones[a]
        inputs.append([alpha, alpha**2, n, 100*float(k.mean())/N, 100*float((k > N//2).mean()),
                       majority_reference(alpha)])
        for mi, method in enumerate(METHODS):
            y = results[mi, a]
            for group, cond in [('all', y >= 0), ('B0', ~common), ('B1', common)]:
                total = int(cond.sum())
                row = [alpha, method, group, total]
                for outcome in range(3):
                    hits = int(np.count_nonzero(y[cond] == outcome))
                    row += [hits, *wilson(hits, total)]
                rates.append(row)
        for new, base in PAIRS:
            after = results[METHODS.index(new), a]
            before = results[METHODS.index(base), a]
            for outcome, label in enumerate(OUTCOMES):
                plus = int(np.count_nonzero((after == outcome) & (before != outcome)))
                minus = int(np.count_nonzero((after != outcome) & (before == outcome)))
                changes.append([alpha, new, base, label, n, plus, minus, *paired(plus, minus, n)])
    save(directory/'inputs.csv', 'alpha correlation n individual_pct central_pct central_exact_pct', inputs)
    save(directory/'summary.csv',
         'alpha protocol group n R R_pct R_lo R_hi W W_pct W_lo W_hi U U_pct U_lo U_hi', rates)
    save(directory/'paired.csv', 'alpha new base outcome n plus minus delta_pp lo_pp hi_pp', changes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot', action='store_true', help='Две отдельные серии для отладки')
    parser.add_argument('--output', type=Path, help='Заменить каталог для результатов')
    args = parser.parse_args()
    key, batches = (773, 2) if args.pilot else (6271, 30)
    output = args.output or ROOT/'results'
    if args.pilot:
        output = output/'pilot'
    output.mkdir(parents=True, exist_ok=True)
    summarize(output, key, batches)
    from report import render
    print(render(output, key, batches), end='')


if __name__ == '__main__':
    main()
