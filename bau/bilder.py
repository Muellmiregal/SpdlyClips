# SpdlyClips - Autor: SpeedDenis - KI-generiert
"""Erzeugt die Bilder für das Setup aus dem Logo."""
import os

import cv2
import numpy as np

logo = cv2.imdecode(np.fromfile("spdly/assets/spdly-logo-512.png", np.uint8), cv2.IMREAD_UNCHANGED)


def picture(name, w, h, size, back):
    img = np.full((h, w, 3), back, np.uint8)
    small = cv2.resize(logo, (size, size), interpolation=cv2.INTER_AREA).astype(np.float32)
    x, y = (w - size) // 2, (h - size) // 2
    alpha = small[..., 3:] / 255
    img[y:y + size, x:x + size] = small[..., :3] * alpha + img[y:y + size, x:x + size] * (1 - alpha)
    cv2.imwrite(f"build/{name}.bmp", img)


os.makedirs("build", exist_ok=True)
picture("setup_gross", 328, 628, 240, (8, 12, 13))
picture("setup_klein", 110, 110, 110, (255, 255, 255))
