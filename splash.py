"""RootCore start-up screen. One design, two outputs:
  python splash.py          -> prints it in a real terminal (24-bit colour), as the v0.3.0-alpha gateway will on start
  python splash.py html     -> splash.html fragment for the plan document
The logo is the real Four Roots tree, drawn with half-block characters (each character = 2 pixels)."""
from __future__ import annotations
import html, math, sys
from pathlib import Path


HERE = Path(__file__).parent
# RootCore copy: status lines come from the live gateway (lines(st))
BG = (8, 10, 9)
GOLD = [(255, 228, 150), (246, 214, 128), (236, 198, 104), (226, 183, 90), (204, 158, 66), (170, 128, 48)]
ROOTS = [("TITAN", "CEO", (226, 183, 90), "Rising…", "Charting the course…"),
         ("OAK", "COO", (79, 166, 106), "Taking root…", "Branching out…"),
         ("FORGE", "CTO", (61, 155, 209), "Stoking the fire…", "Hammering…"),
         ("SAGE", "CFO", (154, 114, 216), "Opening the ledger…", "Tallying…")]
WORD = ["██████╗  ██████╗  ██████╗ ████████╗ ██████╗ ██████╗ ██████╗ ███████╗",
        "██╔══██╗██╔═══██╗██╔═══██╗╚══██╔══╝██╔════╝██╔═══██╗██╔══██╗██╔════╝",
        "██████╔╝██║   ██║██║   ██║   ██║   ██║     ██║   ██║██████╔╝█████╗  ",
        "██╔══██╗██║   ██║██║   ██║   ██║   ██║     ██║   ██║██╔══██╗██╔══╝  ",
        "██║  ██║╚██████╔╝╚██████╔╝   ██║   ╚██████╗╚██████╔╝██║  ██║███████╗",
        "╚═╝  ╚═╝ ╚═════╝  ╚═════╝    ╚═╝    ╚═════╝ ╚═════╝ ╚═╝  ╚═╝╚══════╝"]
MUTE, WHITE, GREEN = (120, 130, 124), (236, 230, 214), (99, 255, 132)


def emblem(px=34):
    gold = GOLD[3]
    pixels = [[BG]*px for _ in range(px)]
    def stroke(a,b,width,colour):
        dx,dy=b[0]-a[0],b[1]-a[1]
        for y,row in enumerate(pixels):
            for x in range(px):
                u,v=(x+.5)*100/px-a[0],(y+.5)*100/px-a[1]
                t=max(0,min(1,(u*dx+v*dy)/(dx*dx+dy*dy)))
                if math.hypot(u-t*dx,v-t*dy)<width/2:
                    row[x]=colour
    stroke((50,18),(50,60),6,gold)
    for y,x,h in [(44,25,28),(34,33,17),(52,20,42)]:
        for end in (x,100-x):
            stroke((50,y),(end,h),4,gold)
    for end,r in zip([(22,86),(40,92),(60,92),(78,86)],ROOTS):
        stroke((50,60),end,5.5,r[2])
    for y,row in enumerate(pixels):
        for x in range(px):
            u,v=(x+.5)*100/px-50,(y+.5)*100/px-50
            if 42.5<=math.hypot(u,v)<=47:
                row[x]=gold
            if math.hypot(u,v-10)<6:
                row[x]=GOLD[0]
    return pixels


def logo(cols=34):
    pixels=emblem(cols)
    return [list(zip(a,b)) for a,b in zip(pixels[::2],pixels[1::2])]


def lines(st=None):
    st = st or {}
    """The screen as a list of lines; each line = list of (text, fg, bg|None)."""
    L = logo(); W = len(L[0]); out = []
    right = [[("", WHITE, None)]] + [[("".join(ch if ch == "█" else " " for ch in w), GOLD[i], None)] for i, w in enumerate(WORD)]
    right += [[("", WHITE, None)],
              [("F O U R   R O O T S   A I", GOLD[2], None), ("   ·   v0.3.0-alpha ", MUTE, None), ("Trunk", GREEN, None)],
              [("Four roots. One vision. One legacy.", MUTE, None)]]
    for i in range(max(len(L), len(right))):
        seg = []
        if i < len(L): seg += [("▀", t, b) for t, b in L[i]]
        else: seg += [(" " * W, WHITE, None)]
        seg += [("   ", WHITE, None)] + (right[i] if i < len(right) else [])
        out.append(seg)
    box = 74
    def row(k, v, ok=True, extra=""):
        body = f" {'●' if ok else '○'} {k:<10}{v}"
        pad = box - 2 - len(body) - len(extra)
        return [("  │", MUTE, None), (body[:3], GREEN if ok else (224, 87, 79), None), (body[3:], WHITE, None),
                (" " * max(1, pad), WHITE, None), (extra, MUTE, None), ("│", MUTE, None)]
    out += [[("", WHITE, None)],
            [("  ╭─ ", MUTE, None), ("GATEWAY", GOLD[1], None), (" " + "─" * (box - 11) + "╮", MUTE, None)],
            row("listening", st.get("addr", "127.0.0.1:8800"), True, "local only "),
            row("phone", st.get("phone", "not shared yet"), bool(st.get("phone_ok")), "Tailscale "),
            row("models", st.get("models", "Scan on setup"), True, "fallback: local "),
            row("memory", st.get("memory", "RootMind · 0 notes"), True, "restored "),
            row("queue", st.get("queue", "RootWorks · 0 waiting"), True, "1 heavy job max "),
            [("  ╰" + "─" * (box - 2) + "╯", MUTE, None)], [("", WHITE, None)]]
    awake = st.get("awake", {"TITAN"})
    for name, role, col, load, work in ROOTS:
        on = name in awake
        out.append([("   ◆ ", col, None), (f"{name:<6}", col, None), (f"{role}  ", MUTE, None),
                    (("▰" * 14) if on else ("▱" * 14), col if on else MUTE, None), ("  " + f"{load:<22}", MUTE, None),
                    ("ready" if on else "waiting for setup", GREEN if on else MUTE, None)])
    return out


def ansi(st=None):
    def c(rgb, bg=False): return f"\x1b[{48 if bg else 38};2;{rgb[0]};{rgb[1]};{rgb[2]}m"
    s = ""
    for ln in lines(st):
        for t, fg, b in ln: s += c(fg) + (c(b, True) if b else "") + t + "\x1b[0m"
        s += "\n"
    return s


def as_html():
    rgb = lambda t: f"rgb({t[0]},{t[1]},{t[2]})"
    out = []
    for ln in lines():
        out.append("".join(f'<span style="color:{rgb(fg)}{";background:" + rgb(b) if b else ""}">{html.escape(t)}</span>' for t, fg, b in ln))
    return "\n".join(out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "html":
        (HERE / "splash.html").write_text(as_html(), encoding="utf-8"); print("ok")
    else:
        sys.stdout.reconfigure(encoding="utf-8"); print(ansi())
