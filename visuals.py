"""Exact schematic geometry and timeline markup for the demo."""
from html import escape

COLORS = {"Left": "#2161a5", "Right": "#187456"}


def bench(distance, step=None, caption="Overhead workstation"):
    origin = 183
    bin_x = origin + 4.1 * distance
    bin_y = 95
    positions = {"Reach": (bin_x - 38, 108), "Grasp": (bin_x, 102),
                 "Align": (206, 100), "Insert": (183, 97), "Hold housing": (208, 139)}
    right_x, right_y = positions.get(step, (208, 139))
    route = f'<path d="M {origin} 95 H {bin_x}" stroke="#73869b" stroke-width="2" stroke-dasharray="5 4"/>'
    hands = ""
    if step:
        hands = f"""
        <circle cx="126" cy="102" r="13" fill="{COLORS['Left']}"/>
        <text x="126" y="102" class="hand">L</text>
        <circle cx="{right_x}" cy="{right_y}" r="13" fill="{COLORS['Right']}"/>
        <text x="{right_x}" y="{right_y}" class="hand">R</text>"""
    return f"""
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 212" role="img" aria-label="{escape(caption)}" style="width:100%;display:block">
    <style>
    .label {{font: 600 13px system-ui;fill:#223e59;text-anchor:middle}}
    .hand {{fill:white;font: 700 13px system-ui;text-anchor:middle;dominant-baseline:central}}
    </style>
    <defs><pattern id="bench-grid" width="16" height="16" patternUnits="userSpaceOnUse">
    <path d="M16 0H0V16" fill="none" stroke="#dce6ef"/></pattern></defs>
    <rect x="1" y="1" width="558" height="210" rx="14" fill="#f1f6fa" stroke="#d8e3ec"/>
    <rect x="16" y="16" width="528" height="178" rx="9" fill="url(#bench-grid)"/>
    {route}
    <rect x="66" y="68" width="108" height="57" rx="8" fill="#d9e5f0" stroke="#6c89a5"/>
    <rect x="106" y="82" width="54" height="27" rx="4" fill="#27445e"/>
    <path d="M143 87v17m8-17v17" stroke="#a3bad0" stroke-width="3"/>
    <circle cx="{origin}" cy="95" r="4" fill="#506d88"/>
    <rect x="{bin_x-29}" y="{bin_y-27}" width="58" height="54" rx="7" fill="#fff" stroke="#6c89a5"/>
    <path d="M{bin_x-12} 83h24m-24 10h24m-24 10h24" stroke="#526f88" stroke-width="4"/>
    {hands}
    <text class="label" x="119" y="57">Housing fixture</text>
    <text class="label" x="{bin_x}" y="57">Terminal bin</text>
    <text class="label" x="{(origin+bin_x)/2}" y="170">{distance:g} cm reach</text>
    </svg>"""


def timeline(motions, duration, selected, conflicts):
    extent = max([duration or 0, 0.1, *(m["end"] for m in motions)])
    x = lambda t: 90 + 625 * t / extent
    parts = ["""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 735 155" role="img" aria-label="Two-hand timeline"
              style="width:100%;display:block;font-family:system-ui">"""]
    for i in range(5):
        t = extent * i / 4
        parts.append(f'<path d="M{x(t)} 22V124" stroke="#62515a"/><text x="{x(t)}" y="144" text-anchor="middle" font-size="13" fill="#e0cbd1">{t:.2f}</text>')
    axis_colors = {"Left": "#9dc8fd", "Right": "#8edbb5"}
    for hand, y in (("Left", 34), ("Right", 81)):
        parts.append(f'<text x="6" y="{y+20}" fill="{axis_colors[hand]}" font-size="15" font-weight="700">{hand} hand</text>')
        for m in (m for m in motions if m["hand"] == hand):
            width = x(m["end"]) - x(m["start"])
            stroke = '#e68b3c' if m['status'] != 'Confirmed' else '#102b42'
            outline = 3 if m['id'] == selected else 1
            label = escape(m["action"] if width > 60 else m["id"] if width > 31 else "")
            parts.append(f'<rect x="{x(m["start"])}" y="{y}" width="{width}" height="31" rx="5" fill="{COLORS[hand]}" stroke="{stroke}" stroke-width="{outline}"/><text x="{x(m["start"])+6}" y="{y+20}" fill="white" font-size="13">{label}</text>')
    for item in conflicts:
        parts.append(f'<path d="M{x(item["start"])} 74H{x(item["end"])}" stroke="#cb742d" stroke-width="3" stroke-dasharray="5 3"/>')
    return "".join(parts) + "</svg>"
