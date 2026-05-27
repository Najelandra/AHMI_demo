"""Generate the TrustDrive results presentation as a .pptx file.

Style: minimalist corporate (navy / blue / white).
Slides: 8 — Title, Architecture, Profile, Onboarding, Proactive, Voice, Feedback, Tech.
"""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt, Emu


# ============================================================================
# Palette + typography
# ============================================================================

NAVY        = RGBColor(0x1E, 0x3A, 0x5F)
NAVY_DEEP   = RGBColor(0x14, 0x28, 0x44)
BLUE        = RGBColor(0x2D, 0x7F, 0xF9)
BLUE_LIGHT  = RGBColor(0xE6, 0xF0, 0xFF)
BLUE_TINT   = RGBColor(0xF3, 0xF7, 0xFE)
WHITE       = RGBColor(0xFF, 0xFF, 0xFF)
DARK        = RGBColor(0x1A, 0x1F, 0x2E)
MUTED       = RGBColor(0x6B, 0x72, 0x80)
GRAY_LINE   = RGBColor(0xE5, 0xE7, 0xEB)
GRAY_BG     = RGBColor(0xF8, 0xFA, 0xFB)
GREEN       = RGBColor(0x10, 0xB9, 0x81)
AMBER       = RGBColor(0xF5, 0x9E, 0x0B)
RED         = RGBColor(0xEF, 0x44, 0x44)

FONT_H = "Calibri"
FONT_B = "Calibri"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


# ============================================================================
# Helpers
# ============================================================================

def add_text(slide, x, y, w, h, text, *,
             size=14, color=DARK, bold=False, italic=False,
             align=PP_ALIGN.LEFT, font=FONT_B, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    if isinstance(text, list):
        # rich text: list of (text, opts) tuples
        for i, item in enumerate(text):
            t = item if isinstance(item, str) else item[0]
            opts = {} if isinstance(item, str) else item[1]
            run = p.add_run() if i > 0 else p.add_run()
            run.text = t
            run.font.name = opts.get("font", font)
            run.font.size = Pt(opts.get("size", size))
            run.font.bold = opts.get("bold", bold)
            run.font.italic = opts.get("italic", italic)
            run.font.color.rgb = opts.get("color", color)
    else:
        run = p.add_run()
        run.text = text
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
    return box


def add_bullets(slide, x, y, w, h, items, *,
                size=14, color=DARK, font=FONT_B, line_spacing=1.3,
                bold_first=False):
    """Each item: string OR dict {text, bold, color, indent}."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = line_spacing
        if isinstance(item, str):
            text = item
            opts = {}
        else:
            text = item.get("text", "")
            opts = item
        run = p.add_run()
        run.text = text
        run.font.name = opts.get("font", font)
        run.font.size = Pt(opts.get("size", size))
        run.font.bold = opts.get("bold", bold_first and i == 0)
        run.font.color.rgb = opts.get("color", color)
    return box


def add_rect(slide, x, y, w, h, fill=WHITE, line_color=None, line_width=0):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line_color is None or line_width == 0:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_width)
    shape.shadow.inherit = False
    return shape


def add_rounded_rect(slide, x, y, w, h, fill=WHITE, line_color=None, line_width=0):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line_color is None or line_width == 0:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_width)
    shape.shadow.inherit = False
    return shape


def add_circle(slide, cx, cy, d, fill=BLUE, line_color=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL,
                                   Inches(cx - d/2), Inches(cy - d/2),
                                   Inches(d), Inches(d))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line_color is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_color
    shape.shadow.inherit = False
    return shape


def add_slide(prs, bg=WHITE):
    layout = prs.slide_layouts[6]  # blank
    slide = prs.slides.add_slide(layout)
    bg_rect = add_rect(slide, 0, 0, SLIDE_W.inches, SLIDE_H.inches, fill=bg)
    return slide


def slide_title(slide, text, *, color=DARK, y=0.5):
    add_text(slide, 0.6, y, 12.1, 0.7, text,
             size=32, bold=True, color=color, font=FONT_H)


def slide_subtitle(slide, text, *, color=MUTED, y=1.15):
    add_text(slide, 0.6, y, 12.1, 0.5, text,
             size=15, italic=True, color=color, font=FONT_B)


def footer_strip(slide, page_num, total=8):
    # Subtle footer at the bottom
    add_text(slide, 0.6, 7.05, 8, 0.3,
             "TrustDrive  ·  Adaptive L3 HMI  ·  Politecnico di Milano",
             size=9, color=MUTED, font=FONT_B)
    add_text(slide, 11.5, 7.05, 1.3, 0.3,
             f"{page_num} / {total}",
             size=9, color=MUTED, align=PP_ALIGN.RIGHT)


# ============================================================================
# Profile bar visualisation
# ============================================================================

def draw_profile_bar(slide, x, y, *,
                     dim_name, low_label, high_label, value,
                     name_w=1.7, pole_w=0.55, bar_w=3.0, val_w=0.7,
                     bar_h=0.18, marker_d=0.32,
                     marker_color=BLUE, name_size=11, pole_size=9,
                     show_old_value=None):
    """One horizontal slider showing a value on 0..10.

    Layout: [name] [low pole]  ====bar====  [high pole] [value/10]
    """
    cy = y + 0.20  # center vertically
    # Name
    add_text(slide, x, y, name_w, 0.4, dim_name,
             size=name_size, bold=True, color=DARK,
             anchor=MSO_ANCHOR.MIDDLE)
    # Low pole label
    add_text(slide, x + name_w, y, pole_w, 0.4, low_label,
             size=pole_size, color=MUTED, align=PP_ALIGN.RIGHT,
             anchor=MSO_ANCHOR.MIDDLE)
    # Bar background
    bar_x = x + name_w + pole_w + 0.05
    add_rounded_rect(slide, bar_x, cy - bar_h/2, bar_w, bar_h,
                     fill=GRAY_LINE)
    # Center tick
    mid_x = bar_x + bar_w / 2
    add_rect(slide, mid_x - 0.012, cy - bar_h/2 - 0.04, 0.024, bar_h + 0.08,
             fill=MUTED)
    # Optional ghost marker for "old" value
    if show_old_value is not None:
        old_pos_x = bar_x + (show_old_value / 10.0) * bar_w
        add_circle(slide, old_pos_x, cy, marker_d * 0.7, fill=GRAY_LINE)
    # Current value marker
    pos_x = bar_x + (value / 10.0) * bar_w
    add_circle(slide, pos_x, cy, marker_d, fill=marker_color)
    # High pole label
    add_text(slide, bar_x + bar_w + 0.05, y, pole_w, 0.4, high_label,
             size=pole_size, color=MUTED, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.MIDDLE)
    # Value text
    add_text(slide, bar_x + bar_w + pole_w + 0.1, y, val_w, 0.4,
             f"{value:.1f}/10",
             size=11, bold=True, color=DARK, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.MIDDLE)


PROFILE_DIMS = [
    ("Driving Speed",      "calm",     "brisk"),
    ("Driving Style",      "smooth",   "decisive"),
    ("Heads-up Timing",    "last-min", "early"),
    ("Takeover Pacing",    "gentle",   "urgent"),
    ("Information Detail", "minimal",  "rich"),
]


def draw_full_profile(slide, x, y, values, *, step=0.55, **bar_opts):
    for i, (name, low, high) in enumerate(PROFILE_DIMS):
        draw_profile_bar(slide, x, y + i * step,
                         dim_name=name, low_label=low, high_label=high,
                         value=values[i], **bar_opts)


def draw_full_profile_with_delta(slide, x, y, before, after, *, step=0.55, **bar_opts):
    for i, (name, low, high) in enumerate(PROFILE_DIMS):
        draw_profile_bar(slide, x, y + i * step,
                         dim_name=name, low_label=low, high_label=high,
                         value=after[i], show_old_value=before[i],
                         **bar_opts)


# ============================================================================
# Slides
# ============================================================================

def slide_1_title(prs):
    s = add_slide(prs, bg=NAVY_DEEP)
    # Accent block on left
    add_rect(s, 0, 0, 0.5, SLIDE_H.inches, fill=BLUE)
    # Title
    add_text(s, 1.2, 2.5, 11, 1.2, "TrustDrive",
             size=72, bold=True, color=WHITE, font=FONT_H)
    add_text(s, 1.2, 3.7, 11, 0.6, "Adaptive HMI for L3 Autonomous Driving",
             size=24, color=BLUE_LIGHT, italic=True, font=FONT_B)
    # Footer
    add_text(s, 1.2, 6.7, 11, 0.4,
             "Politecnico di Milano  ·  Advanced HMI 2025-26  ·  TrustDrive Group",
             size=14, color=MUTED, font=FONT_B)


def slide_2_phases(prs):
    s = add_slide(prs)
    slide_title(s, "Four phases, one adaptive profile")
    slide_subtitle(s, "Each phase reads from — and writes to — the same driver profile.")

    cards = [
        ("01", "Onboarding",
         "5 indirect lifestyle questions that infer the initial profile."),
        ("02", "Proactive L3 suggestion",
         "Personalised popup with rotating benefits during manual driving."),
        ("03", "In-drive voice commands",
         "Intent + parameter extraction for music, climate, navigation, queries."),
        ("04", "Post-drive feedback",
         "Adapts the profile based on what the driver complained about or endorsed."),
    ]
    card_w, card_h = 2.85, 3.6
    gap = 0.2
    total_w = 4 * card_w + 3 * gap
    start_x = (SLIDE_W.inches - total_w) / 2
    y = 2.3

    for i, (num, title, desc) in enumerate(cards):
        x = start_x + i * (card_w + gap)
        # Card
        add_rounded_rect(s, x, y, card_w, card_h, fill=BLUE_TINT)
        # Left accent bar
        add_rect(s, x, y, 0.08, card_h, fill=BLUE)
        # Number
        add_text(s, x + 0.3, y + 0.25, card_w - 0.3, 0.6, num,
                 size=34, bold=True, color=BLUE, font=FONT_H)
        # Title
        add_text(s, x + 0.3, y + 1.05, card_w - 0.6, 0.6, title,
                 size=17, bold=True, color=DARK, font=FONT_H)
        # Description
        add_text(s, x + 0.3, y + 1.75, card_w - 0.6, card_h - 1.9, desc,
                 size=12, color=DARK, font=FONT_B)

    # Flow arrow at bottom
    add_text(s, 1, 6.2, 11.3, 0.3,
             "Onboarding  →  Proactive  →  Voice commands  →  Feedback  →  (loop)",
             size=11, italic=True, color=MUTED, align=PP_ALIGN.CENTER)

    footer_strip(s, 2)


def slide_3_profile(prs):
    s = add_slide(prs)
    slide_title(s, "The driver profile")
    slide_subtitle(s, "Five orthogonal dimensions on a 0–10 scale.  Neutral = 5.  Updated by every interaction.")

    # Show the 5 bars at neutral
    draw_full_profile(s, x=0.6, y=2.5, values=[5, 5, 5, 5, 5],
                      name_w=1.7, pole_w=0.55, bar_w=3.2, val_w=0.7,
                      name_size=12, pole_size=10)

    # Right side: explainer card
    card_x, card_y, card_w, card_h = 8.6, 2.5, 4.1, 3.0
    add_rounded_rect(s, card_x, card_y, card_w, card_h, fill=BLUE_TINT)
    add_rect(s, card_x, card_y, 0.08, card_h, fill=BLUE)
    add_text(s, card_x + 0.25, card_y + 0.2, card_w - 0.45, 0.4,
             "How it updates", size=14, bold=True, color=BLUE)
    add_bullets(s, card_x + 0.25, card_y + 0.7, card_w - 0.45, card_h - 0.9, [
        {"text": "Each spoken response is analysed by the LLM.", "size": 11},
        {"text": "Primary dimension: ±0.4 to ±1.0", "size": 11, "color": DARK},
        {"text": "Secondary (by inference): max ±0.3", "size": 11, "color": DARK},
        {"text": "Endorsements never push the profile away.", "size": 11, "color": DARK, "italic": True} if False else
        {"text": "Endorsements never push the profile away.", "size": 11, "color": DARK},
    ], line_spacing=1.4)

    footer_strip(s, 3)


def slide_4_onboarding(prs):
    s = add_slide(prs)
    slide_title(s, "Phase 1 — Onboarding via indirect questions")
    slide_subtitle(s, "The driver answers naturally about real-life scenarios; the LLM infers profile values.")

    # Left: 5 questions
    add_text(s, 0.6, 2.0, 7, 0.35, "Questions asked",
             size=13, bold=True, color=BLUE)
    questions = [
        ("Q1.", "Imagine you're 5 minutes late to a meeting — what do you actually do?"),
        ("Q2.", "Plan the route in detail, glance at the map, or just rely on GPS?"),
        ("Q3.", "GPS suddenly says 'turn in 200 m'. Helpful or stressful?"),
        ("Q4.", "Phone notifications: many, only essential, or almost none?"),
        ("Q5.", "When you're a passenger, what bothers you about how others drive?"),
    ]
    qy = 2.4
    for i, (num, q) in enumerate(questions):
        add_text(s, 0.6, qy + i * 0.55, 0.5, 0.4, num,
                 size=12, bold=True, color=BLUE,
                 anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, 1.1, qy + i * 0.55, 6.0, 0.5, q,
                 size=11, color=DARK,
                 anchor=MSO_ANCHOR.MIDDLE)

    # Right: result profile after onboarding
    add_text(s, 7.5, 2.0, 5.2, 0.35, "Resulting profile after 5 answers",
             size=13, bold=True, color=BLUE)
    onboarding_result = [5.1, 4.0, 4.0, 6.0, 6.1]
    draw_full_profile(s, x=7.5, y=2.5, values=onboarding_result,
                      name_w=1.7, pole_w=0.5, bar_w=2.05, val_w=0.55,
                      name_size=10, pole_size=8)

    # Bottom callout
    cy = 6.0
    add_rounded_rect(s, 0.6, cy, 12.1, 0.65, fill=BLUE_TINT)
    add_rect(s, 0.6, cy, 0.08, 0.65, fill=BLUE)
    add_text(s, 0.85, cy + 0.1, 11.7, 0.5,
             "Key design choice: indirect framing — the driver doesn't know which dimension each question maps to. Reduces self-reporting bias.",
             size=12, color=DARK, italic=True,
             anchor=MSO_ANCHOR.MIDDLE)

    footer_strip(s, 4)


def slide_5_proactive(prs):
    s = add_slide(prs)
    slide_title(s, "Phase 2 — Proactive L3 suggestion")
    slide_subtitle(s, "Benefits computed from the profile, rotated between popups, voice yes/no.")

    # Popup mock-up (left)
    pop_x, pop_y, pop_w, pop_h = 0.7, 2.0, 7.0, 3.6
    add_rounded_rect(s, pop_x, pop_y, pop_w, pop_h, fill=WHITE, line_color=GRAY_LINE, line_width=1)
    # Header bar
    add_rect(s, pop_x, pop_y, pop_w, 0.55, fill=NAVY)
    add_text(s, pop_x + 0.25, pop_y + 0.05, pop_w - 0.5, 0.45,
             "TrustDrive  ·  Highway detected",
             size=11, bold=True, color=WHITE,
             anchor=MSO_ANCHOR.MIDDLE)

    # Body
    add_text(s, pop_x + 0.35, pop_y + 0.75, pop_w - 0.7, 0.4,
             "Based on your driving profile, switching to autonomous",
             size=13, color=DARK)
    add_text(s, pop_x + 0.35, pop_y + 1.05, pop_w - 0.7, 0.4,
             "mode for the next 20 km of highway would",
             size=13, color=DARK)

    # Big highlighted benefit
    add_text(s, pop_x + 0.35, pop_y + 1.6, pop_w - 0.7, 0.7,
             "save you about 23 minutes per month.",
             size=22, bold=True, color=BLUE, font=FONT_H)

    add_text(s, pop_x + 0.35, pop_y + 2.5, pop_w - 0.7, 0.4,
             "Would you like to activate it now?",
             size=13, italic=True, color=MUTED)

    # CTA buttons (mock)
    btn_y = pop_y + pop_h - 0.65
    add_rounded_rect(s, pop_x + pop_w - 3.2, btn_y, 1.4, 0.45, fill=BLUE)
    add_text(s, pop_x + pop_w - 3.2, btn_y, 1.4, 0.45, "Activate",
             size=12, bold=True, color=WHITE,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_rounded_rect(s, pop_x + pop_w - 1.7, btn_y, 1.4, 0.45,
                     fill=WHITE, line_color=GRAY_LINE, line_width=1)
    add_text(s, pop_x + pop_w - 1.7, btn_y, 1.4, 0.45, "Not now",
             size=12, bold=True, color=MUTED,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    # Right column: rotation + classifier
    rx = 8.2
    add_text(s, rx, 2.0, 4.5, 0.35, "Rotating benefits",
             size=13, bold=True, color=BLUE)
    rotation = [
        "save you ~23 min/month",
        "save ~10.5 €/month in fuel",
        "free up ~4 hours/month",
        "reduce fatigue 65%",
        "lower accident risk 40%",
    ]
    for i, b in enumerate(rotation):
        add_circle(s, rx + 0.1, 2.55 + i * 0.32, 0.08, fill=BLUE)
        add_text(s, rx + 0.25, 2.4 + i * 0.32, 4.3, 0.3, b,
                 size=11, color=DARK,
                 anchor=MSO_ANCHOR.MIDDLE)

    add_text(s, rx, 4.45, 4.5, 0.35, "Voice response classifier",
             size=13, bold=True, color=BLUE)
    classified = [
        ("\"Sure, let's do it\"", "yes", GREEN),
        ("\"Maybe later\"", "no", AMBER),
        ("\"No.\"", "no", AMBER),
        ("\"I love cats\"", "unclear", MUTED),
    ]
    for i, (utterance, label, color) in enumerate(classified):
        ly = 4.85 + i * 0.30
        add_text(s, rx, ly, 3.3, 0.3, utterance,
                 size=10, color=DARK, italic=True,
                 anchor=MSO_ANCHOR.MIDDLE)
        # Pill
        add_rounded_rect(s, rx + 3.4, ly + 0.04, 0.95, 0.24, fill=color)
        add_text(s, rx + 3.4, ly + 0.04, 0.95, 0.24, label,
                 size=9, bold=True, color=WHITE,
                 align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    footer_strip(s, 5)


def slide_6_voice(prs):
    s = add_slide(prs)
    slide_title(s, "Phase 3 — In-drive voice commands")
    slide_subtitle(s, "13 intents · parameter extraction · dynamic system queries with mock car state.")

    # Left: intent categories
    cat_x, cat_y = 0.7, 2.0
    add_text(s, cat_x, cat_y, 5, 0.35, "Intent catalog",
             size=13, bold=True, color=BLUE)

    categories = [
        ("Music",     ["music_play", "music_pause", "music_next", "music_previous",
                       "volume_up", "volume_down"]),
        ("Climate",   ["climate_temp_up", "climate_temp_down", "climate_set"]),
        ("Navigation",["navigation_home", "navigation_query"]),
        ("System",    ["system_query", "stop_session"]),
    ]
    cy = cat_y + 0.5
    for cat_name, intents in categories:
        add_text(s, cat_x, cy, 1.4, 0.3, cat_name,
                 size=11, bold=True, color=NAVY,
                 anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, cat_x + 1.4, cy, 4.0, 0.3,
                 "  ·  ".join(intents),
                 size=10, color=MUTED,
                 anchor=MSO_ANCHOR.MIDDLE)
        cy += 0.45

    # Right: example turns from real demo
    ex_x = 6.8
    add_text(s, ex_x, 2.0, 6, 0.35, "Live demo turns",
             size=13, bold=True, color=BLUE)
    turns = [
        ("Driver:", "\"Turn the music up.\"",
         "→ volume_up    (high confidence)"),
        ("Driver:", "\"Set the climate to 23 degrees.\"",
         "→ climate_set  {temperature_celsius: 23}"),
        ("Driver:", "\"What are you doing right now?\"",
         "→ system_query → LLM responds with mock car state"),
    ]
    ty = 2.55
    for label, utterance, classification in turns:
        add_text(s, ex_x, ty, 0.7, 0.3, label,
                 size=10, bold=True, color=MUTED,
                 anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, ex_x + 0.7, ty, 5.5, 0.3, utterance,
                 size=11, color=DARK, italic=True,
                 anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, ex_x + 0.7, ty + 0.32, 5.5, 0.3, classification,
                 size=10, bold=True, color=BLUE,
                 anchor=MSO_ANCHOR.MIDDLE)
        ty += 0.85

    # Bottom callout: dynamic system_query
    cy_box = 5.6
    add_rounded_rect(s, 0.6, cy_box, 12.1, 1.15, fill=BLUE_TINT)
    add_rect(s, 0.6, cy_box, 0.08, 1.15, fill=BLUE)
    add_text(s, 0.85, cy_box + 0.1, 11.7, 0.4,
             "Dynamic system_query — the LLM grounds the answer in mock car state",
             size=12, bold=True, color=BLUE)
    add_text(s, 0.85, cy_box + 0.5, 11.7, 0.4,
             "Q: \"What are you doing?\"   ·   State: speed=105, lane=right, action=monitoring upcoming exit",
             size=10, color=DARK, italic=True)
    add_text(s, 0.85, cy_box + 0.78, 11.7, 0.4,
             "A: \"I'm keeping an eye on the road and an upcoming exit, just making sure we stay on course.\"",
             size=10, color=DARK)

    footer_strip(s, 6)


def slide_7_feedback(prs):
    s = add_slide(prs)
    slide_title(s, "Phase 4 — Feedback and learning")
    slide_subtitle(s, "Six post-drive questions move the profile in the direction the driver actually wants.")

    onboarding_result = [5.1, 4.0, 4.0, 6.0, 6.1]
    feedback_result   = [5.8, 4.2, 4.2, 6.4, 7.3]

    # Two-column: profile evolution
    # Title strip
    add_text(s, 0.6, 1.85, 6, 0.35, "Before  ·  after onboarding",
             size=12, bold=True, color=MUTED)
    add_text(s, 6.9, 1.85, 6, 0.35, "After  ·  after 6 feedback answers",
             size=12, bold=True, color=BLUE)

    draw_full_profile(s, x=0.6, y=2.25, step=0.45, values=onboarding_result,
                      name_w=1.6, pole_w=0.5, bar_w=2.4, val_w=0.55,
                      name_size=10, pole_size=8, marker_color=MUTED)
    draw_full_profile(s, x=6.9, y=2.25, step=0.45, values=feedback_result,
                      name_w=1.6, pole_w=0.5, bar_w=2.4, val_w=0.55,
                      name_size=10, pole_size=8, marker_color=BLUE)

    # Deltas annotation
    deltas = [
        ("Driving Speed",     5.1, 5.8, "+0.7  user kept asking for faster"),
        ("Information Detail",6.1, 7.3, "+1.2  wanted more explanation"),
        ("Takeover Pacing",   6.0, 6.4, "+0.4  wanted slightly quicker TOR"),
    ]
    dy = 4.65
    add_text(s, 0.6, dy - 0.05, 12, 0.35, "Most-moved dimensions",
             size=12, bold=True, color=BLUE)
    for i, (name, b, a, note) in enumerate(deltas):
        row_y = dy + 0.35 + i * 0.30
        add_text(s, 0.6, row_y, 2.5, 0.3, name,
                 size=11, bold=True, color=DARK,
                 anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, 3.1, row_y, 1.8, 0.3, f"{b:.1f}  ->  {a:.1f}",
                 size=11, color=DARK,
                 anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, 5.0, row_y, 7.5, 0.3, note,
                 size=11, color=MUTED, italic=True,
                 anchor=MSO_ANCHOR.MIDDLE)

    # Insight box at bottom
    ix, iy, iw, ih = 0.6, 6.25, 12.1, 0.7
    add_rounded_rect(s, ix, iy, iw, ih, fill=BLUE_TINT)
    add_rect(s, ix, iy, 0.08, ih, fill=BLUE)
    add_text(s, ix + 0.25, iy + 0.08, iw - 0.4, ih - 0.15,
             "Dual signal: \"Quick and decisive but I liked it that way\" -> satisfaction 9, profile unchanged.  "
             "An endorsement is not a complaint.",
             size=11, color=DARK, italic=True,
             anchor=MSO_ANCHOR.MIDDLE)

    footer_strip(s, 7)


def slide_8_tech(prs):
    s = add_slide(prs)
    slide_title(s, "Built end-to-end for 0€")
    slide_subtitle(s, "Local STT, free LLM inference, free TTS — fully reproducible on any laptop.")

    # 3 tech blocks
    blocks = [
        ("Whisper", "Local speech-to-text",
         "OpenAI Whisper base model running on CPU. ~150 MB.\nFree, offline, transcribes in English."),
        ("Llama 3.3 70B via Groq", "Reasoning & classification",
         "Free tier: 1000 req/day, 12 000 tokens/min.\nScoring, intent classification, dynamic system_query."),
        ("Microsoft Edge TTS", "Neural text-to-speech",
         "Free, no API key, natural English voice.\nQuestions and confirmations spoken aloud."),
    ]
    bw = 4.0
    bh = 2.3
    gap = 0.15
    total_w = 3 * bw + 2 * gap
    bx_start = (SLIDE_W.inches - total_w) / 2
    by = 2.3

    for i, (name, subtitle, body) in enumerate(blocks):
        x = bx_start + i * (bw + gap)
        add_rounded_rect(s, x, by, bw, bh, fill=WHITE, line_color=GRAY_LINE, line_width=1)
        add_rect(s, x, by, bw, 0.55, fill=NAVY)
        add_text(s, x + 0.2, by + 0.06, bw - 0.4, 0.45, name,
                 size=14, bold=True, color=WHITE, font=FONT_H,
                 anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, x + 0.25, by + 0.7, bw - 0.5, 0.35, subtitle,
                 size=11, bold=True, color=BLUE, italic=True)
        add_text(s, x + 0.25, by + 1.1, bw - 0.5, 1.1, body,
                 size=10, color=DARK)

    # Key design decisions footer
    add_text(s, 0.6, 5.0, 12, 0.35, "Key design decisions",
             size=13, bold=True, color=BLUE)
    decisions = [
        ("Indirect questions", "Onboarding doesn't ask 'are you fast?'; it asks lifestyle scenarios."),
        ("Dual signal scoring", "Satisfaction (1–10) and direction (±1.0) are independent axes."),
        ("Endorsement override", "Describing a behaviour you like never penalises the profile."),
        ("Multi-dimension firing", "Each answer touches 1–2 dimensions (primary + secondary by inference)."),
        ("Benefit rotation", "Proactive popup never shows the same benefit twice in a row."),
    ]
    dy = 5.45
    for i, (k, v) in enumerate(decisions):
        ry = dy + i * 0.30
        add_circle(s, 0.75, ry + 0.13, 0.10, fill=BLUE)
        add_text(s, 0.95, ry, 3.3, 0.3, k,
                 size=11, bold=True, color=DARK,
                 anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, 4.3, ry, 8.3, 0.3, v,
                 size=11, color=MUTED, italic=True,
                 anchor=MSO_ANCHOR.MIDDLE)

    footer_strip(s, 8)


# ============================================================================
# Main
# ============================================================================

def build(out_path: Path) -> None:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    slide_1_title(prs)
    slide_2_phases(prs)
    slide_3_profile(prs)
    slide_4_onboarding(prs)
    slide_5_proactive(prs)
    slide_6_voice(prs)
    slide_7_feedback(prs)
    slide_8_tech(prs)

    prs.save(str(out_path))
    print(f"Saved -> {out_path}")


if __name__ == "__main__":
    out = Path(__file__).parent / "TrustDrive_Results.pptx"
    build(out)
