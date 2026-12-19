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
    "stone_rim": "#18181A",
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

FONT_TITLE = ("Courier New", 15, "bold")
FONT_HEADER = ("Courier New", 11, "bold")
FONT_BODY = ("Courier New", 10)
FONT_BODY_BOLD = ("Courier New", 10, "bold")
FONT_SMALL = ("Courier New", 9, "bold")
FONT_TINY = ("Courier New", 8, "bold")

# Lighter "spark" colour drawn at the tip of the progress bar for each fill colour.
_TIP_COLORS: dict[str, str] = {
    MC_PALETTE["gold"]: "#FFF2A6",
    MC_PALETTE["green"]: "#C9FFC9",
    MC_PALETTE["red"]: "#FFC4C4",
}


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
    """Minecraft-style text with a dark drop shadow."""
    canvas.create_text(
        x + offset, y + offset, text=text, fill=MC_PALETTE["shadow"], font=font, anchor=anchor, tags=tags
    )
    return canvas.create_text(x, y, text=text, fill=fill, font=font, anchor=anchor, tags=tags)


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
) -> None:
    """Draws a crisp Minecraft-style stepped bevel rectangle on a Canvas."""
    hi = MC_PALETTE["slot_border_hi"] if sunken else MC_PALETTE["stone_light"]
    lo = MC_PALETTE["stone_light"] if sunken else MC_PALETTE["stone_dark"]

    canvas.create_rectangle(x1, y1, x2, y2, fill=MC_PALETTE["stone_rim"], outline="", tags=tags)
    canvas.create_rectangle(x1 + 1, y1 + 1, x2 - 1, y2 - 1, fill=hi, outline="", tags=tags)
    canvas.create_rectangle(x1 + border, y1 + border, x2 - 1, y2 - 1, fill=lo, outline="", tags=tags)
    canvas.create_rectangle(
        x1 + border, y1 + border, x2 - border, y2 - border, fill=fill, outline="", tags=tags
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
        relief="sunken",
        bd=3,
        font=font,
        highlightthickness=0,
        **kw,
    )


def themed_text(parent: tk.Widget, height: int = 4, font: Any = FONT_SMALL, **kw: Any) -> tk.Text:
    return tk.Text(
        parent,
        height=height,
        bg=MC_PALETTE["slot_bg"],
        fg=MC_PALETTE["text"],
        insertbackground=MC_PALETTE["gold"],
        relief="sunken",
        bd=3,
        font=font,
        wrap="word",
        highlightthickness=0,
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
        exportselection=False,  # several listboxes can keep their own selection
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
    """Resizable stone-beveled panel with an optional gold header bar."""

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
        self.delete("chrome")  # redraw cleanly instead of stacking items on every resize
        draw_stone_bevel(self, 0, 0, w, h, fill=self._fill, border=4, sunken=False, tags="chrome")

        top_offset = self._pad
        if self._title:
            bar_h = 28
            self.create_rectangle(
                6, 6, w - 6, 6 + bar_h,
                fill=MC_PALETTE["plaque_bg"],
                outline=MC_PALETTE["stone_rim"],
                tags="chrome",
            )
            shadow_text(
                self, 14, 6 + bar_h // 2, self._title.upper(), self._title_color,
                FONT_HEADER, anchor="w", tags="chrome", offset=1,
            )
            top_offset = 6 + bar_h + 8

        self.tag_lower("chrome")
        self.coords(self._window_id, self._pad, top_offset)
        self.itemconfigure(
            self._window_id,
            width=max(w - self._pad * 2, 20),
            height=max(h - top_offset - self._pad, 20),
        )


class PixelButton(tk.Frame):
    """Chunky inventory-style button with hover/press feedback and role-lock support."""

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
    ) -> None:
        super().__init__(
            parent,
            width=int(width),
            height=int(height),
            bg=MC_PALETTE["void"],
            highlightthickness=0,
            bd=0,
        )
        self.pack_propagate(False)

        self._canvas = tk.Canvas(
            self,
            width=int(width),
            height=int(height),
            bg=MC_PALETTE["void"],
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
        fill = self._active_bg if lit else self._bg
        sunken = self._pressed or self._selected
        draw_stone_bevel(c, 0, 0, self._btn_w, self._btn_h, fill=fill, border=3, sunken=sunken)
        if self._selected:
            c.create_rectangle(3, 3, self._btn_w - 3, self._btn_h - 3, outline=MC_PALETTE["gold"], width=2)
        elif self._hover and not self._blocked:
            c.create_rectangle(3, 3, self._btn_w - 3, self._btn_h - 3, outline=MC_PALETTE["stone_light"], width=1)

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
    """XP-bar style meter. Gold by default; pass green/red for verified/failed states."""

    def __init__(self, parent: tk.Widget, height: int = 24) -> None:
        super().__init__(
            parent,
            height=height,
            bg=MC_PALETTE["slot_bg"],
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

        draw_stone_bevel(self, 0, 0, w, h, fill=MC_PALETTE["slot_bg"], border=2, sunken=True)

        inner_w = max(0, w - 8)
        fill_w = int(inner_w * self._ratio)
        if fill_w > 0:
            self.create_rectangle(4, 4, 4 + fill_w, h - 4, fill=self._color, outline="")
            tip_x = min(w - 6, 4 + fill_w)
            tip = _TIP_COLORS.get(self._color, "#FFF2A6")
            self.create_rectangle(tip_x - 4, 3, tip_x + 2, h - 3, fill=tip, outline="")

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

        # bind_all + a pointer check, because <Enter>/<Leave> fire when moving onto child widgets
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
                return  # nothing to scroll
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
            return  # widget already destroyed