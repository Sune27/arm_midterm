"""Light desktop theme with cached button states and fixed-size card corners."""

from time import monotonic
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk


WHITE = "#ffffff"
PAGE = "#f6f8fc"
INK = "#192944"
MUTED = "#576983"
LINE = "#dce4ef"
SOFT = "#edf1f8"
PRIMARY = "#3456c9"
TEAL = "#077563"
MINT = "#e5f6ee"
RED = "#a32c3f"
PINK = "#fff0f1"
FONT = "Segoe UI"


def rounded_shape(fill, edge, radius, surround, focus=False, width=120, height=36):
    scale = 4
    image = Image.new("RGB", (width * scale, height * scale), surround)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, image.width - 1, image.height - 1), radius * scale,
                           fill=fill, outline=edge, width=scale * (2 if focus else 1))
    return image.resize((width, height), Image.Resampling.LANCZOS)


# ttk user states select a cached frame without changing a widget's style or geometry.
HOVER_STATES = [tuple(("user" if level & (1 << bit) else "!user") + str(bit + 1)
                      for bit in range(3)) for level in range(8)]


class HoverButton(ttk.Button):
    def __init__(self, parent, **options):
        super().__init__(parent, **options)
        self.level = self.target = 0
        self.job = None
        self.bind("<Enter>", lambda _: self.fade_to(7))
        self.bind("<Leave>", lambda _: self.fade_to(0))
        self.bind("<Destroy>", lambda _: self.cancel_fade())

    def cancel_fade(self):
        if self.job is not None:
            self.after_cancel(self.job)
            self.job = None

    def fade_to(self, target):
        self.cancel_fade()
        self.start_level, self.target = self.level, target
        self.start_time = monotonic()
        if self.level != target:
            self._advance()

    def _advance(self):
        self.job = None
        elapsed = monotonic() - self.start_time
        steps = min(abs(self.target - self.start_level), 1 + int(elapsed / 0.016))
        level = self.start_level + (steps if self.target > self.start_level else -steps)
        if level != self.level:
            self.state(HOVER_STATES[level])
            self.level = level
        if level != self.target:
            self.job = self.after(16, self._advance)


class DesktopTheme:
    def __init__(self, root):
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self.images = []
        self.corners = {}
        self.icons = {}
        self.root = root
        # Each palette lists resting, hover, pressed, border, and text colors.
        palettes = {
            "Neutral": (WHITE, "#eef3fc", "#dfe8fb", "#cdd8e8", INK),
            "Primary": (PRIMARY, "#2948b7", "#203b9b", PRIMARY, WHITE),
            "Accent": ("#edf1ff", "#dfe7ff", "#cedaff", "#d8e1fc", "#304eac"),
            "Danger": (PINK, "#ffe0e4", "#ffc6ce", "#efc7cf", RED),
            "Selected": (MINT, "#d6f0e3", "#c2e7d5", "#b7dfce", TEAL),
        }
        for role, (base, hover, press, edge, ink) in palettes.items():
            element = f"{role}.surface"
            radius = 12
            def tile(color, border, focus=False):
                return self.tile(color, border, radius, WHITE, focus)
            states = [("disabled", tile("#f0f3f7", "#e2e7ee")), ("pressed", tile(press, edge))]
            for level, mask in enumerate(HOVER_STATES):
                # A short ease-out transition. Only the button under the pointer animates.
                fraction = 1 - (1 - level / 7) ** 2
                rgb = tuple(round(int(base[i:i+2], 16) * (1-fraction) + int(hover[i:i+2], 16) * fraction)
                            for i in (1, 3, 5))
                shade = "#%02x%02x%02x" % rgb
                states.append(("focus", *mask, tile(shade, "#7793e4", True)))
                if level:
                    states.append((*mask, tile(shade, edge)))
            self.style.element_create(
                element, "image", tile(base, edge), *states,
                border=radius + 1, padding=0, width=28, height=28, sticky="nsew")
            for compact in (False, True):
                name = ("Small." if compact else "") + role + ".TButton"
                self.style.layout(name, [(element, {"sticky": "nswe", "children": [
                    ("Button.padding", {"sticky": "nswe", "children": [
                        ("Button.label", {"sticky": "nswe"})]})]})])
                pad = (3, 1, 3, 1) if compact else (12, 6, 12, 6)
                self.style.configure(name, font=(FONT, 10, "bold"), foreground=ink, padding=pad,
                                     anchor="center", relief="flat", borderwidth=0)
                self.style.map(name, foreground=[("disabled", "#728197")],
                               padding=[("pressed", (pad[0], pad[1]+1, pad[2], pad[3]-1))])
        self.style.configure("TCombobox", padding=(8, 5), arrowsize=13, bordercolor=LINE,
                             lightcolor=WHITE, darkcolor=WHITE, arrowcolor=MUTED)
        self.style.map("TCombobox", fieldbackground=[("readonly", WHITE)],
                       foreground=[("readonly", INK)], selectbackground=[("readonly", WHITE)],
                       selectforeground=[("readonly", INK)], bordercolor=[("focus", PRIMARY)])
        self.style.configure("TEntry", padding=(8, 5), bordercolor=LINE, lightcolor=WHITE, darkcolor=WHITE)
        self.style.map("TEntry", bordercolor=[("focus", PRIMARY)])
        self.style.configure("Vertical.TScrollbar", arrowsize=10, troughcolor=PAGE, background=LINE,
                             bordercolor=PAGE, lightcolor=LINE, darkcolor=LINE)
        self._style_workspace_tabs()
        root.option_add("*TCombobox*Listbox.font", (FONT, 10))

    def _style_workspace_tabs(self):
        self.style.configure("Workspace.TNotebook", background=WHITE, borderwidth=0,
                             tabmargins=(18, 2, 0, 8))
        tab = "Workspace.TNotebook.Tab"
        self.style.configure(tab, font=(FONT, 11, "bold"), foreground=MUTED, padding=(18, 7))
        self.style.map(tab, expand=[("selected", (0, 0, 0, 0))],
                       padding=[("selected", (18, 7))],
                       foreground=[("selected", WHITE), ("active", PRIMARY)])

        def surface(fill, edge, focused=False):
            face = rounded_shape(fill, edge, 13, WHITE, focused, width=168, height=38)
            # Transparent-looking gutters keep adjacent tabs separated at every width.
            strip = Image.new("RGB", (174, 42), WHITE)
            strip.paste(face, (3, 2))
            photo = ImageTk.PhotoImage(strip, master=self.root)
            self.images.append(photo)
            return photo

        self.style.element_create(
            "Workspace.surface", "image", surface(PAGE, LINE),
            ("selected", "focus", surface("#243c78", "#839ef3", True)),
            ("selected", "active", surface("#304b91", "#304b91")),
            ("selected", surface("#243c78", "#243c78")),
            ("active", surface("#eaf0ff", "#b9cafa")),
            border=(18, 16), width=42, height=42, padding=0, sticky="nswe")
        self.style.layout(tab, [("Workspace.surface", {"sticky": "nswe", "children": [
            ("Notebook.padding", {"sticky": "nswe", "children": [
                ("Notebook.label", {"sticky": ""})]})]})])

    def tile(self, fill, edge, radius, surround, focus=False):
        image = ImageTk.PhotoImage(rounded_shape(fill, edge, radius, surround, focus), master=self.root)
        self.images.append(image)
        return image

    def card(self, parent, sensor=False):
        fill, edge = ("#f0faf6", "#cfe7db") if sensor else (WHITE, LINE)
        panel = tk.Frame(parent, bg=fill, highlightthickness=1, highlightbackground=edge,
                         padx=16, pady=12)
        panel.surface = fill
        # A native solid fill repaints in one operation. Tile only the four corners.
        if fill not in self.corners:
            shape = rounded_shape(fill, edge, 15, PAGE, width=32, height=32)
            self.corners[fill] = [ImageTk.PhotoImage(shape.crop((x, y, x+16, y+16)), master=self.root)
                                  for x, y in ((0, 0), (16, 0), (0, 16), (16, 16))]
        for image, (x, y, anchor) in zip(self.corners[fill], ((0, 0, "nw"), (1, 0, "ne"),
                                                              (0, 1, "sw"), (1, 1, "se"))):
            corner = tk.Label(panel, image=image, borderwidth=0, highlightthickness=0)
            corner.place(relx=x, rely=y, anchor=anchor, bordermode="outside")
        return panel

    def icon(self, name, color):
        key = (name, color)
        if key in self.icons:
            return self.icons[key]
        # Draw on a 24-unit grid, then supersample the small interface glyph.
        size = 4
        image = Image.new("RGBA", (24 * size, 24 * size))
        draw = ImageDraw.Draw(image)
        paths = {
            "controls": [[(2, 7), (9, 7)], [(15, 7), (22, 7)], [(2, 17), (4, 17)],
                         [(10, 17), (22, 17)]],
            "camera": [[(2, 8), (6, 8), (8, 5), (15, 5), (17, 8), (22, 8),
                        (22, 20), (2, 20), (2, 8)]],
            "home": [[(2, 11), (12, 3), (22, 11)], [(5, 10), (5, 21), (10, 21),
                      (10, 14), (14, 14), (14, 21), (19, 21), (19, 10)]],
            "plug": [[(8, 2), (8, 8)], [(16, 2), (16, 8)], [(5, 8), (19, 8),
                      (19, 12), (15, 16), (9, 16), (5, 12), (5, 8)], [(12, 17), (12, 22)]],
            "status": [[(2, 13), (7, 13), (10, 5), (14, 19), (17, 11), (22, 11)]],
            "stop": [[(8, 2), (16, 2), (22, 8), (22, 16), (16, 22), (8, 22),
                      (2, 16), (2, 8), (8, 2)], [(12, 6), (12, 14)], [(12, 16), (12, 18)]],
            "play": [[(6, 3), (20, 12), (6, 21), (6, 3)]],
            "save": [[(3, 3), (17, 3), (21, 7), (21, 21), (3, 21), (3, 3)],
                     [(7, 3), (7, 10), (16, 10), (16, 3)], [(7, 21), (7, 15), (17, 15), (17, 21)]],
        }
        for path in paths[name]:
            draw.line([(x * size, y * size) for x, y in path], fill=color, width=2 * size, joint="curve")
        rings = {"controls": [(9, 4, 15, 10), (4, 14, 10, 20)], "camera": [(8, 10, 16, 18)]}
        for box in rings.get(name, ()):
            draw.ellipse(tuple(v * size for v in box), outline=color, width=2 * size)
        icon = ImageTk.PhotoImage(image.resize((16, 16), Image.Resampling.LANCZOS), master=self.root)
        self.icons[key] = icon
        return icon


def button(parent, text, command, role="Neutral", compact=False):
    style = ("Small." if compact else "") + role + ".TButton"
    return HoverButton(parent, text=text, command=command, style=style, width=2 if compact else 0,
                      cursor="hand2", takefocus=True)


def label(parent, text="", size=10, color=INK, bold=False, **options):
    bg = parent.surface if hasattr(parent, "surface") else parent["bg"]
    return tk.Label(parent, text=text, fg=color, bg=bg, anchor="w",
                    font=(FONT, size, "bold" if bold else "normal"), **options)
