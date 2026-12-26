#!/usr/bin/env python3
"""Generate DENZA's native Android launcher and splash assets."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math

ROOT = Path("android/app/src/main/res")
BG = "#0B0618"
RED = "#F0142F"
WHITE = "#F7F7FB"
MUTED = "#B8B4C7"

def mark(size, transparent=False):
    scale = size / 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0) if transparent else BG)
    d = ImageDraw.Draw(img)
    # Reactor rings and four-point DENZA core: abstract, non-face brand mark.
    cx = cy = size / 2
    d.ellipse((cx-180*scale, cy-180*scale, cx+180*scale, cy+180*scale),
              outline=RED, width=max(2, int(13*scale)))
    d.ellipse((cx-145*scale, cy-145*scale, cx+145*scale, cy+145*scale),
              outline=(255,255,255,95), width=max(1, int(3*scale)))
    # Angular D-like core assembled from clean bars.
    pts = [(cx-92*scale,cy-112*scale),(cx-42*scale,cy-112*scale),
           (cx+92*scale,cy),(cx-42*scale,cy+112*scale),
           (cx-92*scale,cy+112*scale),(cx+42*scale,cy)]
    d.polygon(pts, fill=WHITE)
    d.polygon([(cx+24*scale,cy-112*scale),(cx+75*scale,cy-112*scale),
               (cx+126*scale,cy-60*scale),(cx+75*scale,cy-9*scale)], fill=RED)
    d.ellipse((cx-11*scale,cy-11*scale,cx+11*scale,cy+11*scale), fill=BG if not transparent else RED)
    return img

def save_icon(path, size, transparent=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    mark(size, transparent).save(path)

def main():
    densities = {"mdpi":48,"hdpi":72,"xhdpi":96,"xxhdpi":144,"xxxhdpi":192}
    for density, size in densities.items():
        folder = ROOT / f"mipmap-{density}-v4"
        save_icon(folder/"ic_launcher.png", size)
        save_icon(folder/"ic_launcher_round.png", size)
        save_icon(folder/"ic_launcher_foreground.png", int(size*1.5), True)

    # Keep adaptive icons on Android 8+ branded too.
    anydpi = ROOT/"mipmap-anydpi-v26"
    anydpi.mkdir(parents=True, exist_ok=True)
    adaptive = '''<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
      <background android:drawable="@color/denza_icon_background"/>
      <foreground android:drawable="@mipmap/ic_launcher_foreground"/>
    </adaptive-icon>'''
    (anydpi/"ic_launcher.xml").write_text(adaptive)
    (anydpi/"ic_launcher_round.xml").write_text(adaptive)
    values = ROOT/"values"
    values.mkdir(parents=True, exist_ok=True)
    (values/"denza_brand.xml").write_text('''<resources>
      <color name="denza_icon_background">#0B0618</color>
      <color name="denza_splash_background">#0B0618</color>
      <color name="denza_status_bar">#0B0618</color>
      <color name="denza_navigation_bar">#0B0618</color>
    </resources>''')

    # Native splash assets at the exact existing Capacitor resource dimensions.
    splash_sizes = {
      "drawable/splash.png": (480,320),
      "drawable-port-mdpi-v4/splash.png": (320,480),
      "drawable-port-hdpi-v4/splash.png": (480,800),
      "drawable-port-xhdpi-v4/splash.png": (720,1280),
      "drawable-port-xxhdpi-v4/splash.png": (1080,1920),
      "drawable-port-xxxhdpi-v4/splash.png": (1440,2560),
      "drawable-land-mdpi-v4/splash.png": (480,320),
      "drawable-land-hdpi-v4/splash.png": (800,480),
      "drawable-land-xhdpi-v4/splash.png": (1280,720),
      "drawable-land-xxhdpi-v4/splash.png": (1920,1080),
      "drawable-land-xxxhdpi-v4/splash.png": (2560,1440),
    }
    for rel, (w,h) in splash_sizes.items():
        canvas = Image.new("RGB",(w,h),BG)
        d = ImageDraw.Draw(canvas)
        s = min(w,h)*0.62
        emblem = mark(int(s), True)
        canvas.alpha_composite(emblem, ((w-emblem.width)//2, int(h*0.22))) if canvas.mode == "RGBA" else canvas.paste(emblem, ((w-emblem.width)//2, int(h*0.22)), emblem)
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", max(16,int(min(w,h)*0.075)))
            small = ImageFont.truetype("DejaVuSans.ttf", max(9,int(min(w,h)*0.025)))
        except OSError:
            font = small = ImageFont.load_default()
        title = "DENZA AI"
        box = d.textbbox((0,0),title,font=font)
        y = int(h*0.77)
        d.text(((w-(box[2]-box[0]))/2,y),title,font=font,fill=WHITE)
        sub = "CONTENT COMMAND CENTER"
        sb = d.textbbox((0,0),sub,font=small)
        d.text(((w-(sb[2]-sb[0]))/2,y+box[3]-box[1]+8),sub,font=small,fill=RED)
        p = ROOT/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        canvas.save(p)

    # Native system bars and splash background.
    styles = ROOT/"values/styles.xml"
    if styles.exists():
        text = styles.read_text()
        text = text.replace("@android:color/white", "@color/denza_splash_background")
        text = text.replace("<item name=\"android:windowLightStatusBar\">true</item>", "<item name=\"android:windowLightStatusBar\">false</item>")
        if "android:statusBarColor" not in text:
            text = text.replace("</style>", '<item name="android:statusBarColor">@color/denza_status_bar</item><item name="android:navigationBarColor">@color/denza_navigation_bar</item><item name="android:windowLightNavigationBar">false</item></style>')
        styles.write_text(text)
    print("DENZA native branding assets generated.")

if __name__ == "__main__":
    main()
