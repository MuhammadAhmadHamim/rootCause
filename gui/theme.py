from __future__ import annotations

import tkinter as tk
from pathlib import Path
from typing import Any

try:
    from PIL import Image, ImageTk  # type: ignore[import-not-found]

    PIL_AVAILABLE = True
except ImportError:  # Pillow is optional: thumbnails/sprites just disappear
    Image = None
    ImageTk = None
    PIL_AVAILABLE = False


MC_PALETTE: dict[str, str] = {
    "void": "#141416",
    "stone_dark": "#3A3B3E",
    "stone_mid": "#5A5C61",
    "stone_light": "#8A8D93",
    "stone_rim": "#2B2D31",
    "slot_bg": "#232427",
    "slot_hover": "#34363B",
    "slot_active": "#4B4E54",
    "slot_border_hi": "#121214",
    "slot_border_lo": "#787B82",
    "plaque_bg": "#1A1A1D",
    "gold": "#F5C431",
    "gold_dark": "#9E7412",
    "green": "#55D65B",
    "green_dark": "#266E2B",
    "red": "#FF5555",
    "red_dark": "#7A1F1F",
    "text": "#F2F2F4",
    "muted": "#B4B7BE",
    "shadow": "#0B0B0C",
}

SOFT_FONT_FAMILY = "Trebuchet MS"
FONT_TITLE = (SOFT_FONT_FAMILY, 15, "bold")
FONT_HEADER = (SOFT_FONT_FAMILY, 11, "bold")
FONT_BODY = (SOFT_FONT_FAMILY, 10)
FONT_BODY_BOLD = (SOFT_FONT_FAMILY, 10, "bold")
FONT_SMALL = (SOFT_FONT_FAMILY, 9, "bold")
FONT_TINY = (SOFT_FONT_FAMILY, 8, "bold")

# Lighter "spark" colour drawn at the tip of the progress bar for each fill colour.
_TIP_COLORS: dict[str, str] = {
    MC_PALETTE["gold"]: "#FFF2A6",
    MC_PALETTE["green"]: "#C9FFC9",
    MC_PALETTE["red"]: "#FFC4C4",
}

_COBBLE_SHADES: tuple[str, ...] = ("#43454A", "#56595F", "#34363A", "#64676E")
_SLAB_SHADES: tuple[str, ...] = ("#8E9299", "#7C8087", "#9CA0A8")


class SpriteCache:
    """Loads and caches resized PhotoImage sprites (with graceful fallback)."""

    def __init__(self) -> None:
        self._images: dict[tuple[str, int, int], Any] = {}

    def get(self, path: str | Path | None, width: int, height: int) -> Any:
        if not path or not PIL_AVAILABLE or Image is None or ImageTk is None:
            return None
        p = Path(path)
        if not p.exists():
            return None
        key = (str(p.resolve()), width, height)
        if key not in self._images:
            try:
                resample = getattr(Image, "Resampling", Image).NEAREST
                img = Image.open(p).convert("RGBA").resize((width, height), resample)
                self._images[key] = ImageTk.PhotoImage(img)
            except Exception:  # corrupt / unsupported image: just show no sprite
                return None
        return self._images[key]


# --------------------------------------------------------------------------- #
# Drawing helpers
# --------------------------------------------------------------------------- #
def shadow_text(
    canvas: tk.Canvas,
    x: int,
    y: int,
    text: str,
    fill: str,
    font: tuple[str, int, str] | tuple[str, int],
    anchor: str = "center",
    tags: str | tuple[str, ...] = (),
    offset: int = 2,
) -> int:
    """Soft-shadowed text helper."""
    canvas.create_text(
        x + offset, y + offset, text=text, fill=MC_PALETTE["shadow"], font=font, anchor=anchor, tags=tags
    )
    return canvas.create_text(x, y, text=text, fill=fill, font=font, anchor=anchor, tags=tags)


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    radius: int = 8,
    fill: str = MC_PALETTE["stone_mid"],
    outline: str = MC_PALETTE["stone_rim"],
    width: int = 1,
    tags: str | tuple[str, ...] = (),
) -> int:
    """Draws a smooth polygon rounded rectangle on a Tkinter Canvas."""
    r = max(0, min(radius, (x2 - x1) // 2, (y2 - y1) // 2))
    if r == 0:
        return canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline, width=width, tags=tags)

    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=12, fill=fill, outline=outline, width=width, tags=tags)


def draw_stone_bevel(
    canvas: tk.Canvas,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    fill: str = MC_PALETTE["stone_mid"],
    border: int = 3,
    sunken: bool = False,
    tags: str | tuple[str, ...] = (),
    radius: int = 8,
) -> None:
    """Draws a softened rounded bevel rectangle on a Canvas."""
    hi = MC_PALETTE["slot_border_hi"] if sunken else MC_PALETTE["stone_light"]
    lo = MC_PALETTE["stone_light"] if sunken else MC_PALETTE["stone_dark"]

    draw_rounded_rect(canvas, x1, y1, x2, y2, radius=radius, fill=MC_PALETTE["stone_rim"], outline="", tags=tags)
    draw_rounded_rect(canvas, x1 + 1, y1 + 1, x2 - 1, y2 - 1, radius=max(2, radius - 1), fill=hi, outline="", tags=tags)
    draw_rounded_rect(
        canvas, x1 + border, y1 + border, x2 - 1, y2 - 1, radius=max(2, radius - 2), fill=lo, outline="", tags=tags
    )
    draw_rounded_rect(
        canvas,
        x1 + border,
        y1 + border,
        x2 - border,
        y2 - border,
        radius=max(2, radius - 2),
        fill=fill,
        outline="",
        tags=tags,
    )


def draw_cobble_slab_border(
    canvas: tk.Canvas,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    fill: str = MC_PALETTE["stone_mid"],
    rail_thickness: int = 12,
    tags: str | tuple[str, ...] = (),
) -> None:
    """Draws horizontal stone-slab rails along top/bottom with cobblestone sides and corners."""
    w = max(0, x2 - x1)
    h = max(0, y2 - y1)
    if w == 0 or h == 0:
        return

    t = max(8, min(rail_thickness, min(w, h) // 3))

    draw_rounded_rect(canvas, x1, y1, x2, y2, radius=10, fill=MC_PALETTE["stone_rim"], outline="", tags=tags)
    draw_rounded_rect(
        canvas, x1 + t, y1 + t, x2 - t, y2 - t, radius=8, fill=fill, outline=MC_PALETTE["stone_rim"], width=2, tags=tags
    )

    slab_w = 34
    course_h = max(4, t // 2)
    for rail_y, flip in ((y1, 0), (y2 - t, 1)):
        for row in range(2):
            ry1 = rail_y + row * course_h
            ry2 = rail_y + t if row == 1 else ry1 + course_h
            offset = ((row + flip) % 2) * (slab_w // 2)
            cur_x = x1 - offset
            idx = row + flip
            while cur_x < x2:
                sx1 = max(x1, cur_x)
                sx2 = min(x2, cur_x + slab_w)
                if sx2 > sx1 + 1:
                    tone = _SLAB_SHADES[idx % len(_SLAB_SHADES)]
                    draw_rounded_rect(
                        canvas,
                        sx1 + 1, ry1 + 1, sx2 - 1, ry2 - 1,
                        radius=3, fill=tone, outline=MC_PALETTE["stone_rim"], width=1, tags=tags,
                    )
                    canvas.create_line(
                        sx1 + 3, ry1 + 1, sx2 - 3, ry1 + 1, fill="#C5C9D1", width=1, tags=tags
                    )
                    canvas.create_line(
                        sx1 + 3, ry2 - 1, sx2 - 3, ry2 - 1, fill="#3D4045", width=1, tags=tags
                    )
                cur_x += slab_w
                idx += 1

    cobble_h = 16
    for rail_x, side in ((x1, 0), (x2 - t, 1)):
        cur_y = y1 + t
        idx = side
        while cur_y < y2 - t:
            cy1 = cur_y
            cy2 = min(y2 - t, cur_y + cobble_h + ((idx % 3) - 1) * 2)
            if cy2 > cy1 + 2:
                tone = _COBBLE_SHADES[idx % len(_COBBLE_SHADES)]
                draw_rounded_rect(
                    canvas,
                    rail_x + 1, cy1 + 1, rail_x + t - 1, cy2 - 1,
                    radius=3, fill=tone, outline=MC_PALETTE["stone_rim"], width=1, tags=tags,
                )
                canvas.create_line(
                    rail_x + 2, cy1 + 1, rail_x + t - 2, cy1 + 1, fill="#7E828A", width=1, tags=tags
                )
            cur_y = cy2
            idx += 1

    for cx, cy in ((x1, y1), (x2 - t, y1), (x1, y2 - t), (x2 - t, y2 - t)):
        draw_rounded_rect(
            canvas,
            cx, cy, cx + t, cy + t,
            radius=4, fill="#6C7078", outline=MC_PALETTE["stone_rim"], width=2, tags=tags,
        )
        canvas.create_rectangle(
            cx + 2, cy + 2, cx + t - 3, cy + 4, fill="#B2B7C0", outline="", tags=tags
        )


def draw_wood_bolt_strip(
    canvas: tk.Canvas,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    title: str,
    title_color: str = MC_PALETTE["gold"],
    tags: str | tuple[str, ...] = (),
) -> None:
    """Draws a rounded wooden plank header strip with two small metallic nuts/bolts on either side."""
    w = max(0, x2 - x1)
    h = max(0, y2 - y1)
    if w < 24 or h < 12:
        return

    wood_dark = "#4D311B"
    wood_mid = "#7A5230"
    wood_hi = "#9E6D43"
    wood_lo = "#3A2413"

    draw_rounded_rect(canvas, x1, y1, x2, y2, radius=7, fill=wood_mid, outline=MC_PALETTE["stone_rim"], width=2, tags=tags)
    canvas.create_line(x1 + 6, y1 + 2, x2 - 6, y1 + 2, fill=wood_hi, width=2, tags=tags)
    canvas.create_line(x1 + 6, y2 - 2, x2 - 6, y2 - 2, fill=wood_lo, width=2, tags=tags)

    seam_step = max(7, h // 3)
    sy = y1 + seam_step
    while sy < y2 - 3:
        canvas.create_line(x1 + 8, sy, x2 - 8, sy, fill=wood_dark, width=1, tags=tags)
        sy += seam_step

    bolt_r = 3
    cy = (y1 + y2) // 2
    for bx in (x1 + 12, x1 + 24, x2 - 24, x2 - 12):
        draw_rounded_rect(
            canvas, bx - bolt_r - 1, cy - bolt_r - 1, bx + bolt_r + 1, cy + bolt_r + 1,
            radius=2, fill="#27292D", outline="", tags=tags,
        )
        draw_rounded_rect(
            canvas, bx - bolt_r, cy - bolt_r, bx + bolt_r, cy + bolt_r,
            radius=2, fill="#B7BCC4", outline="#5E636B", width=1, tags=tags,
        )
        canvas.create_rectangle(bx - 1, cy - 1, bx + 1, cy + 1, fill="#5E636B", outline="", tags=tags)

    shadow_text(
        canvas,
        (x1 + x2) // 2,
        cy,
        title.upper(),
        title_color,
        FONT_HEADER,
        anchor="center",
        tags=tags,
        offset=1,
    )


# --------------------------------------------------------------------------- #
# Themed plain-Tk widgets (so every view looks the same)
# --------------------------------------------------------------------------- #
def themed_entry(
    parent: tk.Widget,
    textvariable: tk.StringVar | None = None,
    show: str = "",
    font: tuple[str, int, str] | tuple[str, int] = FONT_BODY,
    **kw: Any,
) -> tk.Entry:
    return tk.Entry(
        parent,
        textvariable=textvariable,
        show=show,
        bg=MC_PALETTE["slot_bg"],
        fg=MC_PALETTE["text"],
        insertbackground=MC_PALETTE["gold"],
        disabledbackground=MC_PALETTE["plaque_bg"],
        disabledforeground=MC_PALETTE["muted"],
        readonlybackground=MC_PALETTE["plaque_bg"],
        relief="flat",
        bd=3,
        font=font,
        highlightthickness=1,
        highlightbackground="#45484E",
        highlightcolor=MC_PALETTE["gold"],
        **kw,
    )


def themed_text(parent: tk.Widget, height: int = 4, font: Any = FONT_SMALL, **kw: Any) -> tk.Text:
    return tk.Text(
        parent,
        height=height,
        bg=MC_PALETTE["slot_bg"],
        fg=MC_PALETTE["text"],
        insertbackground=MC_PALETTE["gold"],
        relief="flat",
        bd=3,
        font=font,
        wrap="word",
        highlightthickness=1,
        highlightbackground="#45484E",
        highlightcolor=MC_PALETTE["gold"],
        **kw,
    )


def themed_listbox(parent: tk.Widget, font: Any = FONT_SMALL, **kw: Any) -> tk.Listbox:
    return tk.Listbox(
        parent,
        bg=MC_PALETTE["plaque_bg"],
        fg=MC_PALETTE["text"],
        selectbackground=MC_PALETTE["stone_light"],
        selectforeground=MC_PALETTE["gold"],
        font=font,
        bd=0,
        highlightthickness=0,
        activestyle="none",
        exportselection=False,
        **kw,
    )


def themed_scrollbar(parent: tk.Widget, command: Any) -> tk.Scrollbar:
    return tk.Scrollbar(
        parent,
        orient="vertical",
        command=command,
        bg=MC_PALETTE["stone_dark"],
        troughcolor=MC_PALETTE["plaque_bg"],
        activebackground=MC_PALETTE["stone_light"],
        relief="flat",
        bd=0,
        highlightthickness=0,
    )


def themed_check(
    parent: tk.Widget,
    text: str,
    variable: tk.BooleanVar,
    wraplength: int = 0,
) -> tk.Checkbutton:
    return tk.Checkbutton(
        parent,
        text=text,
        variable=variable,
        bg=MC_PALETTE["stone_mid"],
        fg=MC_PALETTE["text"],
        selectcolor=MC_PALETTE["slot_bg"],
        activebackground=MC_PALETTE["stone_mid"],
        activeforeground=MC_PALETTE["gold"],
        font=FONT_BODY,
        anchor="w",
        justify="left",
        wraplength=wraplength,
        highlightthickness=0,
    )


# --------------------------------------------------------------------------- #
# Panels, buttons, bars
# --------------------------------------------------------------------------- #
class PixelPanel(tk.Canvas):
    """Resizable cobblestone + stone-slab paneled frame with an optional wood-strip header."""

    def __init__(
        self,
        parent: tk.Widget,
        title: str | None = None,
        fill: str = MC_PALETTE["stone_mid"],
        pad: int = 12,
        title_color: str = MC_PALETTE["gold"],
    ) -> None:
        super().__init__(parent, bg=MC_PALETTE["void"], highlightthickness=0, bd=0)
        self._title = title
        self._fill = fill
        self._pad = pad
        self._title_color = title_color

        self.inner = tk.Frame(self, bg=fill)
        self._window_id = self.create_window(0, 0, window=self.inner, anchor="nw")
        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, event: tk.Event[tk.Misc]) -> None:
        w, h = max(event.width, 40), max(event.height, 40)
        self.delete("chrome")
        rail = 12
        draw_cobble_slab_border(
            self, 0, 0, w, h, fill=self._fill, rail_thickness=rail, tags="chrome"
        )

        inset = max(self._pad, rail + 4)
        top_offset = inset
        if self._title:
            bar_h = 30
            draw_wood_bolt_strip(
                self,
                inset,
                rail + 2,
                w - inset,
                rail + 2 + bar_h,
                title=self._title,
                title_color=self._title_color,
                tags="chrome",
            )
            top_offset = rail + 2 + bar_h + 8

        self.tag_lower("chrome")
        self.coords(self._window_id, inset, top_offset)
        self.itemconfigure(
            self._window_id,
            width=max(w - inset * 2, 20),
            height=max(h - top_offset - inset, 20),
        )


class PixelButton(tk.Frame):
    """Soft-edged inventory button/tab with depth shading, hover/press feedback, and role-lock support."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        command: Any = None,
        width: int = 160,
        height: int = 42,
        fg: str = MC_PALETTE["text"],
        bg: str = MC_PALETTE["stone_mid"],
        active_bg: str = MC_PALETTE["slot_hover"],
        font: tuple[str, int, str] = FONT_BODY_BOLD,
        tab_mode: bool = False,
    ) -> None:
        super().__init__(
            parent,
            width=int(width),
            height=int(height),
            bg=MC_PALETTE["stone_mid"] if tab_mode else MC_PALETTE["void"],
            highlightthickness=0,
            bd=0,
        )
        self.pack_propagate(False)

        self._canvas = tk.Canvas(
            self,
            width=int(width),
            height=int(height),
            bg=MC_PALETTE["stone_mid"] if tab_mode else MC_PALETTE["void"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._canvas.pack(fill="both", expand=True)

        self._text = text
        self._command = command
        self._btn_w = int(width)
        self._btn_h = int(height)
        self._base_fg = fg
        self._lock_fg = MC_PALETTE["muted"]
        self._bg = bg
        self._active_bg = active_bg
        self._font = font
        self._tab_mode = tab_mode

        self._selected = False
        self._hover = False
        self._pressed = False
        self._locked = False
        self._block_click = True

        self._redraw()
        self._canvas.bind("<Enter>", self._on_enter)
        self._canvas.bind("<Leave>", self._on_leave)
        self._canvas.bind("<ButtonPress-1>", self._on_press)
        self._canvas.bind("<ButtonRelease-1>", self._on_release)

    def set_text(self, text: str, fg: str | None = None) -> None:
        self._text = text
        if fg:
            self._base_fg = fg
        self._redraw()

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self._redraw()

    def set_locked(
        self,
        locked: bool,
        reason_fg: str = MC_PALETTE["muted"],
        block_click: bool = True,
    ) -> None:
        self._locked = locked
        self._block_click = block_click
        self._lock_fg = reason_fg
        self._canvas.configure(cursor="X_cursor" if (locked and block_click) else "hand2")
        self._redraw()

    @property
    def _blocked(self) -> bool:
        return self._locked and self._block_click

    def _redraw(self) -> None:
        if not self._canvas.winfo_exists():
            return
        c = self._canvas
        c.delete("all")
        lit = (self._hover or self._selected or self._pressed) and not self._blocked

        if self._tab_mode:
            # Stepped tab depth: recessed shadow lip, lighter top bevel, and active gold ridge.
            top_y = 2 if self._selected else 6
            bot_y = self._btn_h - 1
            tab_fill = "#70747C" if self._selected else ("#646870" if lit else "#52555B")
            lip_fill = "#3A3C41" if self._pressed else "#2F3136"
            outline_col = MC_PALETTE["gold"] if self._selected else "#858992"

            draw_rounded_rect(c, 2, top_y + 2, self._btn_w - 2, bot_y + 1, radius=9, fill=lip_fill, outline="")
            draw_rounded_rect(
                c, 2, top_y, self._btn_w - 2, bot_y - 2,
                radius=9, fill=tab_fill, outline=outline_col, width=2 if self._selected else 1,
            )
            if not self._pressed:
                c.create_line(10, top_y + 3, self._btn_w - 10, top_y + 3, fill="#A9AEB8", width=2)
            if self._selected:
                c.create_line(10, bot_y - 2, self._btn_w - 10, bot_y - 2, fill=MC_PALETTE["gold"], width=3)
            else:
                c.create_line(10, bot_y - 3, self._btn_w - 10, bot_y - 3, fill="#3B3D42", width=2)

            color = self._lock_fg if self._locked else (MC_PALETTE["gold"] if self._selected else self._base_fg)
            dy = (top_y // 2) + (1 if self._pressed else 0) - 1
            shadow_text(c, self._btn_w // 2, self._btn_h // 2 + dy, self._text, color, self._font, offset=1)
            return

        fill = self._active_bg if lit else self._bg
        sunken = self._pressed or self._selected
        draw_stone_bevel(c, 0, 0, self._btn_w, self._btn_h, fill=fill, border=3, sunken=sunken, radius=8)
        if self._selected:
            draw_rounded_rect(c, 3, 3, self._btn_w - 3, self._btn_h - 3, radius=6, fill="", outline=MC_PALETTE["gold"], width=2)
        elif self._hover and not self._blocked:
            draw_rounded_rect(c, 3, 3, self._btn_w - 3, self._btn_h - 3, radius=6, fill="", outline=MC_PALETTE["stone_light"], width=1)

        color = self._lock_fg if self._locked else self._base_fg
        dy = 1 if self._pressed else 0
        shadow_text(c, self._btn_w // 2, self._btn_h // 2 + dy, self._text, color, self._font, offset=1)

    def _on_enter(self, _e: tk.Event[tk.Misc]) -> None:
        self._hover = True
        self._redraw()

    def _on_leave(self, _e: tk.Event[tk.Misc]) -> None:
        self._hover = False
        self._pressed = False
        self._redraw()

    def _on_press(self, _e: tk.Event[tk.Misc]) -> None:
        if self._blocked:
            return
        self._pressed = True
        self._redraw()

    def _on_release(self, event: tk.Event[tk.Misc]) -> None:
        was_pressed = self._pressed
        self._pressed = False
        self._redraw()
        inside = 0 <= event.x <= self._btn_w and 0 <= event.y <= self._btn_h
        if was_pressed and inside and callable(self._command):
            self._command()


class CraftingProgressBar(tk.Canvas):
    """XP-bar style meter with rounded edges. Gold by default; green/red for status states."""

    def __init__(self, parent: tk.Widget, height: int = 24) -> None:
        super().__init__(
            parent,
            height=height,
            bg=MC_PALETTE["stone_mid"],
            highlightthickness=0,
            bd=0,
        )
        self._ratio = 0.0
        self._label = "IDLE"
        self._color = MC_PALETTE["gold"]
        self.bind("<Configure>", lambda _e: self._redraw())

    def set_progress(self, ratio: float, label: str | None = None, color: str | None = None) -> None:
        self._ratio = max(0.0, min(1.0, ratio))
        if label is not None:
            self._label = label
        self._color = color or MC_PALETTE["gold"]
        self._redraw()

    def _redraw(self) -> None:
        if not self.winfo_exists():
            return
        w = max(self.winfo_width(), 40)
        h = max(self.winfo_height(), 16)
        try:
            self.delete("all")
        except tk.TclError:
            return

        draw_rounded_rect(self, 0, 0, w, h, radius=7, fill=MC_PALETTE["slot_bg"], outline="#787B82", width=1)

        inner_w = max(0, w - 8)
        fill_w = int(inner_w * self._ratio)
        if fill_w > 0:
            draw_rounded_rect(self, 4, 4, 4 + max(8, fill_w), h - 4, radius=5, fill=self._color, outline="")
            tip_x = min(w - 6, 4 + fill_w)
            tip = _TIP_COLORS.get(self._color, "#FFF2A6")
            self.create_rectangle(tip_x - 3, 4, tip_x + 1, h - 4, fill=tip, outline="")

        shadow_text(self, w // 2, h // 2, self._label, MC_PALETTE["text"], FONT_SMALL, offset=1)


class PixelScrollFrame(tk.Frame):
    """A vertically scrollable frame. Put your widgets in `.inner`."""

    def __init__(self, parent: tk.Widget, bg: str = MC_PALETTE["stone_mid"]) -> None:
        super().__init__(parent, bg=bg)
        self._canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self._bar = themed_scrollbar(self, command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=self._bar.set)
        self._bar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self.inner = tk.Frame(self._canvas, bg=bg)
        self._win = self._canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner_configure)
        self._canvas.bind("<Configure>", self._on_canvas_configure)

        self.bind_all("<MouseWheel>", self._on_wheel, add="+")
        self.bind_all("<Button-4>", self._on_wheel, add="+")
        self.bind_all("<Button-5>", self._on_wheel, add="+")

    def _on_inner_configure(self, _e: tk.Event[tk.Misc]) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_configure(self, event: tk.Event[tk.Misc]) -> None:
        self._canvas.itemconfigure(self._win, width=event.width)

    def _pointer_inside(self) -> bool:
        try:
            x, y = self.winfo_pointerxy()
            widget = self.winfo_containing(x, y)
        except (tk.TclError, KeyError):
            return False
        while widget is not None:
            if widget is self:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _on_wheel(self, event: tk.Event[tk.Misc]) -> None:
        try:
            if not self._pointer_inside():
                return
            if self.inner.winfo_reqheight() <= self._canvas.winfo_height():
                return
            num = getattr(event, "num", None)
            if num == 4:
                step = -1
            elif num == 5:
                step = 1
            else:
                delta = getattr(event, "delta", 0)
                if delta == 0:
                    return
                step = -1 if delta > 0 else 1
            self._canvas.yview_scroll(step * 2, "units")
        except tk.TclError:
            return