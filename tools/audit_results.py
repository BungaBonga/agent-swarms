"""Независимая арифметическая проверка выгрузки. Запуск: python tools/audit_results.py results.

Использует стандартную библиотеку. Проверяются совместимость таблиц, границы
интервалов и аналитический ориентир. Парные частоты plus/minus нельзя восстановить
только из маргинальных сумм, поэтому проверяем их допустимость и пересчитываем
оценки из опубликованных парных частот. Для проверки отдельных траекторий
необходим повторный запуск эксперимента.
"""

import argparse
import csv
import math
import statistics
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

ALPHA = (0, .25, .5, .75, 1)
METHOD = ("static", "shuffle", "pool", "mask")
EDGES = (("shuffle", "static"), ("pool", "shuffle"),
         ("mask", "pool"), ("mask", "shuffle"))
Z = 1.959963984540054  # 97,5-й процентиль стандартного нормального распределения
TOL = .5001e-6  # округление CSV до шести знаков после запятой


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def table(folder, name, keys, expected):
    """Индексация с контролем уникальности и полноты набора условий."""
    path = folder / (name + ".csv")
    rows = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames or []
        require(len(set(header)) == len(header), f"{path}: повтор столбца")
        for line, row in enumerate(reader, 2):
            require(None not in row and None not in row.values(), f"{path}:{line}: число полей")
            row["alpha"] = float(row["alpha"])
            k = tuple(row[col] for col in keys.split())
            require(k not in rows, f"{path}:{line}: повтор {k}")
            rows[k] = row
    mismatch = rows.keys() ^ set(expected)
    require(not mismatch, f"{path}: неожиданные или пропущенные условия {list(mismatch)[:3]}")
    return rows


def check(row, pairs, key):
    for field, expected in pairs.items():
        actual = row[field]
        require(abs(float(actual) - expected) <= TOL,
                f"{key} / {field}: в CSV {actual}, расчёт {expected:.9f}")


def wilson(count, n):
    # Корни уравнения (count − n·p)² = z²·n·p·(1−p).
    a, b, c = n*(n+Z**2), -n*(2*count+Z**2), count**2
    root = math.sqrt(max(0., b*b - 4*a*c))
    return 50*(-b-root)/a, 50*(-b+root)/a


def central(alpha):
    """Точное распределение числа верных сигналов через свёртку Бернулли."""
    a, p = Fraction(alpha), Fraction(3, 5)
    result = 0
    for b, weight in ((0, 1-p), (1, p)):
        q = a*b + (1-a)*p
        probs = [1]
        for _ in range(51):
            probs = [x*(1-q) + y*q for x, y in zip(probs+[0], [0]+probs)]
        result += weight * sum(probs[26:])
    return float(100*result)


def audit(folder):
    inputs = table(folder, "inputs", "alpha", product(ALPHA))
    n = int(inputs[0,]["n"])
    require(n in (2000, 30000), f"{folder}: внеплановый объём {n}")
    seed = 773 if n == 2000 else 6271
    ids = [str(i) for i in range(n//1000)]
    batches = table(folder, "batches", "batch alpha protocol", product(ids, ALPHA, METHOD))
    summary = table(folder, "summary", "alpha protocol group",
                    product(ALPHA, METHOD, ("all", "B0", "B1")))
    paired = table(folder, "paired", "alpha new base outcome",
                   ((a, m, b, y) for a, (m,b), y in product(ALPHA, EDGES, "RWU")))

    totals = Counter()
    for (i, a, method), row in batches.items():
        key = ("batches", i, a, method)
        require(int(row["key"]) == seed, f"{key}: неверный ключ")
        for group in ("B0", "B1"):
            cells = {y: int(row[group+"_"+y]) for y in "RWU"}
            require(min(cells.values()) >= 0, f"{key}: отрицательная частота")
            expected = sum(int(batches[i, 1, "static"][group+"_"+y]) for y in "RWU")
            require(sum(cells.values()) == expected, f"{key}: размеры групп B не совпадают")
            if a == 1 and method != "mask":
                require(cells["R" if group == "B1" else "W"] == expected,
                        f"{key}: при α=1 ожидается ответ B")
            for y, v in cells.items():
                totals[a, method, group, y] += v
                totals[a, method, "all", y] += v
        require(sum(int(row[f"B{b}_{y}"]) for b,y in product("01","RWU")) == 1000,
                f"{key}: размер серии отличается от 1000")

    for key, row in summary.items():
        size = sum(totals[key+(y,)] for y in "RWU")
        require(int(row["n"]) == size > 0, f"summary {key}: размер группы")
        for y in "RWU":
            count = totals[key+(y,)]
            require(int(row[y]) == count, f"summary {key}: неверная частота {y}")
            lo, hi = wilson(count, size)
            check(row, {y+"_pct": 100*count/size, y+"_lo": lo, y+"_hi": hi}, key)

    for a, (new, base) in product(ALPHA, EDGES):
        moved = []
        for y in "RWU":
            key = a, new, base, y
            row = paired[key]
            plus, minus = int(row["plus"]), int(row["minus"])
            gain = totals[a,new,"all",y] - totals[a,base,"all",y]
            require(int(row["n"]) == n and min(plus, minus) >= 0 and
                    plus+minus <= n and plus-minus == gain, f"paired {key}: баланс")
            # Ограничения из каждой страты (номер серии, значение B).
            lower, upper = 0, 0
            for i, g in product(ids, ("B0", "B1")):
                now, old = batches[i,a,new], batches[i,a,base]
                current, prior = int(now[g+"_"+y]), int(old[g+"_"+y])
                group_size = sum(int(old[g+"_"+k]) for k in "RWU")
                lower += max(0, current-prior)
                upper += min(current, group_size-prior)
            require(lower <= plus <= upper, f"paired {key}: несовместимость с сериями")
            if a == 0 and (new,base) == ("mask","pool"):
                require(plus+minus == 0, f"paired {key}: при α=0 маска не меняет голос")
            moved.append((plus, minus))
            # Прямое восстановление выборки парных разностей без формулы симулятора.
            differences = [1]*plus + [-1]*minus + [0]*(n-plus-minus)
            mean = 100 * statistics.mean(differences)
            radius = 100 * Z * statistics.stdev(differences) / math.sqrt(n)
            check(row, {"delta_pp": mean, "lo_pp": mean-radius, "hi_pp": mean+radius}, key)
        switches = sum(p for p, m in moved)
        require(switches == sum(m for p,m in moved) <= n and
                all(p + m <= switches for p,m in moved),
                f"{a}, {new} и {base}: невозможные переходы между R, W, U")

    for (a,), row in inputs.items():
        require(int(row["n"]) == n, f"inputs {a}: размер выборки")
        majority = round(float(row["central_pct"])*n/100)
        correct = round(float(row["individual_pct"])*n*51/100)
        require(0 <= majority <= n and 26*majority <= correct <= 25*n+26*majority,
                f"inputs {a}: несовместимые итоги большинства и отдельных сигналов")
        check(row, {"central_pct":100*majority/n, "individual_pct":100*correct/(51*n),
                    "correlation":a*a, "central_exact_pct":central(a)}, ("inputs", a))
        if a == 1:
            require(majority == totals[a,"static","all","R"] and correct == 51*majority,
                    "inputs: при α=1 все исходные голоса обязаны совпадать с B")

    print(f"OK {folder} — {n} испытаний, {len(batches)} строк по сериям, "
          f"{3*len(summary)} интервалов Уилсона, {len(paired)} парных интервалов, "
          f"{len(inputs)} точных вероятностей большинства.")
    return seed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="Каталог с четырьмя CSV")
    args = parser.parse_args()
    try:
        main_seed = audit(args.results)
        pilot = args.results / "pilot"
        if pilot.is_dir():
            require(main_seed == 6271 and audit(pilot) == 773, "Перепутаны основная и пилотная выборки")
    except (OSError, csv.Error, KeyError, ValueError, OverflowError) as error:
        parser.exit(1, f"Ошибка проверки — {error}\n")
