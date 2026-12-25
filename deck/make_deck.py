"""Builds SIETCH.pptx from a blank presentation. Run from the project root: python deck/make_deck.py

Structure follows the Dunesday PPT format: title, six required sections, thank-you.
All artwork is drawn with native shapes; the only pictures are screenshots of the app.
"""
import random

import qrcode
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


def rgb(h):
    return RGBColor.from_string(h)


INK, DIM, WHITE, PAPER = rgb("2B2350"), rgb("625D7A"), rgb("FFFFFF"), rgb("FFF8EE")
ORANGE, CORAL, VIOLET, TEAL, BLUE, GOLD = (rgb(c) for c in ("FF8A1F", "F2545B", "7C5CFF", "12A594", "2F80ED", "F5B700"))
TINT = {ORANGE: rgb("FFEBD6"), CORAL: rgb("FDE3E4"), VIOLET: rgb("ECE6FF"), TEAL: rgb("DBF4F0"), BLUE: rgb("E0EDFD"), GOLD: rgb("FFF2C4")}
FONT = "Trebuchet MS"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)


def shape(s, kind, x, y, w, h, fill, line=None):
    sh = s.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb, sh.line.width = line, Pt(2.5)
    sh.shadow.inherit = False
    return sh


def text(s, x, y, w, h, value, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT, middle=False):
    tf = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    tf.word_wrap = True
    if middle:
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.text = value
    for p in tf.paragraphs:
        p.alignment = align
        p.font.name, p.font.size, p.font.bold, p.font.color.rgb = FONT, Pt(size), bold, color


def icon(s, x, y, d, emoji, fill):
    shape(s, MSO_SHAPE.OVAL, x, y, d, d, fill)
    text(s, x - 0.2, y, d + 0.4, d, emoji, int(d * 34), align=PP_ALIGN.CENTER, middle=True)


def page():
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = PAPER
    return s


def section(number, title, tagline, accent):
    s = page()
    shape(s, MSO_SHAPE.OVAL, 12.0, -0.9, 2.2, 2.2, TINT[accent])
    shape(s, MSO_SHAPE.OVAL, 0.6, 0.45, 0.8, 0.8, accent)
    text(s, 0.6, 0.45, 0.8, 0.8, str(number), 26, WHITE, True, PP_ALIGN.CENTER, True)
    text(s, 1.6, 0.35, 10.6, 0.7, title, 32, bold=True)
    text(s, 1.6, 1.0, 10.6, 0.4, tagline, 16, DIM)
    return s


def card(s, x, y, w, h, accent, emoji, head, body):
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, WHITE, TINT[accent]).adjustments[0] = 0.08
    icon(s, x + 0.2, y + 0.2, 0.75, emoji, TINT[accent])
    text(s, x + 1.05, y + 0.2, w - 1.15, 0.75, head, 17, accent, True, middle=True)
    text(s, x + 0.15, y + 1.05, w - 0.3, h - 1.1, body, 14, DIM)


def network(s, x, y, w, h, caption=True):
    """Original artwork: an infection spreading from one host through a network."""
    rnd = random.Random(7)
    pts = [(x + w * (c + 0.5 + rnd.uniform(-0.25, 0.25)) / 5, y + h * (r + 0.5 + rnd.uniform(-0.25, 0.25)) / 4)
           for r in range(4) for c in range(5)]
    start = pts[6]
    order = sorted(range(20), key=lambda i: (pts[i][0] - start[0]) ** 2 + (pts[i][1] - start[1]) ** 2)
    colour = {i: CORAL if k < 4 else ORANGE if k < 8 else TEAL for k, i in enumerate(order)}
    for i in range(20):
        for j in (i + 1, i + 5):
            if j < 20 and (j != i + 1 or j % 5):
                line = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *(Inches(v) for v in (*pts[i], *pts[j])))
                hot = colour[i] == CORAL and colour[j] != TEAL
                line.line.color.rgb, line.line.width = CORAL if hot else rgb("D8D2E8"), Pt(2.5 if hot else 1.25)
    for i, (px, py) in enumerate(pts):
        d = 0.55 if i == 6 else 0.34
        shape(s, MSO_SHAPE.OVAL, px - d / 2, py - d / 2, d, d, colour[i], WHITE)
    icon(s, start[0] - 0.3, start[1] - 0.3, 0.6, "👾", CORAL)
    icon(s, pts[13][0] - 0.3, pts[13][1] - 0.3, 0.6, "👑", GOLD)
    if caption:
        text(s, x, y + h, w, 0.4, "👾 attacker      👑 crown jewel", 13, DIM, align=PP_ALIGN.CENTER)


def shot(s, path, x, y, w, accent):
    iw, ih = Image.open(path).size
    h = w * ih / iw
    shape(s, MSO_SHAPE.RECTANGLE, x - 0.08, y - 0.08, w + 0.16, h + 0.16, accent)
    s.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w))
    return h


# Title
s = page()
shape(s, MSO_SHAPE.OVAL, -2.0, -2.0, 5.0, 5.0, TINT[ORANGE])
shape(s, MSO_SHAPE.OVAL, 11.2, 5.4, 4.0, 4.0, TINT[VIOLET])
icon(s, 0.9, 0.9, 1.1, "🛡️", ORANGE)
text(s, 0.8, 2.15, 6.4, 1.2, "SIETCH", 72, ORANGE, True)
text(s, 0.85, 3.4, 6.2, 1.1, "See every future before you fight a cyber attack", 28, bold=True)
text(s, 0.85, 4.75, 6.2, 0.4, "Dunesday  •  Track 1: Project Doomsday", 16, DIM)
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.9, 5.4, 3.0, 0.75, VIOLET)
text(s, 0.9, 5.4, 3.0, 0.75, "Neha, CSE '29", 22, WHITE, True, PP_ALIGN.CENTER, True)
network(s, 7.3, 1.0, 5.4, 4.8)

# 1. Problem statement
s = section(1, "Problem statement", "Detection is not the hard part. Deciding what to do next is.", CORAL)
for i, (accent, emoji, head, body) in enumerate([
    (CORAL, "⚡", "Attacks move in seconds", "In our simulation an unchecked attack reaches most of a 34-host network within about a minute."),
    (ORANGE, "🧩", "Alerts are only fragments", "Analysts see separate signals, not where the intruder started or where they go next."),
    (VIOLET, "⚖️", "Every response has a cost", "Isolate too little and you lose the crown jewels. Isolate too much and the business stops."),
]):
    card(s, 0.6, 1.75 + i * 1.82, 6.4, 1.68, accent, emoji, head, body)
network(s, 7.5, 1.9, 5.2, 4.6)

# 2. Proposed solution and key features
s = section(2, "Proposed solution and key features", "SIETCH forks the network into parallel futures and tests each response first.", VIOLET)
for i, (accent, emoji, head, body) in enumerate([
    (TEAL, "🔍", "Detect", "Spots threats, explains why, and tags MITRE ATT&CK techniques."),
    (BLUE, "🧭", "Trace", "Finds patient zero and the likely path of the attack."),
    (VIOLET, "🌌", "Multiverse", "Simulates six responses and ranks them by loss plus downtime."),
    (ORANGE, "✅", "Respond", "One-click approval or autopilot, plus an incident report."),
    (CORAL, "💬", "Guide", "A built-in helper shows new users the next step."),
]):
    card(s, 0.6 + i * 2.47, 1.6, 2.3, 2.25, accent, emoji, head, body)
shot(s, "deck/assets/mv.jpg", 1.05, 3.98, 11.2, VIOLET)

# 3. Technical architecture and technology stack
s = section(3, "Technical architecture and technology stack", "A live loop: simulate, detect, fork, decide.", BLUE)
for i, (accent, emoji, head, body, tech) in enumerate([
    (TEAL, "🌐", "Digital twin", "34 hosts, traffic and attacks", "Python, NumPy"),
    (BLUE, "🧠", "Detection", "Rules, anomaly, classifier, graph", "scikit-learn"),
    (VIOLET, "🎲", "Multiverse", "300 Monte-Carlo runs per future", "NumPy"),
    (ORANGE, "🔌", "API", "Live updates and actions", "FastAPI, WebSocket"),
    (CORAL, "🖥️", "Dashboard", "Map, approval, report, guide", "React, TypeScript"),
]):
    x = 0.6 + i * 2.49
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 1.65, 2.1, 2.85, TINT[accent])
    icon(s, x + 0.65, 1.8, 0.8, emoji, WHITE)
    text(s, x, 2.65, 2.1, 0.4, head, 17, accent, True, PP_ALIGN.CENTER)
    text(s, x + 0.05, 3.05, 2.0, 0.7, body, 13, INK, align=PP_ALIGN.CENTER)
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x + 0.1, 3.85, 1.9, 0.5, accent)
    text(s, x + 0.1, 3.85, 1.9, 0.5, tech, 12, WHITE, True, PP_ALIGN.CENTER, True)
    if i < 4:
        shape(s, MSO_SHAPE.RIGHT_ARROW, x + 2.15, 2.9, 0.3, 0.3, DIM)
text(s, 0.6, 4.7, 8, 0.4, "Live view from the working prototype", 15, BLUE, True)
shot(s, "deck/assets/map.jpg", 0.68, 5.15, 5.2, BLUE)
for i, (accent, big, small) in enumerate([
    (TEAL, "32 → 3", "hosts lost to ransomware, without and with"),
    (VIOLET, "79 / 80", "attacks contained by autopilot"),
    (ORANGE, "0", "false alarms in 2,000 quiet ticks"),
]):
    x = 6.35 + i * 2.18
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 5.15, 2.02, 1.65, WHITE, accent)
    text(s, x, 5.25, 2.02, 0.7, big, 30, accent, True, PP_ALIGN.CENTER, True)
    text(s, x + 0.1, 6.0, 1.82, 0.7, small, 13, DIM, align=PP_ALIGN.CENTER)
text(s, 6.35, 6.88, 6.4, 0.3, "Simulated attacks, 20 runs per type. Typical time to detect: 3 s.", 11, DIM)

# 4. Challenges faced during development
s = section(4, "Challenges faced during development", "What broke, and what we did about it.", ORANGE)
for i, (accent, emoji, head, problem, fix) in enumerate([
    (CORAL, "🐢", "Too slow", "Scoring hosts one at a time stalled the test run.", "Batched all hosts in one pass each tick."),
    (ORANGE, "🎭", "Too good to be true", "Early detection scores looked unrealistically high.", "Added noisy backups, weaker attacks and a stealthy one."),
    (VIOLET, "🕸️", "Spread too fast", "Attacks finished before anyone could respond.", "Slowed propagation so there is time to decide."),
    (BLUE, "🎯", "Hidden origin", "In the dense IoT zone, patient zero is ambiguous.", "Still open: found in 31 of 40 runs."),
]):
    x = 0.6 + i * 3.08
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 1.8, 2.85, 5.0, WHITE, TINT[accent]).adjustments[0] = 0.08
    icon(s, x + 0.82, 2.05, 1.2, emoji, TINT[accent])
    text(s, x, 3.4, 2.85, 0.5, head, 19, accent, True, PP_ALIGN.CENTER)
    text(s, x + 0.2, 4.0, 2.45, 1.0, problem, 15, INK, align=PP_ALIGN.CENTER)
    shape(s, MSO_SHAPE.DOWN_ARROW, x + 1.27, 5.05, 0.3, 0.4, accent)
    text(s, x + 0.2, 5.6, 2.45, 1.0, fix, 15, DIM, align=PP_ALIGN.CENTER)

# 5. Future scope and scalability
s = section(5, "Future scope and scalability", "From a simulated office to a real enterprise network.", TEAL)
shape(s, MSO_SHAPE.RIGHT_ARROW, 0.6, 2.55, 12.1, 0.8, TINT[TEAL])
for i, (accent, emoji, when, head, body) in enumerate([
    (TEAL, "📊", "NEXT", "Real data", "Retrain and test on public captures such as CICIDS2017 and UNSW-NB15."),
    (BLUE, "🔗", "THEN", "Real controls", "Connect to firewalls and identity tools, with human approval and an audit trail."),
    (VIOLET, "☁️", "LATER", "Thousands of hosts", "Stream telemetry, split the network by segment and run futures in parallel in the cloud."),
]):
    x = 0.9 + i * 4.1
    icon(s, x + 1.15, 2.25, 1.4, emoji, accent)
    text(s, x, 3.85, 3.7, 0.4, when, 14, accent, True, PP_ALIGN.CENTER)
    text(s, x, 4.25, 3.7, 0.5, head, 24, INK, True, PP_ALIGN.CENTER)
    text(s, x + 0.2, 4.95, 3.3, 1.5, body, 16, DIM, align=PP_ALIGN.CENTER)

# 6. Business model and adoption strategy
s = section(6, "Business model and adoption strategy", "Earn trust first, then automate.", GOLD)
for i, (accent, emoji, head, body) in enumerate([
    (BLUE, "👥", "Who it is for", "Small security teams, managed security providers and regulated businesses."),
    (ORANGE, "💰", "How it earns", "Subscription per protected host, with a tier for service providers. Pricing is not yet validated."),
]):
    card(s, 0.6, 1.9 + i * 2.35, 5.2, 2.1, accent, emoji, head, body)
text(s, 6.4, 1.75, 6.3, 0.4, "Adoption in three steps", 18, INK, True)
for i, (accent, emoji, head, body) in enumerate([
    (TEAL, "👀", "Advise", "Shows futures, changes nothing"),
    (VIOLET, "🤝", "Approve", "A person confirms each action"),
    (CORAL, "🚀", "Automate", "Low-risk responses run alone"),
]):
    x, top = 6.4 + i * 2.15, 4.7 - i * 1.0
    shape(s, MSO_SHAPE.RECTANGLE, x, top, 2.0, 6.8 - top, accent)
    icon(s, x + 0.6, top - 0.9, 0.8, emoji, TINT[accent])
    text(s, x, top + 0.15, 2.0, 0.4, head, 18, WHITE, True, PP_ALIGN.CENTER)
    text(s, x + 0.1, top + 0.6, 1.8, 1.0, body, 13, WHITE, align=PP_ALIGN.CENTER)

# Thank you, with QR codes for the live app and the source
def link(s, x, label, url, shown, accent):
    png = f"deck/assets/qr_{label.split()[0].lower()}.png"
    qrcode.make(url, border=4, box_size=12).save(png)
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 2.55, 4.6, 4.35, WHITE, accent).adjustments[0] = 0.06
    text(s, x, 2.65, 4.6, 0.45, label, 20, accent, True, PP_ALIGN.CENTER)
    s.shapes.add_picture(png, Inches(x + 0.8), Inches(3.15), width=Inches(3.0)).click_action.hyperlink.address = url
    tb = s.shapes.add_textbox(Inches(x + 0.1), Inches(6.2), Inches(4.4), Inches(0.6))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.text = shown
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.runs[0]
    r.font.name, r.font.size, r.font.color.rgb = FONT, Pt(13), INK
    r.hyperlink.address = url


s = page()
shape(s, MSO_SHAPE.OVAL, -1.5, 5.6, 3.6, 3.6, TINT[TEAL])
shape(s, MSO_SHAPE.OVAL, 11.2, -1.6, 3.8, 3.8, TINT[CORAL])
text(s, 0.6, 0.35, 12.1, 0.95, "Thank you", 54, ORANGE, True, PP_ALIGN.CENTER)
text(s, 0.6, 1.35, 12.1, 0.45, "Questions? Scan, pick an attack and watch SIETCH respond.", 20, INK, align=PP_ALIGN.CENTER)
text(s, 0.6, 1.85, 12.1, 0.4, "Neha, CSE '29", 16, DIM, True, PP_ALIGN.CENTER)
link(s, 1.6, "Live app", "https://sietch-5c94.onrender.com/", "sietch-5c94.onrender.com", VIOLET)
link(s, 7.13, "Source code", "https://github.com/neha11igdtuw-ship-it/dunesday", "github.com/neha11igdtuw-ship-it/dunesday", TEAL)

prs.core_properties.title, prs.core_properties.author = "SIETCH", "Neha"
prs.core_properties.last_modified_by = "Neha"
prs.save("deck/SIETCH.pptx")
