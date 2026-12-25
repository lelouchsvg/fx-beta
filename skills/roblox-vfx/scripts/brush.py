"""Paint a texture in the pixel coordinates of a picture you are matching.

A Canvas covers a square of that picture. Every shape is given in the picture's pixels, and every colour is the
colour you SEE there: the canvas works out what to store so that it looks like that over the picture's background.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates


def spline(pts, closed=True, steps=16):
    """Catmull-Rom through the points. (x, y, 1) is a sharp corner."""
    p = [np.array(q[:2], float) for q in pts]
    sharp = [len(q) > 2 and bool(q[2]) for q in pts]
    n = len(p)
    out = []
    for i in range(n if closed else n - 1):
        a, b = i, (i + 1) % n
        prev = p[(a - 1) % n] if closed or a > 0 else p[a]
        nxt = p[(b + 1) % n] if closed or b < n - 1 else p[b]
        m1 = p[b] - p[a] if sharp[a] else (p[b] - prev) / 2
        m2 = p[b] - p[a] if sharp[b] else (nxt - p[a]) / 2
        for t in np.linspace(0, 1, steps, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append((2 * t3 - 3 * t2 + 1) * p[a] + (t3 - 2 * t2 + t) * m1
                       + (-2 * t3 + 3 * t2) * p[b] + (t3 - t2) * m2)
    if not closed:
        out.append(p[-1])
    return np.array(out)


class Canvas:
    def __init__(self, box, bg, n=1024, ss=3):
        """box = (x0, y0, side) of the square in picture pixels, bg = the picture's background colour."""
        self.box, self.n, self.ss = box, n, ss
        self.bg = np.array(bg, float)
        self.scale = n / box[2]  # texture pixels per picture pixel
        g = (np.arange(n) + 0.5) / self.scale
        self.x, self.y = np.meshgrid(g + box[0], g + box[1])
        self.rgb = np.zeros((n, n, 3))  # premultiplied
        self.a = np.zeros((n, n))

    # ------------------------------------------------------------ masks (0..1)

    def _draw(self, polys):
        m = self.n * self.ss
        im = Image.new("L", (m, m), 0)
        d = ImageDraw.Draw(im)
        for pts in polys:
            d.polygon([tuple((q - self.box[:2]) * self.scale * self.ss) for q in pts], fill=255)
        return np.asarray(im.resize((self.n, self.n), Image.BOX), float) / 255

    def shape(self, pts, blur=0.7, holes=()):
        """Closed outline. blur is the edge softness in picture pixels."""
        m = self._draw([spline(pts)])
        for h in holes:
            m = m * (1 - self._draw([spline(h)]))
        return self.blur(m, blur)

    def stroke(self, pts, widths, blur=0.7):
        """A line through pts whose full width goes through `widths` from start to end."""
        c = spline(pts, closed=False, steps=24)
        t = np.linspace(0, 1, len(c))
        w = np.interp(t, np.linspace(0, 1, len(widths)), widths) / 2
        d = np.gradient(c, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        nrm = np.stack([-d[:, 1], d[:, 0]], 1) * w[:, None]
        # one quad and one dot per step: a single outline would cut holes where a loop crosses itself
        quads = [np.array([c[k] + nrm[k], c[k + 1] + nrm[k + 1], c[k + 1] - nrm[k + 1], c[k] - nrm[k]])
                 for k in range(len(c) - 1)]
        dots = np.linspace(0, 2 * np.pi, 12, endpoint=False)
        ring = np.stack([np.cos(dots), np.sin(dots)], 1)
        quads += [c[k] + ring * w[k] for k in range(1, len(c) - 1)]
        return self.blur(self._draw(quads), blur)

    def ellipse(self, cx, cy, rx, ry, angle=0, blur=0.7):
        t = np.linspace(0, 2 * np.pi, 200)
        c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
        x, y = rx * np.cos(t), ry * np.sin(t)
        return self.blur(self._draw([np.stack([cx + x * c - y * s, cy + x * s + y * c], 1)]), blur)

    def blur(self, m, sigma):
        return gaussian_filter(m, sigma * self.scale) if sigma > 0 else m

    def wobble(self, m, amp, size, seed=0):
        """Ragged edge: displace a mask by smooth noise (amp and size in picture pixels)."""
        rng = np.random.default_rng(seed)
        cell = size * self.scale
        k = int(self.n / cell) + 3
        u = np.arange(self.n) / cell
        uu, vv = np.meshgrid(u, u)
        dx, dy = (map_coordinates(rng.random((k, k)) - 0.5, [vv, uu], order=3, mode="reflect") for _ in range(2))
        r, c = np.mgrid[0:self.n, 0:self.n].astype(float)
        a = amp * self.scale * 2
        return map_coordinates(m, [r + dy * a, c + dx * a], order=1)

    # ------------------------------------------------------------ paint

    def field(self, stops, power=3.0):
        """Smooth colour between stops [(x, y, (r, g, b)) or (x, y, (r, g, b), alpha)] -> (rgb, alpha)."""
        acc, total = np.zeros((self.n, self.n, 4)), np.zeros((self.n, self.n))
        for s in stops:
            w = 1 / (np.hypot(self.x - s[0], self.y - s[1]) ** power + 1e-3)
            acc += w[..., None] * np.array([*s[2], s[3] if len(s) > 3 else 1.0])
            total += w
        acc /= total[..., None]
        return acc[..., :3], acc[..., 3]

    def paint(self, mask, color, alpha=1.0):
        """Lay `color` (an (r,g,b) or a field) as seen over the background, through mask * alpha."""
        if isinstance(color, tuple) and len(color) == 2 and np.ndim(color[0]) == 3:
            seen, fa = color
            alpha = fa * alpha
        else:
            seen = np.broadcast_to(np.array(color, float), (self.n, self.n, 3))
        a = np.clip(mask * alpha, 0, 1)
        # what you see = src * a + under * (1 - a); "seen" is the target, so solve for src
        al = np.broadcast_to(np.asarray(alpha, float), a.shape)[..., None]
        src = np.clip(self.bg + (seen - self.bg) / np.maximum(al, 0.05), 0, 255)
        self.rgb = src * a[..., None] + self.rgb * (1 - a[..., None])
        self.a = a + self.a * (1 - a)

    def over(self, mask, color, alpha=1.0):
        """Lay an exact colour on top (for shapes painted over other paint)."""
        rgb, fa = color if np.ndim(color[0]) == 3 else (np.array(color, float), 1.0)
        a = np.clip(mask * alpha * fa, 0, 1)
        self.rgb = rgb * a[..., None] + self.rgb * (1 - a[..., None])
        self.a = a + self.a * (1 - a)

    def erase(self, mask, amount=1.0):
        k = 1 - np.clip(mask * amount, 0, 1)
        self.rgb *= k[..., None]
        self.a *= k

    # ------------------------------------------------------------ output

    def image(self):
        rgb = self.rgb / np.maximum(self.a, 1e-6)[..., None]
        # give clear pixels their neighbours' colour, so filtering never pulls in a dark fringe
        soft = gaussian_filter(self.rgb, (6, 6, 0)) / np.maximum(gaussian_filter(self.a, 6), 1e-6)[..., None]
        rgb = np.where(self.a[..., None] > 0.004, rgb, soft)
        edge = np.clip(np.minimum(np.arange(self.n), np.arange(self.n)[::-1]) / (0.07 * self.n), 0, 1)
        out = np.dstack([np.clip(rgb, 0, 255), np.clip(self.a * np.outer(edge, edge), 0, 1) * 255])
        return Image.fromarray(np.round(out).astype(np.uint8), "RGBA")

    def preview(self):
        """The canvas over its background: compare this with the picture before going near Studio."""
        a = self.a[..., None]
        return Image.fromarray(np.round(np.clip(self.rgb + self.bg * (1 - a), 0, 255)).astype(np.uint8), "RGB")


def sheet(img, u, mode, frames=4, soft=0.06, seed=3):
    """A frames x frames flipbook that draws `img` on (mode "in") or tears it away (mode "out").
    u is 0..1 over the texture: where along the motion each pixel is."""
    cell = img.width // frames
    total = frames * frames
    out = Image.new("RGBA", img.size)
    rgba = np.asarray(img, float)
    n = img.width
    rng = np.random.default_rng(seed)
    g = np.linspace(0, 23, n)
    uu, vv = np.meshgrid(g, g)
    grain = map_coordinates(rng.random((24, 24)), [vv, uu], order=3, mode="reflect")
    for i in range(total):
        p = (i + 1) / total
        if mode == "in":
            head = (1 - (1 - p) ** 2.5) * (1 + soft)
            keep = np.clip((head - u) / soft, 0, 1)
        else:
            tail = p ** 1.4 * (1 + soft) - soft
            keep = np.clip((u - tail) / soft, 0, 1)
            keep *= np.clip((grain - (p * 1.25 - 0.45)) * 9, 0, 1)
        f = rgba.copy()
        f[..., 3] *= keep
        frame = Image.fromarray(np.round(f).astype(np.uint8), "RGBA").resize((cell, cell), Image.LANCZOS)
        out.paste(frame, ((i % frames) * cell, (i // frames) * cell))
    return out


def arc_u(canvas, cx, cy, start, end):
    """u for a sweep around (cx, cy): 0 at `start` degrees, 1 at `end` (screen angles, y down, clockwise)."""
    a = np.degrees(np.arctan2(canvas.y - cy, canvas.x - cx))
    span = (end - start) % 360 or 360
    d = (a - start) % 360
    return np.where(d <= span, d / span, np.where(d - span < (360 - span) / 2, 1.0, 0.0))


def line_u(canvas, x0, y0, x1, y1):
    """u for a sweep along a straight line."""
    d = np.array([x1 - x0, y1 - y0], float)
    return np.clip(((canvas.x - x0) * d[0] + (canvas.y - y0) * d[1]) / (d @ d), 0, 1)


def to_ground(canvas, pitch, studs, center, radius, n=1024, fov=20):
    """Turn a picture-space painting of something lying on the floor into a top-down floor texture.

    The camera looks down `pitch` degrees at the middle of the canvas, `studs` across. center/radius are the
    floor shape's middle and half width in picture pixels. Returns (image, (x, z) offset in studs, emitter Size),
    projected exactly, so seen from that camera it lands on the picture again."""
    p, t = np.radians(pitch), np.tan(np.radians(fov / 2))
    d = studs / 2 / t
    eye = np.array([0, d * np.sin(p), d * np.cos(p)])
    fwd, up = -eye / d, np.array([0, np.cos(p), -np.sin(p)])
    x0, y0, side = canvas.box
    half, mx, my = side / 2, x0 + side / 2, y0 + side / 2
    ray = fwd + np.array([(center[0] - mx) / half * t, 0, 0]) + up * ((my - center[1]) / half * t)
    mid = eye - ray * eye[1] / ray[1]
    reach = radius / side * studs * 1.25
    wx, wz = np.meshgrid(mid[0] + reach - (np.arange(n) + 0.5) / n * 2 * reach,  # flat particles mirror left/right
                         mid[2] - reach + (np.arange(n) + 0.5) / n * 2 * reach)
    rel = np.stack([wx - eye[0], np.full_like(wx, -eye[1]), wz - eye[2]], -1)
    depth = rel @ fwd
    sx = mx + rel[..., 0] / (depth * t) * half
    sy = my - (rel @ up) / (depth * t) * half
    r, c = (sy - y0) * canvas.scale - 0.5, (sx - x0) * canvas.scale - 0.5
    src = np.dstack([canvas.rgb, canvas.a])
    out = np.dstack([map_coordinates(src[..., i], [r, c], order=1) for i in range(4)])
    far = np.hypot(wx - mid[0], wz - mid[2]) / reach
    out *= np.clip((1.04 - far) / 0.22, 0, 1)[..., None]
    a = out[..., 3:]
    rgb = out[..., :3] / np.maximum(a, 1e-6)
    soft = gaussian_filter(out[..., :3], (6, 6, 0)) / np.maximum(gaussian_filter(a, (6, 6, 0)), 1e-6)
    rgb = np.where(a > 0.004, rgb, soft)
    im = Image.fromarray(np.round(np.dstack([np.clip(rgb, 0, 255), np.clip(a, 0, 1) * 255])).astype(np.uint8), "RGBA")
    return im, (mid[0], mid[2]), reach
