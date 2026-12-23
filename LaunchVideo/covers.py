"""Artwork for the Void launch film, generated in code into assets/.

Void has a real app icon, so it is used directly (the one bitmap that is not
drawn here). A soft blurred backdrop is derived from that icon and used as
room light behind every shot.

Run:  python covers.py
"""
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
REPO = HERE.parent
ICON = REPO / "Icons" / "icon_1024.png"


def main():
    ASSETS.mkdir(exist_ok=True)
    icon = cv2.imread(str(ICON), cv2.IMREAD_UNCHANGED)
    if icon is None:
        raise FileNotFoundError(ICON)
    if icon.shape[2] == 3:
        icon = cv2.cvtColor(icon, cv2.COLOR_BGR2BGRA)

    # 1. The real app icon at 512 px (RGBA kept for alpha).
    app = cv2.resize(icon, (512, 512), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(ASSETS / "app_icon.png"), app)

    # 2. Blurred 960x540 backdrop from the icon, on a midnight indigo bed.
    sq = cv2.resize(icon[:, :, :3], (720, 720), interpolation=cv2.INTER_AREA).astype(np.float32)
    bed = np.zeros((720, 960, 3), np.float32)
    bed[:, :] = (41, 9, 12)            # BGR of (12, 9, 41)
    x0 = (960 - 720) // 2
    bed[:, x0:x0 + 720] += sq * 0.95
    small = cv2.resize(bed, (240, 135), interpolation=cv2.INTER_AREA)
    halo = cv2.GaussianBlur(small, (0, 0), 22)
    halo = cv2.resize(halo, (960, 540), interpolation=cv2.INTER_CUBIC)
    halo = np.clip(halo * 0.72, 0, 255).astype(np.uint8)
    cv2.imwrite(str(ASSETS / "backdrop_icon.png"), halo)

    print("wrote", ASSETS / "app_icon.png")
    print("wrote", ASSETS / "backdrop_icon.png")


if __name__ == "__main__":
    main()
