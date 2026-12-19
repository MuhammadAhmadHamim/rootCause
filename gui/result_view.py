from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from gui.theme import (
    FONT_BODY,
    FONT_BODY_BOLD,
    MC_PALETTE,
    CraftingProgressBar,
    PixelButton,
    PixelPanel,
)


class ResultView(tk.Frame):
    def __init__(
        self,
        parent: tk.Widget,
        on_back: Callable[[], None] | None = None,
        on_export: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        super().__init__(parent, bg=MC_PALETTE["stone_mid"])
        self.on_back = on_back
        self.on_export = on_export
        self.current_payload: dict[str, Any] = {}

        panel = PixelPanel(self, title="Inference Rules - Proof & SAT Verifier", fill=MC_PALETTE["stone_mid"], pad=12)
        panel.pack(fill="both", expand=True)
        inner = panel.inner

        top = tk.Frame(inner, bg=MC_PALETTE["stone_mid"])
        top.pack(fill="x", pady=(0, 8))

        self.tab_btns: dict[str, PixelButton] = {}
        for key, label in [("summary", "Summary"), ("proof", "Proof (i), (ii)"), ("sat", "CNF & PySAT")]:
            btn = PixelButton(top, text=label, command=lambda k=key: self._switch(k), width=170, height=36)
            btn.pack(side="left", padx=(0, 6))
            self.tab_btns[key] = btn

        self.sat_bar = CraftingProgressBar(top, height=26)
        self.sat_bar.pack(side="right", fill="x", expand=True, padx=(12, 0))
        self.sat_bar.set_progress(0.0, "SAT: IDLE")

        self.stage = tk.Frame(inner, bg=MC_PALETTE["stone_mid"])
        self.stage.pack(fill="both", expand=True)

        self.boxes: dict[str, tk.Text] = {}
        for key in ("summary", "proof", "sat"):
            frame = tk.Frame(self.stage, bg=MC_PALETTE["stone_mid"])
            frame.place(relx=0, rely=0, relwidth=1, relheight=1)
            txt = tk.Text(
                frame,
                bg=MC_PALETTE["plaque_bg"],
                fg=MC_PALETTE["text"],
                font=FONT_BODY if key != "proof" else FONT_BODY_BOLD,
                relief="sunken",
                bd=4,
                wrap="word",
                state="disabled",
                padx=12,
                pady=12,
            )
            scroll = tk.Scrollbar(frame, orient="vertical", command=txt.yview)
            txt.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            txt.pack(side="left", fill="both", expand=True)
            self.boxes[key] = txt
            setattr(self, f"_frame_{key}", frame)

        footer = tk.Frame(inner, bg=MC_PALETTE["stone_mid"])
        footer.pack(fill="x", pady=(8, 0))
        if self.on_back:
            PixelButton(footer, text="BACK TO JOURNAL", command=self.on_back, width=190, height=40).pack(side="left")
        if self.on_export:
            PixelButton(
                footer,
                text="EXPORT REPORT",
                command=lambda: self.on_export(self.current_payload),
                width=190,
                height=40,
                fg=MC_PALETTE["gold"],
            ).pack(side="right")

        self._switch("summary")

    @staticmethod
    def build_trace_lines(payload: dict[str, Any]) -> list[tuple[str, str]]:
        trace = payload.get("trace") or []
        lines: list[tuple[str, str]] = []
        for item in trace:
            if not isinstance(item, dict):
                continue
            step = item.get("step", "?")
            code = item.get("rule_code", "RULE")
            atom = item.get("derived_atom", "")
            msg = item.get("message", "")
            lines.append(("trace", f"[{step}] {code} -> {atom}: {msg}".strip()))

        for conflict in payload.get("conflicts") or []:
            if isinstance(conflict, dict):
                rules = ", ".join(conflict.get("rules") or [])
                winner = conflict.get("winner", "")
                reason = conflict.get("reason", "")
                lines.append(("conflict", f"[CONFLICT] ({rules}) winner={winner} — {reason}"))
        return lines

    def _switch(self, key: str) -> None:
        for k, btn in self.tab_btns.items():
            btn.set_selected(k == key)
        getattr(self, f"_frame_{key}").tkraise()

    @staticmethod
    def _set_text(box: tk.Text, content: str) -> None:
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", content)
        box.configure(state="disabled")

    def render_payload(self, payload: dict[str, Any]) -> None:
        self.current_payload = payload
        cnn = payload.get("cnn_prediction")
        cnn_line = ""
        if cnn:
            conf = cnn.get("confidence")
            conf_str = f" ({conf * 100:.1f}%)" if isinstance(conf, (int, float)) else ""
            cnn_line = f"[CNN Leaf Assist] {cnn.get('label', 'unknown')}{conf_str}\n\n"

        self._set_text(self.boxes["summary"], cnn_line + (payload.get("report_text") or "No report."))

        trace_lines = [text for _tag, text in self.build_trace_lines(payload)]
        proof_text = payload.get("proof_text") or "No proof steps."
        if trace_lines:
            proof_text = "LIVE TRACE\n" + "\n".join(trace_lines) + "\n\nPROOF CHAIN\n" + proof_text
        self._set_text(self.boxes["proof"], proof_text)

        verify = payload.get("verification") or {}
        sat = verify.get("satisfiable")
        entailed = verify.get("entailment_verified")
        solver = verify.get("solver_name", "none")
        clauses = verify.get("clause_count", 0)
        contradictions = verify.get("contradictions", [])
        notes = verify.get("notes", [])
        log = verify.get("conversion_log_text") or "No CNF log."

        if sat is False or entailed is False:
            self.sat_bar.set_progress(1.0, f"MISMATCH / UNSAT ({solver})", MC_PALETTE["red"])
        elif sat is True and entailed is True:
            self.sat_bar.set_progress(1.0, f"VERIFIED SAT+ENTAILED ({solver})", MC_PALETTE["green"])
        elif sat is True:
            self.sat_bar.set_progress(0.75, f"SAT: CONSISTENT ({solver})", MC_PALETTE["gold"])
        else:
            self.sat_bar.set_progress(0.35, f"SAT: CHECK ONLY ({solver})", MC_PALETTE["gold"])

        sat_lines = [
            f"Solver: {solver} | Clauses: {clauses} | SAT: {sat} | Entailment Verified: {entailed} | Contradictions: {len(contradictions)}"
        ]
        if contradictions:
            sat_lines.append("CONTRADICTIONS:\n  - " + "\n  - ".join(contradictions))
        if notes:
            sat_lines.append("NOTES:\n  - " + "\n  - ".join(notes))
        sat_lines.append("CNF CONVERSION LOG:\n" + log)
        self._set_text(self.boxes["sat"], "\n\n".join(sat_lines))