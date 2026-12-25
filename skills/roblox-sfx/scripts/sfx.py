"""Game sound effects layered from real CC0 recordings. No oscillators, no noise generators.

  python sfx.py search "glass chime"                CC0 recordings on Freesound: id, downloads, title
  python sfx.py fetch recipes/*.json                download the recordings the recipes name (licence checked per page)
  python sfx.py scan sfx_src                        where each recording starts and peaks, and which bands it fills
  python sfx.py build recipes/*.json -o out         render (--variants 3 for takes that differ slightly)
  python sfx.py check out/*.ogg                     peak, clicks at the ends, mono loss
  python sfx.py credits recipes/*.json -o CREDITS.md
  python sfx.py selftest

Recipe: {"length": 1.2, "reverb": {"src": id, "wet": -14}, "layers": [{...}]}
Layer:  src (Freesound id), cut [from, to] s of the source, at (s in the result), align "start" | "peak"
        (which point of the cut lands on `at`), gain (dB), semitones, hp, lp (Hz), fade [in, out] s,
        reverse, notes [[at, semitones, gain], ...] (the same hit played several times: arpeggios, sparkles)
Whole:  length, reverb, release, hp (Hz), env [[s, dB], ...], level (dB after the limiter)
Needs numpy and ffmpeg.
"""
import argparse, glob, html, json, os, re, subprocess, sys, urllib.parse, urllib.request

import numpy as np

SR = 48000
SOURCES = os.environ.get("SFX_SOURCES", "sfx_src")  # several folders: separate with os.pathsep


# ------------------------------------------------------------------ editing recordings
def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


def save(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    codec = ["-c:a", "libvorbis", "-q:a", "6"] if path.endswith(".ogg") else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-", *codec, path],
                   input=pcm, check=True)


def db(v):
    return 10 ** (v / 20)


def fade(x, i=0.004, o=0.03):
    x = x.copy()
    n, m = min(int(i * SR), len(x)), min(int(o * SR), len(x))
    if n:
        x[:n] *= (np.sin(np.linspace(0, np.pi / 2, n)) ** 2)[:, None]
    if m:
        x[-m:] *= (np.cos(np.linspace(0, np.pi / 2, m)) ** 2)[:, None]
    return x


def eq(x, points):
    """points [(hz, dB), ...]: a smooth zero-phase curve."""
    size = 1 << int(np.ceil(np.log2(len(x) + SR // 4)))
    f = np.fft.rfftfreq(size, 1 / SR)
    points = sorted(points)
    gain = np.interp(np.log2(np.maximum(f, 8)), [np.log2(a) for a, _ in points], [b for _, b in points])
    return np.fft.irfft(np.fft.rfft(x, size, axis=0) * db(gain)[:, None], size, axis=0)[:len(x)]


def highpass(x, f):
    return eq(x, [(f / 4, -60), (f / 2, -24), (f, -3), (f * 1.5, 0)])


def lowpass(x, f):
    return eq(x, [(f / 1.5, 0), (f, -3), (f * 2, -24), (f * 4, -60)])


def pitch(x, semitones):
    """Tape style: higher is also shorter."""
    speed = 2 ** (semitones / 12)
    at = np.arange(int(len(x) / speed)) * speed
    return np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)


def normalize(x, peak=-1.0):
    return x * db(peak) / max(np.abs(x).max(), 1e-9)


def anchor(x, how):
    """The sample that should land on `at`: where the sound starts, or where it is loudest."""
    hop = 240
    mono = np.abs(x).max(1)
    rms = np.sqrt((mono[:len(mono) // hop * hop].reshape(-1, hop) ** 2).mean(1))
    if not len(rms):
        return 0
    return int(rms.argmax() * hop) if how == "peak" else int(np.argmax(rms > rms.max() * 0.1) * hop)


def compress(x, thr=-12.0, ratio=2.5, attack=0.004, release=0.12):
    hop = 48
    level = 20 * np.log10(np.maximum(np.abs(x).max(1), 1e-6))
    level = level[:len(level) // hop * hop].reshape(-1, hop).max(1)
    state, out = 0.0, []
    ka, kr = np.exp(-hop / SR / attack), np.exp(-hop / SR / release)
    for target in np.minimum(0, (thr - level) * (1 - 1 / ratio)):
        k = ka if target < state else kr
        state = k * state + (1 - k) * target
        out.append(state)
    return x * db(np.interp(np.arange(len(x)), np.arange(len(out)) * hop, out))[:, None]


def limit(x, ceiling=-1.2):
    n = int(0.003 * SR)
    peak = np.abs(x).max(1)
    around = np.lib.stride_tricks.sliding_window_view(np.pad(peak, (n, n)), 2 * n + 1).max(1)
    gain = np.minimum(1, db(ceiling) / np.maximum(around, 1e-9))
    gain = np.convolve(np.pad(gain, (n // 2, n - 1 - n // 2), "edge"), np.ones(n) / n, "valid")
    return x * gain[:, None]


def reverb(x, tail, wet):
    """Space borrowed from a recorded decay: convolve with it and mix underneath."""
    ir = fade(highpass(tail[anchor(tail, "peak"):][:int(1.6 * SR)], 250), 0.001, 0.8)
    size = 1 << int(np.ceil(np.log2(len(x) + len(ir))))
    y = np.fft.irfft(np.fft.rfft(x, size, axis=0) * np.fft.rfft(ir, size, axis=0), size, axis=0)[:len(x)]
    return x + normalize(y, 20 * np.log10(np.abs(x).max() + 1e-9)) * db(wet)


# ------------------------------------------------------------------ recipes
def find(sound_id):
    for folder in SOURCES.split(os.pathsep):
        for name in (f"{sound_id}.*", f"{sound_id}_*"):
            hits = [p for p in glob.glob(os.path.join(folder, name)) if p.endswith((".ogg", ".wav", ".mp3", ".flac"))]
            if hits:
                return hits[0]
    sys.exit(f"recording {sound_id} not found in {SOURCES}: run  python sfx.py fetch <recipe>")


def render(recipe, rng=None, load=lambda i: decode(find(i))):
    out = np.zeros((int(recipe["length"] * SR), 2))
    for layer in recipe["layers"]:
        src = load(layer["src"])
        a, b = layer.get("cut", [0, None])
        src = src[int(a * SR):None if b is None else int(b * SR)]
        for at, semi, gain in layer.get("notes", [[layer.get("at", 0), 0, 0]]):
            semi += layer.get("semitones", 0)
            gain += layer.get("gain", 0)
            if rng is not None:
                semi, gain = semi + rng.uniform(-0.3, 0.3), gain + rng.uniform(-1.5, 1.5)
                at = max(at + rng.uniform(-0.008, 0.008), 0)
            x = pitch(src, semi)
            if layer.get("reverse"):
                x = x[::-1]
            if "hp" in layer:
                x = highpass(x, layer["hp"])
            if "lp" in layer:
                x = lowpass(x, layer["lp"])
            start = int(at * SR) - anchor(x, layer.get("align", "start"))
            # fade after cutting so neither end of a layer clicks
            x = x[max(-start, 0):][:len(out) - max(start, 0)]
            x = normalize(fade(x, *layer.get("fade", [0.003, 0.05])), 0) * db(gain)
            out[max(start, 0):max(start, 0) + len(x)] += x
    if "reverb" in recipe:
        out = reverb(out, load(recipe["reverb"]["src"]), recipe["reverb"]["wet"])
    out = normalize(compress(normalize(highpass(out, recipe.get("hp", 28)), 0)), 0)
    if "env" in recipe:  # [[s, dB], ...]: the shape of the whole sound (a swell, a die-away)
        t, gain = zip(*recipe["env"])
        out = out * db(np.interp(np.arange(len(out)) / SR, t, gain))[:, None]
    return fade(limit(out), 0.002, recipe.get("release", 0.25)) * db(recipe.get("level", 0))


def problems(x):
    mono = x.mean(1)
    loss = 20 * np.log10(np.sqrt((mono ** 2).mean()) / np.sqrt((x ** 2).mean()) + 1e-9)
    found = []
    if np.abs(x).max() > db(-0.5):
        found.append("too hot")
    if max(np.abs(x[:8]).max(), np.abs(x[-8:]).max()) > 0.02:
        found.append("click at an end")
    if loss < -4:
        found.append("weak in mono")
    return found


# ------------------------------------------------------------------ Freesound
def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(request, timeout=30).read()


def sound_page(sound_id):
    """Title, author and preview address, only if the sound's own page says CC0."""
    page = get(f"https://freesound.org/s/{sound_id}/").decode("utf8", "ignore")
    licence = re.search(r"creativecommons\.org/(publicdomain/zero|licenses/[a-z-]+)/[\d.]+", page)
    if not licence or "publicdomain/zero" not in licence[0]:
        sys.exit(f"{sound_id}: not CC0 ({licence and licence[0]}), refusing")
    preview = re.search(rf'https://cdn\.freesound\.org/previews/\d+/{sound_id}_\d+-[lh]q\.ogg', page)
    if not preview:
        sys.exit(f"{sound_id}: no preview found on the page")
    title = re.search(r'<meta property="og:title" content="([^"]*)"', page)
    author = re.search(r"/people/([^/\"]+)/sounds/", page)
    return {"title": html.unescape(title[1]) if title else str(sound_id), "author": author[1] if author else "?",
            "page": f"https://freesound.org/s/{sound_id}/", "licence": "CC0",
            "preview": preview[0].replace("-lq.", "-hq.")}


def ids(recipes):
    found = []
    for path in recipes:
        with open(path, encoding="utf8") as f:
            recipe = json.load(f)
        found += [layer["src"] for layer in recipe["layers"]]
        if "reverb" in recipe:
            found.append(recipe["reverb"]["src"])
    return sorted(set(found))


def selftest():
    t = np.arange(SR // 2) / SR
    click = np.zeros((SR // 2, 2))
    click[SR // 10:] = (np.exp(-t[:SR // 2 - SR // 10] * 30) * np.sin(2 * np.pi * 900 * t[:SR // 2 - SR // 10]))[:, None]
    assert abs(anchor(click, "start") - SR // 10) <= 480
    assert abs(len(pitch(click, 12)) - len(click) // 2) <= 1
    out = render({"length": 1, "layers": [{"src": 1, "at": 0.3}, {"src": 1, "notes": [[0.6, 7, -6]]}]}, load=lambda i: click)
    assert len(out) == SR and np.abs(out).max() <= db(-1.1) and not problems(out), problems(out)
    assert abs(anchor(out, "start") - 0.3 * SR) <= 480, "the first hit should start at 0.3 s"
    print("ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices="search fetch scan build check credits selftest".split())
    ap.add_argument("args", nargs="*")
    ap.add_argument("-o", "--out")
    ap.add_argument("--variants", type=int, default=1)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    files = [f for pattern in a.args for f in sorted(glob.glob(pattern)) or [pattern]]

    if a.command == "selftest":
        selftest()
    elif a.command == "search":
        query = {"q": " ".join(a.args), "f": 'license:"Creative Commons 0" duration:[0.2 TO 30]', "s": "Rating (highest first)"}
        page = get("https://freesound.org/search/?" + urllib.parse.urlencode(query)).decode("utf8", "ignore")
        for block in page.split('data-sound-id="')[1:]:
            field = lambda name: (re.search(name + r'="([^"]*)"', block) or [0, ""])[1]
            print(f"{block.split(chr(34))[0]:>8}  {field('data-num-downloads'):>6}  {html.unescape(field('data-title'))}")
    elif a.command == "fetch":
        folder = a.out or SOURCES.split(os.pathsep)[0]
        os.makedirs(folder, exist_ok=True)
        for i in ids(files):
            path = os.path.join(folder, f"{i}.ogg")
            if not os.path.exists(path):
                info = sound_page(i)
                with open(path, "wb") as f:
                    f.write(get(info["preview"]))
                print("got", i, info["title"], "by", info["author"])
    elif a.command == "scan":
        for path in sorted(p for d in a.args for p in glob.glob(os.path.join(d, "*")) if p.endswith((".ogg", ".wav", ".mp3", ".flac"))):
            x = decode(path)
            mono = x.mean(1)
            spectrum = np.abs(np.fft.rfft(mono)) ** 2
            f = np.fft.rfftfreq(len(mono), 1 / SR)
            bands = [10 * np.log10(spectrum[(f >= lo) & (f < hi)].sum() / (spectrum.sum() + 1e-12) + 1e-9)
                     for lo, hi in ((20, 80), (80, 300), (300, 1200), (1200, 5000), (5000, 16000))]
            print(f"{os.path.basename(path)[:40]:<40} {len(x) / SR:5.1f}s starts {anchor(x, 'start') / SR:5.2f} "
                  f"peaks {anchor(x, 'peak') / SR:5.2f} | " + " ".join(f"{b:3.0f}" for b in bands))
    elif a.command == "build":
        folder = a.out or "out"
        os.makedirs(folder, exist_ok=True)
        for path in files:
            with open(path, encoding="utf8") as f:
                recipe = json.load(f)
            name = os.path.splitext(os.path.basename(path))[0]
            for take in range(a.variants):
                x = render(recipe, np.random.default_rng(take) if take else None)
                out = os.path.join(folder, name + (f"_{take + 1}" if a.variants > 1 else "") + ".ogg")
                save(out, x)
                print(out, f"{len(x) / SR:.2f}s", ", ".join(problems(x)) or "clean")
    elif a.command == "check":
        for path in files:
            x = decode(path)
            print(path, f"{len(x) / SR:.2f}s peak {20 * np.log10(np.abs(x).max() + 1e-9):.1f} dB", ", ".join(problems(x)) or "clean")
    elif a.command == "credits":
        lines = ["# Sound sources", "", "Every recording is CC0 (public domain). Credit is not required; it is given anyway.", ""]
        for i in ids(files):
            info = sound_page(i)
            lines.append(f"- [{info['title']}]({info['page']}) by {info['author']}")
            print(lines[-1])
        with open(a.out or "CREDITS.md", "w", encoding="utf8") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
