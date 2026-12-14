"""What both study pages share: the site's menu, the icon, and the files they load."""
import hashlib
import shutil
from pathlib import Path

PAGE = Path(__file__).resolve().parent / "page"
ICON = ("<link rel=\"icon\" href=\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%23000'/%3E"
        "%3Cpath d='M3 9 Q17 11 27 24' stroke='%23ffb347' stroke-width='2.6' fill='none' stroke-linecap='round'/%3E%3Ccircle cx='27' cy='24' r='3.4' fill='%23fff'/%3E%3C/svg%3E\">")
LINKS = [("/", "Ride one down"), ("/?down=1", "Coming down now"), ("/log", "Re-entry log"), ("/seen", "What did I see?"), ("/air", "The air in orbit"),
         ("/sky", "The sky, layer by layer"), ("/million", "A million more"), ("/compute", "Computing in orbit"), ("/adopt", "Adopt a satellite")]
NEXT_RADIATOR = "Lay the radiator flat and debris sees 87% less of it"
SCRIPTS = ("page.css", "globe.js", "split.js", "story.js", "marks.js", "hero.js", "radiator.js")


def nav(here):
    a = "".join(f'<a href="{u}"{" aria-current=page" if u == here else ""}>{t}</a>' for u, t in LINKS)
    return f'<nav class="site-nav" aria-label="Starlitics pages">{a}<button type="button" class="contact-open">Contact</button></nav>'


def copy_assets(out, extra=""):
    """Copy scripts, styles and pictures into the site; return a version stamp made of their content."""
    texts = {n: (PAGE / n).read_text(encoding="utf-8") for n in SCRIPTS if (PAGE / n).exists()}
    ver = hashlib.sha1(("".join(texts.values()) + extra).encode()).hexdigest()[:8]
    out.mkdir(parents=True, exist_ok=True)
    for n, t in texts.items():
        (out / n).write_text(t.replace("'./globe.js'", f"'./globe.js?v={ver}'"), encoding="utf-8")
    (out / "img").mkdir(exist_ok=True)
    for f in (PAGE / "img").iterdir():
        shutil.copyfile(f, out / "img" / f.name)
    return ver
