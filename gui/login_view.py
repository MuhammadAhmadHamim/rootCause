from __future__ import annotations

import sqlite3
import tkinter as tk
from pathlib import Path
from typing import Any, Callable

from db.auth import authenticate_user, ensure_default_user
from gui.theme import (
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_SMALL,
    FONT_TITLE,
    MC_PALETTE,
    PixelButton,
    draw_rounded_rect,
    themed_entry,
)

DEFAULT_DB_PATH = Path("data/expert_system.sqlite")


class LoginView(tk.Frame):
    """Agronomist / Admin login view synchronized with auth.authenticate_user()."""

    def __init__(
        self,
        parent: tk.Widget,
        theme: dict[str, str] | None = None,
        on_authenticated: Callable[[str, str], None] | None = None,
        authenticate: Callable[[str, str], dict[str, Any] | tuple[str, str] | None] | None = None,
        db_conn: sqlite3.Connection | None = None,
        db_path: str | Path = DEFAULT_DB_PATH,
        allow_demo: bool = False,
    ) -> None:
        super().__init__(parent, bg=MC_PALETTE["stone_mid"])
        self.theme = theme or {}
        self.on_authenticated = on_authenticated or (lambda _u, _r: None)
        self._external_authenticate = authenticate
        self._db_conn = db_conn
        self._owns_conn = False
        self._db_path = Path(db_path)
        self._allow_demo = allow_demo

        if self._external_authenticate is None and self._db_conn is None:
            self._open_default_db()

        self._build_card()
        self.bind("<Destroy>", self._on_destroy, add="+")

    def _open_default_db(self) -> None:
        try:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(self._db_path))
            conn.row_factory = sqlite3.Row
            ensure_default_user(conn)
            self._db_conn = conn
            self._owns_conn = True
        except Exception:
            self._db_conn = None
            self._owns_conn = False

    def _on_destroy(self, _event: tk.Event[tk.Misc]) -> None:
        if self._owns_conn and self._db_conn is not None:
            try:
                self._db_conn.close()
            except Exception:
                pass
            self._db_conn = None
            self._owns_conn = False

    def _build_card(self) -> None:
        card_w, card_h = 500, 456
        card_canvas = tk.Canvas(
            self,
            width=card_w,
            height=card_h,
            bg=MC_PALETTE["stone_mid"],
            highlightthickness=0,
            bd=0,
        )
        card_canvas.place(relx=0.5, rely=0.5, anchor="center")

        draw_rounded_rect(
            card_canvas,
            2,
            2,
            card_w - 2,
            card_h - 2,
            radius=12,
            fill=MC_PALETTE["stone_dark"],
            outline=MC_PALETTE["stone_light"],
            width=2,
        )

        card = tk.Frame(card_canvas, bg=MC_PALETTE["stone_dark"], padx=24, pady=20)
        card_canvas.create_window(
            12,
            12,
            window=card,
            anchor="nw",
            width=card_w - 24,
            height=card_h - 24,
        )

        tk.Label(
            card,
            text="PLAYER / AGRONOMIST LOGIN",
            bg=MC_PALETTE["stone_dark"],
            fg=MC_PALETTE["gold"],
            font=FONT_TITLE,
        ).pack(anchor="w")

        tk.Label(
            card,
            text="Sign in against SQLite (default admin: admin / admin123) or continue as farmer.",
            bg=MC_PALETTE["stone_dark"],
            fg=MC_PALETTE["muted"],
            font=FONT_SMALL,
            wraplength=404,
            justify="left",
        ).pack(anchor="w", pady=(2, 12))

        tk.Label(
            card,
            text="Username",
            bg=MC_PALETTE["stone_dark"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY_BOLD,
        ).pack(anchor="w")
        self.user_entry = themed_entry(card, font=FONT_BODY)
        self.user_entry.pack(fill="x", pady=(4, 10), ipady=5)
        self.user_entry.insert(0, "admin")

        tk.Label(
            card,
            text="Password",
            bg=MC_PALETTE["stone_dark"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY_BOLD,
        ).pack(anchor="w")
        self.pass_entry = themed_entry(card, show="*", font=FONT_BODY)
        self.pass_entry.pack(fill="x", pady=(4, 8), ipady=5)
        self.pass_entry.bind("<Return>", lambda _e: self._submit_credentials())
        self.user_entry.bind("<Return>", lambda _e: self._submit_credentials())

        self.status_lbl = tk.Label(
            card,
            text="",
            bg=MC_PALETTE["stone_dark"],
            fg=MC_PALETTE["red"],
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=404,
        )
        self.status_lbl.pack(fill="x", pady=(0, 8))

        btn_row = tk.Frame(card, bg=MC_PALETTE["stone_dark"])
        btn_row.pack(fill="x")

        sign_in_btn = PixelButton(
            btn_row,
            text="SIGN IN",
            command=self._submit_credentials,
            width=192,
            height=44,
            fg=MC_PALETTE["green"],
            bg=MC_PALETTE["slot_bg"],
            active_bg=MC_PALETTE["slot_hover"],
            font=FONT_BODY_BOLD,
            tab_mode=True,
        )
        sign_in_btn.configure(bg=MC_PALETTE["stone_dark"])
        sign_in_btn._canvas.configure(bg=MC_PALETTE["stone_dark"])
        sign_in_btn.pack(side="left")

        farmer_btn = PixelButton(
            btn_row,
            text="CONTINUE AS FARMER",
            command=lambda: self._complete_login("farmer_guest", "user"),
            width=206,
            height=44,
            fg=MC_PALETTE["gold"],
            bg=MC_PALETTE["slot_bg"],
            active_bg=MC_PALETTE["slot_hover"],
            font=FONT_BODY_BOLD,
            tab_mode=True,
        )
        farmer_btn.configure(bg=MC_PALETTE["stone_dark"])
        farmer_btn._canvas.configure(bg=MC_PALETTE["stone_dark"])
        farmer_btn.pack(side="right")

        note_canvas = tk.Canvas(
            card,
            height=72,
            bg=MC_PALETTE["stone_dark"],
            highlightthickness=0,
            bd=0,
        )
        note_canvas.pack(fill="x", pady=(14, 0))

        def _draw_note(_e: tk.Event[tk.Misc] | None = None) -> None:
            w = max(note_canvas.winfo_width(), 120)
            h = max(note_canvas.winfo_height(), 68)
            note_canvas.delete("all")
            draw_rounded_rect(
                note_canvas,
                1,
                1,
                w - 1,
                h - 1,
                radius=8,
                fill=MC_PALETTE["slot_bg"],
                outline="#6B6E75",
                width=1,
            )
            note_canvas.create_text(
                14,
                h // 2,
                text="* Rule Manager & KB Editor — Requires 'admin' role in SQLite users table (default: admin / admin123).",
                fill=MC_PALETTE["red"],
                font=FONT_SMALL,
                anchor="w",
                width=w - 28,
            )

        note_canvas.bind("<Configure>", _draw_note)
        _draw_note()

    def _complete_login(self, username: str, role: str) -> None:
        self.status_lbl.config(text="", fg=MC_PALETTE["red"])
        self.on_authenticated(username, role)

    def _verify_credentials(self, username: str, password: str) -> tuple[str, str] | None:
        clean_user = username.strip()
        if callable(self._external_authenticate):
            result = self._external_authenticate(clean_user, password)
            if isinstance(result, dict):
                return str(result.get("username") or clean_user), str(result.get("role") or "user")
            if isinstance(result, (tuple, list)) and len(result) >= 2:
                return str(result[0]), str(result[1])
            return None

        if self._db_conn is not None:
            user = authenticate_user(self._db_conn, clean_user, password)
            if user is None:
                return None
            return str(user["username"]), str(user["role"])

        if self._allow_demo and clean_user.lower() == "admin" and password == "admin123":
            return "admin", "admin"
        return None

    def _submit_credentials(self) -> None:
        username = self.user_entry.get().strip()
        password = self.pass_entry.get()
        if not username:
            self.status_lbl.config(text="* Username is required.", fg=MC_PALETTE["red"])
            return
        if not password:
            self.status_lbl.config(text="* Password is required.", fg=MC_PALETTE["red"])
            return

        try:
            verified = self._verify_credentials(username, password)
        except Exception as exc:
            self.status_lbl.config(text=f"* Auth error: {exc}", fg=MC_PALETTE["red"])
            return

        if verified is None:
            self.status_lbl.config(
                text="* Invalid username or password (check SQLite users table).",
                fg=MC_PALETTE["red"],
            )
            return

        resolved_user, resolved_role = verified
        self._complete_login(resolved_user, resolved_role)