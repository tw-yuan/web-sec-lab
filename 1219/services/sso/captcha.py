"""圖形驗證碼：答案只存在 captcha 表，用一次即失效。"""

import hmac
import io
import os
import secrets

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from labcommon import db

ENABLED = os.environ.get("SSO_CAPTCHA", "true").strip().lower() == "true"
DIGITS = "23456789"
LIFETIME = "10 minutes"


def new_captcha() -> str:
    cid = secrets.token_urlsafe(16)
    answer = "".join(secrets.choice(DIGITS) for _ in range(4))
    db.execute("DELETE FROM captcha WHERE created_at < now() - interval '30 minutes'")
    db.execute("INSERT INTO captcha (captcha_id, answer) VALUES (%s,%s)", (cid, answer))
    return cid


def answer_of(cid: str) -> str | None:
    row = db.one(
        f"SELECT answer FROM captcha WHERE captcha_id=%s AND NOT used AND created_at > now() - interval '{LIFETIME}'",
        (cid,),
    )
    return row["answer"] if row else None


def verify(cid: str | None, given: str | None) -> bool:
    if not cid:
        return False
    row = db.one(
        f"UPDATE captcha SET used=true WHERE captcha_id=%s AND NOT used AND created_at > now() - interval '{LIFETIME}'"
        " RETURNING answer",
        (cid,),
    )
    return bool(row) and hmac.compare_digest(row["answer"], (given or "").strip())


def render_png(answer: str) -> bytes:
    rng = secrets.SystemRandom()
    w, h = 132, 44
    img = Image.new("RGB", (w, h), (238, 245, 244))
    draw = ImageDraw.Draw(img)
    for _ in range(6):
        draw.line([(rng.randint(0, w), rng.randint(0, h)), (rng.randint(0, w), rng.randint(0, h))],
                  fill=(rng.randint(120, 190), rng.randint(150, 200), rng.randint(150, 200)), width=1)
    font = ImageFont.load_default(size=28)
    for i, ch in enumerate(answer):
        glyph = Image.new("RGBA", (34, 40), (0, 0, 0, 0))
        ImageDraw.Draw(glyph).text((6, 2), ch, font=font, fill=(11, 61, 58, 255))
        glyph = glyph.rotate(rng.uniform(-22, 22), resample=Image.Resampling.BICUBIC, expand=False)
        img.paste(glyph, (8 + i * 30 + rng.randint(-2, 2), rng.randint(0, 4)), glyph)
    for _ in range(120):
        draw.point((rng.randint(0, w - 1), rng.randint(0, h - 1)), fill=(rng.randint(90, 200),) * 3)
    img = img.filter(ImageFilter.SMOOTH)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
