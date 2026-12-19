from __future__ import annotations

import queue
import sqlite3
import threading
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any, Callable

from gui.admin_view import AdminView, normalize_status, parse_atom_list
from gui.diagnose_view import CROP_SLOTS, DiagnoseView
from gui.login_view import LoginView
from gui.result_view import ResultView
from gui.theme import (
    FONT_BODY_BOLD,
    FONT_SMALL,
    FONT_TITLE,
    MC_PALETTE,
    PixelButton,
    PixelPanel,
    SpriteCache,
    draw_stone_bevel,
    shadow_text,
)

DEFAULT_DB_PATH = Path("data/expert_system.sqlite")
APP_TITLE = "CROP DISEASE EXPERT SYSTEM"
ADMIN_ONLY_MSG = "* Not available for the current user (admin only)."
CNN_CROPS = {crop_atom for crop_atom, _label, _color in CROP_SLOTS}


@dataclass
class SessionUser:
    username: str = "Field Guest"
    role: str = "farmer"  # "farmer" | "admin"

    @property
    def is_admin(self) -> bool:
        return self.role.lower() == "admin"


class CropExpertApp(tk.Tk):
    """Main window.

    Callbacks (all optional, wired from main.py):
      on_run_diagnosis(payload) -> result dict       (runs on the UI thread: SQLite-safe)
      on_predict_cnn(image_path) -> {"label","confidence"} | None   (runs in a worker thread)
      authenticate(username, password) -> (username, role) | None
      on_validate_rule(rule_dict) -> (ok, message)   (CNF/SAT consistency check before saving)
    """

    def __init__(
        self,
        db_path: Path | str = DEFAULT_DB_PATH,
        on_run_diagnosis: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        on_predict_cnn: Callable[[str], dict[str, Any] | None] | None = None,
        authenticate: Callable[[str, str], tuple[str, str] | None] | None = None,
        on_validate_rule: Callable[[dict[str, Any]], tuple[bool, str]] | None = None,
    ) -> None:
        super().__init__()
        self.title(f"{APP_TITLE.title()} - Field Journal & Inference Engine [v1.0]")
        self.geometry("1220x780")
        self.minsize(1020, 680)
        self.configure(bg=MC_PALETTE["void"])

        self.db_path = Path(db_path)
        self.sprites = SpriteCache()
        self.session = SessionUser()
        self.on_run_diagnosis = on_run_diagnosis
        self.on_predict_cnn = on_predict_cnn
        self.authenticate = authenticate
        self.on_validate_rule = on_validate_rule
        self.last_payload: dict[str, Any] | None = None
        self.last_result: dict[str, Any] | None = None
        self._db_error = ""

        self.views: dict[str, tk.Frame] = {}
        self.tab_buttons: dict[str, PixelButton] = {}

        self.root_panel = PixelPanel(self, title=None, fill=MC_PALETTE["stone_mid"], pad=14)
        self.root_panel.pack(fill="both", expand=True, padx=8, pady=8)

        self._build_header_plaque(self.root_panel.inner)
        self._build_tab_strip(self.root_panel.inner)

        self.stage = tk.Frame(self.root_panel.inner, bg=MC_PALETTE["stone_mid"])
        self.stage.pack(fill="both", expand=True, pady=(8, 0))

        self._init_views()
        self._refresh_role_ui()
        self.show_view("login")

    # ------------------------------------------------------------------ DB utils
    def _connect_db(self) -> sqlite3.Connection | None:
        if not self.db_path.exists():
            return None
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}

    # ------------------------------------------------------------------ chrome
    def _build_header_plaque(self, parent: tk.Widget) -> None:
        plaque = tk.Canvas(parent, height=64, bg=MC_PALETTE["stone_mid"], highlightthickness=0)
        plaque.pack(fill="x", pady=(0, 8))

        def _draw(_e: tk.Event[tk.Misc] | None = None) -> None:
            w = max(plaque.winfo_width(), 400)
            plaque.delete("all")
            px1, px2 = max(120, w // 2 - 270), min(w - 120, w // 2 + 270)
            draw_stone_bevel(plaque, px1, 6, px2, 58, fill=MC_PALETTE["plaque_bg"], border=3, sunken=True)
            plaque.create_rectangle(px1 + 4, 10, px2 - 4, 54, outline=MC_PALETTE["gold"], width=2)
            shadow_text(plaque, (px1 + px2) // 2, 32, APP_TITLE, MC_PALETTE["gold"], FONT_TITLE)

        plaque.bind("<Configure>", _draw)
        _draw()

    def _build_tab_strip(self, parent: tk.Widget) -> None:
        strip = tk.Frame(parent, bg=MC_PALETTE["stone_mid"])
        strip.pack(fill="x")

        badge = tk.Canvas(strip, width=210, height=56, bg=MC_PALETTE["stone_mid"], highlightthickness=0)
        badge.pack(side="left", padx=(0, 12))
        draw_stone_bevel(badge, 0, 0, 210, 56, fill=MC_PALETTE["slot_bg"], border=3, sunken=True)
        badge.create_rectangle(10, 10, 46, 46, fill="#D99B66", outline=MC_PALETTE["gold_dark"], width=2)
        badge.create_rectangle(16, 18, 24, 24, fill="#2B1D0E", outline="")
        badge.create_rectangle(32, 18, 40, 24, fill="#2B1D0E", outline="")
        badge.create_rectangle(18, 32, 38, 40, fill="#6B3E26", outline="")

        self.player_name_id = badge.create_text(56, 20, text="Field Guest", fill=MC_PALETTE["text"], font=FONT_BODY_BOLD, anchor="w")
        self.player_role_id = badge.create_text(56, 39, text="Farmer Module", fill=MC_PALETTE["muted"], font=FONT_SMALL, anchor="w")
        self._player_badge_canvas = badge

        tabs = [
            ("diagnose", "Field Journal", 150),
            ("results", "Inference Rules", 160),
            ("login", "Knowledge Base", 160),
            ("admin", "Admin Settings*", 180),
        ]
        for key, label, w in tabs:
            btn = PixelButton(
                strip,
                text=label,
                command=lambda k=key: self.show_view(k),
                width=int(w),
                height=44,
                font=FONT_BODY_BOLD,
            )
            btn.pack(side="left", padx=4, pady=(8, 0))
            self.tab_buttons[key] = btn

        PixelButton(
            strip, text="SIGN OUT", command=self._sign_out, width=110, height=44, fg=MC_PALETTE["red"], font=FONT_BODY_BOLD
        ).pack(side="right", pady=(8, 0))

    def _init_views(self) -> None:
        self.views["login"] = LoginView(
            self.stage,
            on_authenticated=self._handle_login,
            authenticate=self.authenticate,
            allow_demo=self.authenticate is None,
            sprites=self.sprites,
        )
        self.views["diagnose"] = DiagnoseView(
            self.stage,
            on_submit=self._handle_diagnose,
            on_clear=self._handle_reset_journal,
            on_open_admin=lambda: self.show_view("admin"),
            on_export_quick=lambda: self._handle_export_report(self.last_result or {}),
            sprites=self.sprites,
        )
        self.views["results"] = ResultView(
            self.stage,
            on_back=lambda: self.show_view("diagnose"),
            on_export=self._handle_export_report,
        )
        self.views["admin"] = AdminView(
            self.stage,
            on_save_rule=self._handle_save_rule,
            on_toggle_rule=self._handle_toggle_rule,
            on_reload_kb=self._load_rules_from_sqlite,
            on_list_atoms=self._load_atom_names,
        )
        for frame in self.views.values():
            frame.place(relx=0, rely=0, relwidth=1, relheight=1)

    # ------------------------------------------------------------ session / roles
    def _refresh_role_ui(self) -> None:
        self._player_badge_canvas.itemconfigure(self.player_name_id, text=self.session.username)
        admin_btn = self.tab_buttons["admin"]
        if self.session.is_admin:
            self._player_badge_canvas.itemconfigure(self.player_role_id, text="Admin Module", fill=MC_PALETTE["green"])
            admin_btn.set_locked(False)
            admin_btn.set_text("Admin Settings", fg=MC_PALETTE["green"])
        else:
            self._player_badge_canvas.itemconfigure(self.player_role_id, text="Farmer Module", fill=MC_PALETTE["muted"])
            admin_btn.set_locked(True, reason_fg=MC_PALETTE["red"], block_click=False)
            admin_btn.set_text("* Admin Settings", fg=MC_PALETTE["red"])

    def _handle_login(self, username: str, role: str) -> None:
        self.session = SessionUser(username=username, role=role)
        self._refresh_role_ui()
        admin_view = self.views["admin"]
        if isinstance(admin_view, AdminView):
            admin_view.set_role_access(self.session.is_admin)
            if not self.session.is_admin:
                admin_view.set_rules([])
        self.show_view("diagnose")

    def _sign_out(self) -> None:
        self.session = SessionUser()
        self._refresh_role_ui()
        admin_view = self.views["admin"]
        if isinstance(admin_view, AdminView):
            admin_view.set_role_access(False)
            admin_view.set_rules([])
        login = self.views["login"]
        if isinstance(login, LoginView):
            login.reset()
        self.show_view("login")

    # --------------------------------------------------------------- diagnosis
    def _handle_reset_journal(self) -> None:
        self.last_payload = None
        self.last_result = None

    def _run_in_thread(self, work: Callable[[], Any], done: Callable[[str, Any], None]) -> None:
        results: queue.Queue[tuple[str, Any]] = queue.Queue()

        def runner() -> None:
            try:
                results.put(("ok", work()))
            except Exception as exc:  # noqa: BLE001
                results.put(("err", exc))

        threading.Thread(target=runner, daemon=True).start()

        def poll() -> None:
            try:
                kind, value = results.get_nowait()
            except queue.Empty:
                self.after(40, poll)
                return
            done(kind, value)

        self.after(40, poll)

    def _handle_diagnose(self, payload: dict[str, Any]) -> None:
        self.last_payload = payload
        diag = self.views["diagnose"]
        leaf_path = payload.get("leaf_image_path")
        use_cnn = bool(leaf_path and self.on_predict_cnn and payload.get("crop") in CNN_CROPS)

        if not use_cnn:
            self._finish_diagnosis(payload, None)
            return

        if isinstance(diag, DiagnoseView):
            diag.set_busy(True, "CNN is analysing the leaf...")

        def work() -> dict[str, Any] | None:
            assert self.on_predict_cnn is not None
            return self.on_predict_cnn(str(leaf_path))

        def done(kind: str, value: Any) -> None:
            if kind == "err":
                messagebox.showwarning("CNN", f"Leaf analysis failed, continuing with symptoms only.\n\n{value}")
                self._finish_diagnosis(payload, None)
            else:
                self._finish_diagnosis(payload, value)

        self._run_in_thread(work, done)

    def _finish_diagnosis(self, payload: dict[str, Any], cnn_prediction: dict[str, Any] | None) -> None:
        diag = self.views["diagnose"]
        if isinstance(diag, DiagnoseView):
            diag.set_busy(False)
        if cnn_prediction:
            payload = {**payload, "cnn_prediction": cnn_prediction}

        try:
            result = self.on_run_diagnosis(payload) if self.on_run_diagnosis else self._preview_result(payload)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Inference error", f"The inference engine failed:\n\n{exc}")
            if isinstance(diag, DiagnoseView):
                diag.set_status(f"Engine error: {exc}", MC_PALETTE["red"])
                diag.firing_bar.set_progress(0.0, "ERROR", MC_PALETTE["red"])
            return

        if cnn_prediction and "cnn_prediction" not in result:
            result["cnn_prediction"] = cnn_prediction
        self.last_result = result

        if isinstance(diag, DiagnoseView):
            diag.sync_diagnosis_card(result)
        results_view = self.views["results"]
        if isinstance(results_view, ResultView):
            results_view.render_payload(result)
        self.show_view("results")

    @staticmethod
    def _preview_result(payload: dict[str, Any]) -> dict[str, Any]:
        crop = payload.get("crop", "Crop_Orange")
        facts = payload.get("input_facts", [])
        return {
            "crop": crop,
            "input_facts": facts,
            "diagnosis_title": "Suspected Disease (Preview)",
            "diagnosis_subtitle": "Connect the InferenceEngine in main.py",
            "priority": 10,
            "symptom_match": 0.92 if len(facts) > 1 else 0.25,
            "confidence": 0.92 if len(facts) > 1 else 0.25,
            "actions": ["Connect data/expert_system.sqlite via main.py", "Verify active rules & proof steps"],
            "sources": ["EXT-01", "EXT-03"],
            "report_text": f"Crop: {crop}\nFacts: {', '.join(facts) or 'None'}",
            "proof_text": f"[{crop}] + {facts}  -->  (Preview Mode)",
            "trace": [],
            "conflicts": [],
            "verification": {
                "satisfiable": None,
                "entailment_verified": None,
                "solver_name": "none (preview)",
                "clause_count": 0,
                "contradictions": [],
                "notes": ["Run via main.py for full SQLite + PySAT verification."],
                "conversion_log_text": "",
            },
        }

    def _handle_export_report(self, payload: dict[str, Any]) -> None:
        if not payload:
            messagebox.showinfo("Export Report", "Run forward chaining first to export a report.")
            return
        target = filedialog.asksaveasfilename(
            title="Export Field Journal Report",
            defaultextension=".txt",
            filetypes=[("Text Report", "*.txt"), ("Markdown", "*.md")],
        )
        if not target:
            return
        verify = payload.get("verification") or {}
        trace_text = "\n".join(text for _tag, text in ResultView.build_trace_lines(payload))
        sections = [
            payload.get("report_text", ""),
            ("=== LIVE TRACE ===\n" + trace_text) if trace_text else "",
            "=== PROOF CHAIN ===\n" + (payload.get("proof_text") or ""),
            "=== SAT / CNF LOG ===\n" + (verify.get("conversion_log_text") or ""),
        ]
        Path(target).write_text("\n\n".join(s for s in sections if s) + "\n", encoding="utf-8")
        messagebox.showinfo("Export Report", f"Saved to {target}")

    # ------------------------------------------------------- rules / atoms (SQLite)
    def _load_atom_names(self) -> list[str]:
        conn = self._connect_db()
        if conn is None:
            return []
        try:
            return [row["name"] for row in conn.execute("SELECT name FROM atoms ORDER BY name")]
        except sqlite3.Error:
            return []
        finally:
            conn.close()

    def _load_rules_from_sqlite(self) -> list[dict[str, Any]]:
        self._db_error = ""
        conn = self._connect_db()
        if conn is None:
            self._db_error = f"SQLite DB not found at {self.db_path}."
            self._push_admin_message()
            return []
        try:
            cols = self._table_columns(conn, "rules")
            wanted = ["rule_code", "module", "priority", "status", "explanation_template", "source_codes"]
            select = ", ".join(f"r.{c}" for c in wanted if c in cols)
            bodies: dict[int, list[str]] = {}
            for row in conn.execute(
                "SELECT rc.rule_id AS rule_id, a.name AS name FROM rule_conditions rc "
                "JOIN atoms a ON a.atom_id = rc.atom_id ORDER BY rc.rule_id, a.name"
            ):
                bodies.setdefault(row["rule_id"], []).append(row["name"])

            rules: list[dict[str, Any]] = []
            for row in conn.execute(
                f"SELECT r.rule_id AS rule_id, {select}, a.name AS head_atom FROM rules r "
                "LEFT JOIN atoms a ON a.atom_id = r.head_atom_id ORDER BY r.priority ASC, r.rule_id ASC"
            ):
                item = dict(row)
                item["body"] = " AND ".join(bodies.get(item.pop("rule_id"), []))
                rules.append(item)
            return rules
        except sqlite3.Error as exc:
            self._db_error = f"SQLite error while loading rules: {exc}"
            self._push_admin_message()
            return []
        finally:
            conn.close()

    def _push_admin_message(self) -> None:
        admin_view = self.views.get("admin")
        if isinstance(admin_view, AdminView) and self._db_error:
            admin_view.show_message(self._db_error, ok=False)

    def _current_user_id(self, conn: sqlite3.Connection) -> int | None:
        row = conn.execute("SELECT user_id FROM users WHERE username = ?", (self.session.username,)).fetchone()
        if row is None:
            row = conn.execute("SELECT user_id FROM users WHERE role = 'admin' ORDER BY user_id LIMIT 1").fetchone()
        return row["user_id"] if row else None

    def _handle_save_rule(self, rule: dict[str, Any]) -> tuple[bool, str]:
        """Create a new rule or update an existing one (admin only)."""
        if not self.session.is_admin:
            return False, ADMIN_ONLY_MSG

        code = str(rule.get("rule_code", "")).strip()
        head = str(rule.get("head_atom", "")).strip()
        body = parse_atom_list(rule.get("body"))
        if not code or any(ch.isspace() for ch in code):
            return False, "* Rule code is required (no spaces)."
        if not head:
            return False, "* The THEN (head) atom is required."
        if not body:
            return False, "* At least one IF (condition) atom is required."
        if head in body:
            return False, "* The head atom cannot also be a condition."
        try:
            priority = int(rule.get("priority", 30))
        except (TypeError, ValueError):
            return False, "* Priority must be an integer."

        conn = self._connect_db()
        if conn is None:
            return False, f"SQLite DB not found at {self.db_path}."
        try:
            atom_ids = {row["name"]: row["atom_id"] for row in conn.execute("SELECT atom_id, name FROM atoms")}
            unknown = [a for a in [head, *body] if a not in atom_ids]
            if unknown:
                return False, "* Unknown atoms (add them to atoms first): " + ", ".join(unknown)

            existing = conn.execute("SELECT rule_id FROM rules WHERE rule_code = ?", (code,)).fetchone()
            is_new = existing is None

            normalized = {
                "rule_code": code,
                "module": str(rule.get("module", "")).strip(),
                "head_atom": head,
                "body": body,
                "priority": priority,
                "status": normalize_status(rule.get("status")),
                "source_codes": str(rule.get("source_codes", "")).strip(),
                "explanation_template": str(rule.get("explanation_template", "")).strip(),
                "is_new": is_new,
            }
            if self.on_validate_rule:
                ok, msg = self.on_validate_rule(normalized)
                if not ok:
                    return False, msg

            cols = self._table_columns(conn, "rules")
            values: dict[str, Any] = {
                "module": normalized["module"],
                "priority": priority,
                "status": normalized["status"],
                "explanation_template": normalized["explanation_template"],
                "source_codes": normalized["source_codes"],
                "head_atom_id": atom_ids[head],
            }
            values = {k: v for k, v in values.items() if k in cols}

            with conn:
                if is_new:
                    values["rule_code"] = code
                    if "created_by" in cols:
                        values["created_by"] = self._current_user_id(conn)
                    names = list(values)
                    placeholders = ["?"] * len(names)
                    params = list(values.values())
                    for stamp in ("created_at", "updated_at"):
                        if stamp in cols:
                            names.append(stamp)
                            placeholders.append("datetime('now')")
                    cur = conn.execute(
                        f"INSERT INTO rules ({', '.join(names)}) VALUES ({', '.join(placeholders)})", params
                    )
                    rule_id = cur.lastrowid
                else:
                    rule_id = existing["rule_id"]
                    sets = [f"{k} = ?" for k in values]
                    if "updated_at" in cols:
                        sets.append("updated_at = datetime('now')")
                    conn.execute(
                        f"UPDATE rules SET {', '.join(sets)} WHERE rule_id = ?", (*values.values(), rule_id)
                    )
                    conn.execute("DELETE FROM rule_conditions WHERE rule_id = ?", (rule_id,))

                conn.executemany(
                    "INSERT INTO rule_conditions (rule_id, atom_id) VALUES (?, ?)",
                    [(rule_id, atom_ids[a]) for a in body],
                )
            return True, f"{'Created' if is_new else 'Saved'} {code}."
        except sqlite3.Error as exc:
            return False, f"SQLite error: {exc}"
        finally:
            conn.close()

    def _handle_toggle_rule(self, rule_code: str, next_status: str) -> tuple[bool, str]:
        if not self.session.is_admin:
            return False, ADMIN_ONLY_MSG
        conn = self._connect_db()
        if conn is None:
            return False, f"SQLite DB not found at {self.db_path}."
        try:
            cols = self._table_columns(conn, "rules")
            sql = "UPDATE rules SET status = ?"
            if "updated_at" in cols:
                sql += ", updated_at = datetime('now')"
            sql += " WHERE rule_code = ?"
            with conn:
                cur = conn.execute(sql, (next_status, rule_code))
            return (cur.rowcount > 0, f"{rule_code} -> {next_status}." if cur.rowcount else "Rule not found.")
        except sqlite3.Error as exc:
            return False, f"SQLite error: {exc}"
        finally:
            conn.close()

    # ------------------------------------------------------------------- views
    def _render_admin_lock_overlay(self, parent: tk.Frame) -> None:
        overlay = tk.Frame(parent, bg=MC_PALETTE["stone_mid"])
        overlay._is_lock_overlay = True  # type: ignore[attr-defined]
        overlay.place(relx=0, rely=0, relwidth=1, relheight=1)

        box = tk.Canvas(overlay, width=580, height=195, bg=MC_PALETTE["stone_mid"], highlightthickness=0)
        box.place(relx=0.5, rely=0.5, anchor="center")
        draw_stone_bevel(box, 0, 0, 580, 195, fill=MC_PALETTE["plaque_bg"], border=4, sunken=False)
        box.create_rectangle(6, 6, 574, 189, outline=MC_PALETTE["red"], width=2)
        shadow_text(box, 290, 48, "* RULE MANAGER LOCKED", MC_PALETTE["red"], FONT_TITLE)
        box.create_text(
            290, 88,
            text="* Not available for the current user. Sign in as admin to edit rules.",
            fill=MC_PALETTE["red"], font=FONT_BODY_BOLD, width=520,
        )
        btn = PixelButton(box, text="GO TO LOGIN", command=lambda: self.show_view("login"), width=180, height=40, fg=MC_PALETTE["gold"])
        box.create_window(290, 142, window=btn)
        overlay.tkraise()

    def show_view(self, name: str) -> None:
        for key, btn in self.tab_buttons.items():
            btn.set_selected(key == name)

        target = self.views[name]
        for child in list(target.winfo_children()):
            if getattr(child, "_is_lock_overlay", False):
                child.destroy()

        if name == "admin":
            admin_view = self.views["admin"]
            if self.session.is_admin and isinstance(admin_view, AdminView):
                admin_view.set_role_access(True)
                admin_view.refresh()
                self._push_admin_message()
                target.tkraise()
            else:
                target.tkraise()
                self._render_admin_lock_overlay(target)
            return

        target.tkraise()


if __name__ == "__main__":
    CropExpertApp().mainloop()