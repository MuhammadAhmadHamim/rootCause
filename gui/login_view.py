from __future__ import annotations

import tkinter as tk
from typing import Callable

from gui.theme import (
    FONT_BODY_BOLD,
    FONT_SMALL,
    FONT_TITLE,
    MC_PALETTE,
    PixelButton,
    PixelPanel,
    SpriteCache,
    themed_entry,
)

DEMO_ACCOUNTS: dict[str, tuple[str, str]] = {
    "admin": ("admin", "admin"),
    "farmer": ("farmer", "farmer"),
}


class LoginView(tk.Frame):
    """Sign-in screen.

    authenticate(username, password) -> (username, role) on success, None on failure.
    Wire your db/auth.py verification into that callback (see CropExpertApp).
    """

    def __init__(
        self,
        parent: tk.Widget,
        on_authenticated: Callable[[str, str], None],
        authenticate: Callable[[str, str], tuple[str, str] | None] | None = None,
        allow_demo: bool = True,
        sprites: SpriteCache | None = None,
    ) -> None:
        super().__init__(parent, bg=MC_PALETTE["stone_mid"])
        self.on_authenticated = on_authenticated
        self.authenticate = authenticate
        self.allow_demo = allow_demo and authenticate is None
        self.sprites = sprites or SpriteCache()

        panel = PixelPanel(self, title="Knowledge Base Sign-In", fill=MC_PALETTE["stone_mid"], pad=24)
        panel.place(relx=0.5, rely=0.5, anchor="center", width=500, height=470)
        inner = panel.inner

        tk.Label(
            inner,
            text="PLAYER / AGRONOMIST AUTH",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["gold"],
            font=FONT_TITLE,
        ).pack(anchor="w", pady=(0, 4))

        tk.Label(
            inner,
            text="Use Farmer mode for diagnosis or sign in as Admin to unlock rule edits.",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["text"],
            font=FONT_SMALL,
            wraplength=440,
            justify="left",
        ).pack(anchor="w", pady=(0, 12))

        tk.Label(inner, text="Username", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["text"], font=FONT_BODY_BOLD).pack(anchor="w")
        self.user_entry = themed_entry(inner)
        self.user_entry.pack(fill="x", pady=(4, 10), ipady=5)

        tk.Label(inner, text="Password", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["text"], font=FONT_BODY_BOLD).pack(anchor="w")
        self.pass_entry = themed_entry(inner, show="*")
        self.pass_entry.pack(fill="x", pady=(4, 8), ipady=5)

        self.status_lbl = tk.Label(inner, text="", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["red"], font=FONT_SMALL)
        self.status_lbl.pack(anchor="w", pady=(0, 8))

        btn_row = tk.Frame(inner, bg=MC_PALETTE["stone_mid"])
        btn_row.pack(fill="x")
        PixelButton(
            btn_row, text="SIGN IN", command=self._submit, width=205, height=42, fg=MC_PALETTE["green"]
        ).pack(side="left", padx=(0, 8))
        PixelButton(
            btn_row,
            text="FARMER MODE",
            command=lambda: self.on_authenticated("Field Guest", "farmer"),
            width=205,
            height=42,
            fg=MC_PALETTE["gold"],
        ).pack(side="right")

        lock_box = tk.Frame(
            inner,
            bg=MC_PALETTE["plaque_bg"],
            highlightbackground=MC_PALETTE["red"],
            highlightthickness=2,
            padx=12,
            pady=10,
        )
        lock_box.pack(fill="x", pady=(14, 0))
        tk.Label(
            lock_box,
            text="* Admin Settings & Rule Manager are not available for the current user unless authenticated as admin.",
            bg=MC_PALETTE["plaque_bg"],
            fg=MC_PALETTE["red"],
            font=FONT_SMALL,
            wraplength=410,
            justify="left",
        ).pack(anchor="w")

        if self.allow_demo:
            tk.Label(
                inner,
                text="DEMO MODE: admin/admin or farmer/farmer. Wire real auth before submission.",
                bg=MC_PALETTE["stone_mid"],
                fg=MC_PALETTE["gold"],
                font=FONT_SMALL,
                wraplength=440,
                justify="left",
            ).pack(anchor="w", pady=(8, 0))

        self.user_entry.bind("<Return>", lambda _e: self.pass_entry.focus_set())
        self.pass_entry.bind("<Return>", lambda _e: self._submit())
        self.after(100, self.user_entry.focus_set)

    def reset(self) -> None:
        """Clear the form (called after sign-out)."""
        self.user_entry.delete(0, "end")
        self.pass_entry.delete(0, "end")
        self.status_lbl.config(text="")
        self.user_entry.focus_set()

    def _submit(self) -> None:
        username = self.user_entry.get().strip()
        password = self.pass_entry.get()
        if not username or not password:
            self.status_lbl.config(text="* Enter username and password.")
            return

        result: tuple[str, str] | None = None
        if self.authenticate is not None:
            try:
                result = self.authenticate(username, password)
            except Exception as exc:  # noqa: BLE001
                self.status_lbl.config(text=f"* Auth error: {exc}")
                return
        elif self.allow_demo:
            account = DEMO_ACCOUNTS.get(username.lower())
            if account and account[0] == password:
                result = (username, account[1])

        if result is None:
            self.status_lbl.config(text="* Invalid username or password.")
            self.pass_entry.delete(0, "end")
            return

        self.status_lbl.config(text="")
        self.pass_entry.delete(0, "end")
        self.on_authenticated(result[0], result[1])