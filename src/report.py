"""Читаемая сводка из исходных CSV без ручной подстановки чисел."""

import csv


def read(path):
    with path.open(encoding='utf-8') as f:
        return list(csv.DictReader(f))


def num(value):
    return f'{float(value):.2f}'.replace('.', ',').replace('-', '−')


def render(folder, key, batches):
    rows = read(folder/'summary.csv')
    rates = {(float(r['alpha']), r['protocol'], r['group']):r for r in rows}
    changes = read(folder/'paired.csv')
    inputs = read(folder/'inputs.csv')
    n = int(rates[.25, 'static', 'all']['n'])
    b0 = int(rates[.25, 'static', 'B0']['n'])
    methods = ['static', 'shuffle', 'pool', 'mask']
    lines = [
        '# Результаты симуляции' if key == 6271 else '# Отладочный прогон',
        '',
        f'Ключ PCG64 — {key}. Число серий — {batches}. Всего {n:,} независимых испытаний '.replace(',', ' ')
        + f'по 20 условий в каждом. Число испытаний с неверным общим сигналом B — {b0:,}.'.replace(',', ' '),
        '',
        '## Основной сценарий',
        '',
        'При α = 0,25 попарная корреляция правильности исходных сигналов равна 0,0625. '
        'Все доли приведены в процентах. R — верное единогласие, W — ошибочное, U — нет решения. '
        'Последние два столбца разделяют испытания по значению общего бита B.',
        '',
        '| Протокол | R | W | U | R при B = 0 | R при B = 1 |',
        '|---|---:|---:|---:|---:|---:|',
    ]
    for method in methods:
        r = rates[.25, method, 'all']
        cells = [r[t+'_pct'] for t in 'RWU'] + [rates[.25, method, b]['R_pct'] for b in ['B0','B1']]
        lines.append('| '+method+' | '+' | '.join(map(num, cells))+' |')

    lines.extend(['', '### Парные сравнения',
                  '', 'Прирост и границы поточечного 95%-го интервала выражены в процентных пунктах. '
                  'Разности рассчитаны по парным частотам. Критерии приведены в протоколе.',
                  '', '| Опыт | Сравнение | ΔR [95%] | ΔW [95%] | Критерий |', '|---|---|---:|---:|---|'])
    def estimate(row):
        return f"{num(row['delta_pp'])} [{num(row['lo_pp'])} … {num(row['hi_pp'])}]"
    for tag, new, base in [('E1','shuffle','static'), ('E2','pool','shuffle'),
                           ('E3','mask','pool'), ('Проверка','mask','shuffle')]:
        sub = {r['outcome']:r for r in changes if float(r['alpha']) == .25 and
               r['new'] == new and r['base'] == base}
        passed = float(sub['R']['lo_pp']) > 0 and (tag == 'E1' or float(sub['W']['hi_pp']) <= .5)
        verdict = 'выполнен' if passed else 'не выполнен'
        lines.append(f"| {tag} | {new} − {base} | {estimate(sub['R'])} | {estimate(sub['W'])} | {verdict} |")
    lines.extend(['', '## Как влияет доля агентов с общим источником', '',
                  'Доли верных единогласных решений за 16 раундов, %. '
                  'Последний столбец — точный расчёт для большинства по всем исходным голосам без обмена.',
                  '', '| α | static | shuffle | pool | mask | Централизованное большинство |',
                  '|---:|---:|---:|---:|---:|---:|'])
    for row in inputs:
        a = float(row['alpha'])
        values = [a]+[rates[a,m,'all']['R_pct'] for m in methods]+[row['central_exact_pct']]
        lines.append('| '+' | '.join(map(num, values))+' |')
    lines.extend(['', 'При α = 0 протоколы mask и pool совпадают в каждом испытании. При α = 1 '
                  'все исходные голоса одинаковы. Первые три протокола сохраняют общий ответ. '
                  'После маскирования в этом случае остаются только случайные биты.',
                  '', '## Файлы', '',
                  '- [summary.csv](summary.csv) — числа исходов, проценты и границы Уилсона. '
                  'Группы B0 и B1 составляют группу all.',
                  '- [paired.csv](paired.csv) — приросты и парные интервалы. plus и minus — количества пар, '
                  'в которых исход наблюдался только у нового или только у исходного протокола.',
                  '- [batches.csv](batches.csv) — числа событий по сериям и значениям общего сигнала.',
                  '- [inputs.csv](inputs.csv) — эмпирическая точность входа, частота верного '
                  'большинства и её точное биномиальное значение. Столбец correlation задан моделью.',
                  '', 'Округление долей до сотых может изменить сумму на 0,01 п. п. '
                  'Для вычислений используйте исходные частоты.'])
    content = '\n'.join(lines)+'\n'
    (folder/'README.md').write_text(content, encoding='utf-8')
    return content
