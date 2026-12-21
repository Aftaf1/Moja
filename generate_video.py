import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---------------- CONFIGURATION ----------------
INPUT_VIDEO = "stage_output.mp4"   # Path to your source video
OUTPUT_VIDEO = "output_final.mp4"  # Path for the exported video

# Watermark mask settings (bottom-right corner)
MASK_BOX_W = 220
MASK_BOX_H = 65
MASK_MARGIN_X = 15
MASK_MARGIN_Y = 15
MOSAIC_PIXEL_SIZE = 12

# Timeline triggers (in seconds)
CARD_START = 0.5
CARD_END = 5.5
CARD_TEXT = "Unhe starting me pura answer mat batao"
CARD_NUMBER = 1

CHART_START = 2.0
CHART_END = 7.0
CHART_VALUES = [20, 45, 38, 72, 68, 95]

# Colors (RGB for PIL, BGR converted automatically where needed)
ACCENT_GREEN = (34, 197, 94)
CARD_BG = (24, 24, 28)
TEXT_WHITE = (255, 255, 255)
# ------------------------------------------------


def ease_out_cubic(t):
    t = min(max(t, 0.0), 1.0)
    return 1.0 - pow(1.0 - t, 3)


def mask_bottom_right_watermark(frame, box_w=220, box_h=65, margin_x=15, margin_y=15, pixel_size=12):
    h, w = frame.shape[:2]
    x1 = max(0, w - box_w - margin_x)
    y1 = max(0, h - box_h - margin_y)
    x2 = w - margin_x
    y2 = h - margin_y

    roi = frame[y1:y2, x1:x2]
    if roi.size == 0:
        return frame

    small = cv2.resize(
        roi,
        (max(1, (x2 - x1) // pixel_size), max(1, (y2 - y1) // pixel_size)),
        interpolation=cv2.INTER_LINEAR,
    )
    mosaic = cv2.resize(small, (x2 - x1, y2 - y1), interpolation=cv2.INTER_NEAREST)
    frame[y1:y2, x1:x2] = mosaic
    return frame


def draw_animated_card(frame, text, number_badge=None, progress=1.0, bg_color=CARD_BG, accent_color=ACCENT_GREEN, text_color=TEXT_WHITE):
    h, w = frame.shape[:2]
    pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).convert("RGBA")
    overlay = Image.new("RGBA", pil_img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    card_w = int(w * 0.84)
    card_h = int(h * 0.14)
    x1 = (w - card_w) // 2
    target_y1 = int(h * 0.16)

    eased = ease_out_cubic(progress)
    y_offset = int((1.0 - eased) * -90)
    y1 = target_y1 + y_offset
    x2 = x1 + card_w
    y2 = y1 + card_h
    alpha = int(235 * eased)

    # Drop shadow
    draw.rounded_rectangle([x1 + 6, y1 + 8, x2 + 6, y2 + 8], radius=22, fill=(0, 0, 0, int(110 * eased)))
    # Card body
    draw.rounded_rectangle([x1, y1, x2, y2], radius=22, fill=(*bg_color, alpha), outline=(*accent_color, alpha), width=4)

    font_size = int(card_h * 0.27)
    try:
        font = ImageFont.truetype("arialbd.ttf", font_size)
        badge_font = ImageFont.truetype("arialbd.ttf", int(font_size * 0.95))
    except IOError:
        font = ImageFont.load_default()
        badge_font = font

    text_x = x1 + 36
    if number_badge is not None:
        badge_r = int(card_h * 0.26)
        bx = x1 + 30 + badge_r
        by = y1 + card_h // 2
        draw.ellipse([bx - badge_r, by - badge_r, bx + badge_r, by + badge_r], fill=(*accent_color, alpha))
        draw.text((bx, by), str(number_badge), font=badge_font, fill=(15, 15, 18, alpha), anchor="mm")
        text_x = bx + badge_r + 24

    # Word-wrap strictly inside remaining width
    max_text_w = x2 - text_x - 30
    words = text.split()
    lines, current_line = [], ""
    for word in words:
        test_line = f"{current_line} {word}".strip()
        bbox = draw.textbbox((0, 0), test_line, font=font)
        if (bbox[2] - bbox[0]) <= max_text_w:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word
    if current_line:
        lines.append(current_line)

    line_height = int(font_size * 1.25)
    total_text_h = len(lines[:2]) * line_height
    start_y = y1 + (card_h - total_text_h) // 2

    for i, line in enumerate(lines[:2]):
        draw.text((text_x, start_y + i * line_height), line, font=font, fill=(*text_color, alpha))

    combined = Image.alpha_composite(pil_img, overlay).convert("RGB")
    return cv2.cvtColor(np.array(combined), cv2.COLOR_RGB2BGR)


def draw_animated_chart(frame, values, progress=1.0, line_color=ACCENT_GREEN, bg_color=(18, 18, 22)):
    h, w = frame.shape[:2]
    cw, ch = int(w * 0.80), int(h * 0.18)
    x1, y1 = (w - cw) // 2, int(h * 0.34)
    x2, y2 = x1 + cw, y1 + ch

    # Convert RGB -> BGR for OpenCV
    line_bgr = (line_color[2], line_color[1], line_color[0])
    bg_bgr = (bg_color[2], bg_color[1], bg_color[0])

    overlay = frame.copy()
    cv2.rectangle(overlay, (x1, y1), (x2, y2), bg_bgr, -1)
    cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)
    cv2.rectangle(frame, (x1, y1), (x2, y2), line_bgr, 3)

    pad = 28
    plot_w, plot_h = cw - 2 * pad, ch - 2 * pad
    for g in range(1, 3):
        gy = y1 + pad + int(plot_h * (g / 3))
        cv2.line(frame, (x1 + pad, gy), (x2 - pad, gy), (60, 60, 70), 1)

    n = len(values)
    if n < 2:
        return frame

    max_val, min_val = max(values), min(values)
    span = max(1e-5, max_val - min_val)

    pts = []
    visible_pts = max(2, int(n * ease_out_cubic(progress)))
    for i in range(visible_pts):
        px = x1 + pad + int((i / (n - 1)) * plot_w)
        norm = (values[i] - min_val) / span
        py = y2 - pad - int(norm * plot_h)
        pts.append((px, py))

    cv2.polylines(frame, [np.array(pts, dtype=np.int32)], False, line_bgr, 5, cv2.LINE_AA)
    cv2.circle(frame, pts[-1], 8, (255, 255, 255), -1, cv2.LINE_AA)
    cv2.circle(frame, pts[-1], 5, line_bgr, -1, cv2.LINE_AA)
    return frame


def main():
    cap = cv2.VideoCapture(INPUT_VIDEO)
    if not cap.isOpened():
        raise FileNotFoundError(f"Could not open video: {INPUT_VIDEO}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(OUTPUT_VIDEO, fourcc, fps, (width, height))

    frame_idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break

        current_time = frame_idx / fps

        # 1. Mask bottom-right watermark
        frame = mask_bottom_right_watermark(
            frame, MASK_BOX_W, MASK_BOX_H, MASK_MARGIN_X, MASK_MARGIN_Y, MOSAIC_PIXEL_SIZE
        )

        # 2. Animated numbered card
        if CARD_START <= current_time <= CARD_END:
            card_progress = min(1.0, (current_time - CARD_START) / 0.6)
            frame = draw_animated_card(
                frame,
                text=CARD_TEXT,
                number_badge=CARD_NUMBER,
                progress=card_progress,
            )

        # 3. Animated retention line chart
        if CHART_START <= current_time <= CHART_END:
            chart_progress = min(1.0, (current_time - CHART_START) / 1.0)
            frame = draw_animated_chart(frame, CHART_VALUES, progress=chart_progress)

        out.write(frame)
        frame_idx += 1

    cap.release()
    out.release()
    print(f"Done! Saved to {OUTPUT_VIDEO}")


if __name__ == "__main__":
    main()
