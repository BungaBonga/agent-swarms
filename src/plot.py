"""Создаёт results/consensus.svg по таблице summary.csv. Нужен только Python."""

import csv
from html import escape
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results"
ROWS = [
    ("static", "Постоянные соседи", "#485b70"),
    ("shuffle", "Смена соседей", "#1758ac"),
    ("pool", "Накопление голосов", "#ae490e"),
    ("mask", "Замена общего сигнала", "#007464"),
]
INK = "#172c40"
MUTED = "#466076"
ACCENT = "#174e7c"


def draw():
    with (RESULTS / "summary.csv").open(encoding="utf-8") as f:
        data = {(r["protocol"], float(r["alpha"])): r
                for r in csv.DictReader(f) if r["group"] == "all"}
    alphas = sorted({a for _, a in data})
    assert alphas == [0, .25, .50, .75, 1]
    sizes = {int(r["n"]) for r in data.values()}
    assert len(sizes) == 1
    size = f"{sizes.pop():,}".replace(",", " ")
    xs = [305 + 150*i for i in range(len(alphas))]
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="970" height="680" '
        'viewBox="0 0 970 680" role="img" aria-labelledby="title description">',
        '<title id="title">Доля верных единогласных решений к концу 16-го раунда</title>',
        '<desc id="description">Для каждого протокола показано пять вероятностей '
        'использования общего сигнала. Выделен основной сценарий с α = 0,25. '
        'Числа даны в процентах от всех испытаний.</desc>',
        '<rect width="970" height="680" rx="12" fill="#fff"/>',
        '<g font-family="Arial, Liberation Sans, sans-serif">',
    ]

    def label(x, y, text, font=17, shade=INK, anchor="start", weight=400):
        svg.append(f'<text x="{x}" y="{y}" font-size="{font}" fill="{shade}" '
                   f'text-anchor="{anchor}" font-weight="{weight}">{escape(text)}</text>')

    label(32, 44, "Доля испытаний с верным единогласием, %", 29, weight=700)
    label(32, 76, f"51 агент, 16 раундов, 1 632 сообщения на запуск. На каждую точку приходится {size} испытаний.",
          18, MUTED)
    svg.append('<rect x="399" y="99" width="112" height="514" rx="8" fill="#eaf3fc"/>')
    label(32, 127, "Протокол", 18, MUTED, weight=700)
    label(250, 127, "α", 20, MUTED, "end", 700)
    for x, a in zip(xs, alphas):
        label(x, 127, f"{a:.2f}".replace(".", ","), 19,
              ACCENT if a == .25 else INK, "middle", 700)
    svg.append('<path d="M32 141H938" stroke="#beccda" stroke-width="1.5"/>')
    for index, (name, title, color) in enumerate(ROWS):
        bottom = 244 + index*117
        height = 75
        label(32, bottom-43, name, 23, color, weight=700)
        label(32, bottom-18, title, 16, MUTED)
        for tick in [0, 100]:
            y = bottom - tick*height//100
            label(257, y+5, str(tick), 15, MUTED, "end")
            svg.append(f'<path d="M273 {y}H936" stroke="#cbd7e1" '
                       f'stroke-dasharray="{4 if tick else 2000} 4"/>')
        rates = [float(data[name, a]["R_pct"]) for a in alphas]
        ys = [round(bottom - height*p/100, 2) for p in rates]
        points = " ".join(f"{x},{y}" for x,y in zip(xs,ys))
        svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" '
                   'stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
        for x,y,p in zip(xs,ys,rates):
            svg.append(f'<circle cx="{x}" cy="{y}" r="5.6" fill="{color}" stroke="#fff" stroke-width="2"/>')
            if bottom-height >= y-27 and bottom-height <= y-10:
                bg = "#eaf3fc" if x == xs[1] else "#fff"
                svg.append(f'<rect x="{x-27}" y="{round(y-28,2)}" width="54" height="19" fill="{bg}"/>')
            label(x, round(y-12,2), f"{p:.2f}".replace(".", ","), 18, color, "middle", 700)

    label(32, 649, "α — вероятность того, что агент использует общий сигнал.", 18, MUTED)
    label(938, 649, "Основной сценарий  α = 0,25", 18, ACCENT, "end", 700)
    svg.append('</g></svg>')
    (RESULTS/"consensus.svg").write_text("\n".join(svg)+"\n", encoding="utf-8")


if __name__ == "__main__":
    draw()
