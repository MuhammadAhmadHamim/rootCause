from __future__ import annotations

import sqlite3
import tkinter as tk
from pathlib import Path
from typing import Any, Callable

from db.auth import authenticate_user, ensure_default_user
from gui.theme import (
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_HEADER,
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
        allow_demo: bool = True,
    ) -> None:
        base_bg = MC_PALETTE["stone_mid"]
        super().__init__(parent, bg=base_bg)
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
        card_canvas = tk.Canvas(
            self,
            width=480,
            height=410,
            bg=MC_PALETTE["stone_mid"],
            highlightthickness=0,
            bd=0,
        )
        card_canvas.place(relx=0.5, rely=0.5, anchor="center")

        draw_rounded_rect(
            card_canvas,
            2,
            2,
            478,
            408,
            radius=12,
            fill=MC_PALETTE["stone_dark"],
            outline=MC_PALETTE["stone_light"],
            width=2,
        )

        card = tk.Frame(card_canvas, bg=MC_PALETTE["stone_dark"], padx=24, pady=22)
        card_canvas.create_window(12, 12, window=card, anchor="nw", width=456, height=386)

        tk.Label(
            card,
            text="PLAYER / AGRONOMIST LOGIN",
            bg=MC_PALETTE["stone_dark"],
            fg=MC_PALETTE["gold"],
            font=FONT_TITLE,
        ).pack(anchor="w")

        tk.Label(
            card,
            text="Sign in against the SQLite user store or continue in farmer mode.",
            bg=MC_PALETTE["stone_dark"],
            fg=MC_PALETTE["muted"],
            font=FONT_SMALL,
        ).pack(anchor="w", pady=(2, 14))

        tk.Label(
            card,
            text="Username",
            bg=MC_PALETTE["stone_dark"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY_BOLD,
        ).pack(anchor="w")
        self.user_entry = themed_entry(card, font=FONT_BODY)
        self.user_entry.pack(fill="x", pady=(4, 12), ipady=5)
        self.user_entry.insert(0, "farmer_01")

        tk.Label(
            card,
            text="Password",
            bg=MC_PALETTE["stone_dark"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY_BOLD,
        ).pack(anchor="w")
        self.pass_entry = themed_entry(card, show="*", font=FONT_BODY)
        self.pass_entry.pack(fill="x", pady=(4, 10), ipady=5)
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
        )
        self.status_lbl.pack(fill="x", pady=(0, 10))

        btn_row = tk.Frame(card, bg=MC_PALETTE["stone_dark"])
        btn_row.pack(fill="x")

        PixelButton(
            btn_row,
            text="SIGN IN",
            command=self._submit_credentials,
            width=195,
            height=44,
            fg=MC_PALETTE["green"],
            bg=MC_PALETTE["slot_bg"],
            active_bg=MC_PALETTE["slot_hover"],
            font=FONT_BODY_BOLD,
            tab_mode=True,
        ).pack(side="left", padx=(0, 8))

        PixelButton(
            btn_row,
            text="CONTINUE AS FARMER",
            command=lambda: self._complete_login("farmer_guest", "user"),
            width=205,
            height=44,
            fg=MC_PALETTE["gold"],
            bg=MC_PALETTE["slot_bg"],
            active_bg=MC_PALETTE["slot_hover"],
            font=FONT_BODY_BOLD,
            tab_mode=True,
        ).pack(side="right")

        note_canvas = tk.Canvas(
            card,
            height=58,
            bg=MC_PALETTE["stone_dark"],
            highlightthickness=0,
            bd=0,
        )
        note_canvas.pack(fill="x", pady=(16, 0))
        draw_rounded_rect(
            note_canvas,
            1,
            1,
            406,
            56,
            radius=8,
            fill=MC_PALETTE["slot_bg"],
            outline="#6B6E75",
            width=1,
        )
        note_canvas.create_text(
            12,
            29,
            text="* Rule Manager & KB Editor — Requires 'admin' role in SQLite users table.",
            fill=MC_PALETTE["red"],
            font=FONT_SMALL,
            anchor="w",
            width=384,
        )

    def _complete_login(self, username: str, role: str) -> None:
        self.status_lbl.config(text="", fg=MC_PALETTE["red"])
        self.on_authenticated(username, role)

    def _verify_credentials(self, username: str, password: str) -> tuple[str, str] | None:
        if callable(self._external_authenticate):
            result = self._external_authenticate(username, password)
            if isinstance(result, dict):
                return str(result.get("username") or username), str(result.get("role") or "user")
            if isinstance(result, (tuple, list)) and len(result) >= 2:
                return str(result[0]), str(result[1])
            return None

        if self._db_conn is not None:
            user = authenticate_user(self._db_conn, username, password)
            if user is None:
                return None
            return str(user["username"]), str(user["role"])

        if self._allow_demo and username.lower() == "admin" and password == "admin123":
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