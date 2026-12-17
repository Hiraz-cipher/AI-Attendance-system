"""Bound repeated vision work; map identity crops back to the source image."""
import math
import cv2


def prepare_analysis_frame(frame, max_edge=640):
    """Preserve aspect ratio, never upscale; zero keeps native resolution."""
    h, w = frame.shape[:2]
    if max_edge <= 0 or max(h, w) <= max_edge:
        return frame
    ratio = max_edge / max(h, w)
    return cv2.resize(frame, (max(1, round(w * ratio)), max(1, round(h * ratio))),
                      interpolation=cv2.INTER_AREA)


def detection_min_size(source, analysis):
    """Keep the existing 100-source-pixel face-size policy after scaling."""
    h, w = source.shape[:2]
    ah, aw = analysis.shape[:2]
    return max(1, math.ceil(100 * aw / w)), max(1, math.ceil(100 * ah / h))


def source_face_crop(source, analysis, box):
    """Use actual rounded dimensions; outward rounding avoids clipping edges."""
    h, w = source.shape[:2]
    ah, aw = analysis.shape[:2]
    x, y, bw, bh = box
    left = max(0, min(w, math.floor(x * w / aw)))
    top = max(0, min(h, math.floor(y * h / ah)))
    right = max(left, min(w, math.ceil((x + bw) * w / aw)))
    bottom = max(top, min(h, math.ceil((y + bh) * h / ah)))
    return source[top:bottom, left:right]
