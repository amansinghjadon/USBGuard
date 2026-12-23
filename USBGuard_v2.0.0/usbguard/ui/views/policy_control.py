"""Policy & Control view: BadUSB defense, storage blocking, capability control & lockdown."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox

from usbguard.core.models import (
    ACTION_ALLOW,
    ACTION_BLOCK,
    MODE_AUDIT,
    MODE_ENFORCE,
    PolicyRule,
    USBInterface,
)
from usbguard.policy.session_lock import check_windows_autorun_status
from usbguard.ui.theme import FONT_FAMILY, FONT_MONO
from usbguard.ui.views.base import BaseView
from usbguard.ui.widgets import (
    ScrollableFrame,
    bind_dynamic_wrap,
    create_table,
    make_button,
)


class PolicyControlView(BaseView):
    title = "Policy & Control"
    subtitle = "BadUSB defense, capability rules & lockdown"

    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(parent, app)
        p = self.palette
        self._ifaces_by_iid: dict[str, USBInterface] = {}
        self._rules_by_iid: dict[str, PolicyRule] = {}

        scroll = ScrollableFrame(self, bg=p["bg_root"])
        scroll.pack(fill=tk.BOTH, expand=True)
        body = tk.Frame(scroll.inner, bg=p["bg_root"], padx=18, pady=14)
        body.pack(fill=tk.BOTH, expand=True)

        # Status & Mode card
        status_card = tk.Frame(
            body, bg=p["bg_card"], highlightthickness=1, highlightbackground=p["accent_cyan"],
            padx=14, pady=12,
        )
        status_card.pack(fill=tk.X, pady=(0, 12))

        top = tk.Frame(status_card, bg=p["bg_card"])
        top.pack(fill=tk.X, pady=(0, 8))
        self.lbl_mode = tk.Label(
            top, text="MODE: AUDIT_ONLY", bg=p["accent_amber_bg"], fg=p["accent_amber"],
            font=(FONT_FAMILY, 9, "bold"), padx=10, pady=4,
        )
        self.lbl_mode.pack(side=tk.LEFT, padx=(0, 8))

        self.lbl_priv = tk.Label(
            top, text="Privileges: Checking...", bg=p["bg_card_alt"], fg=p["text_secondary"],
            font=(FONT_FAMILY, 8, "bold"), padx=10, pady=4,
        )
        self.lbl_priv.pack(side=tk.LEFT, padx=(0, 8))

        self.lbl_lock = tk.Label(
            top, text="Session: Unlocked", bg=p["accent_green_bg"], fg=p["accent_green"],
            font=(FONT_FAMILY, 8, "bold"), padx=10, pady=4,
        )
        self.lbl_lock.pack(side=tk.LEFT, padx=(0, 8))

        make_button(
            top, "Emergency Unblock All", self._emergency_unblock,
            p["accent_red"], p["btn_light_text"], padx=10, pady=5, font_size=8,
        ).pack(side=tk.RIGHT)
        self.btn_mode = make_button(
            top, "Switch to ENFORCE Mode", self._toggle_mode,
            p["accent_amber"], p["btn_dark_text"], padx=10, pady=5, font_size=8,
        )
        self.btn_mode.pack(side=tk.RIGHT, padx=(0, 6))
        self.btn_sim_lock = make_button(
            top, "Simulate Screen Lock", self._toggle_sim_lock,
            p["border"], p["text_primary"], padx=10, pady=5, font_size=8,
        )
        self.btn_sim_lock.pack(side=tk.RIGHT, padx=(0, 6))

        honesty = tk.Label(
            status_card,
            text=(
                "Important Windows limitation: User-mode PnP control (pnputil) disables unapproved "
                "devices/interfaces after OS enumeration. True zero-millisecond pre-enumeration blocking "
                "against instant BadUSB keystroke injection requires a signed kernel filter driver or "
                "Windows Device Installation Restrictions. AUDIT_ONLY mode logs what would be blocked "
                "without disabling any hardware."
            ),
            bg=p["bg_card"],
            fg=p["text_secondary"],
            font=(FONT_FAMILY, 8),
            anchor=tk.W,
            justify=tk.LEFT,
        )
        honesty.pack(fill=tk.X)
        bind_dynamic_wrap(honesty, min_wrap=280, padding=36)

        self.lbl_autorun = tk.Label(
            status_card, text="AutoRun Policy: Checking...", bg=p["bg_card"], fg=p["accent_cyan"],
            font=(FONT_FAMILY, 8, "bold"), anchor=tk.W,
        )
        self.lbl_autorun.pack(fill=tk.X, pady=(6, 0))

        # 4 Guard Policy Toggles
        guard_card = tk.Frame(
            body, bg=p["bg_card"], highlightthickness=1, highlightbackground=p["border"],
            padx=14, pady=12,
        )
        guard_card.pack(fill=tk.X, pady=(0, 12))
        tk.Label(
            guard_card, text="ACTIVE PROTECTION POLICIES", bg=p["bg_card"],
            fg=p["accent_cyan"], font=(FONT_FAMILY, 9, "bold"), anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 6))

        s = app.settings
        self.policy_vars = {
            "block_new_hid_by_default": tk.BooleanVar(value=s.block_new_hid_by_default),
            "block_new_storage_when_untrusted": tk.BooleanVar(value=s.block_new_storage_when_untrusted),
            "block_composite_network": tk.BooleanVar(value=s.block_composite_network),
            "lockdown_on_screen_lock": tk.BooleanVar(value=s.lockdown_on_screen_lock),
            "protect_baseline_hid": tk.BooleanVar(value=s.protect_baseline_hid),
        }
        labels = [
            ("block_new_hid_by_default", "Block new untrusted HID / input devices by default (BadUSB keystroke defense)"),
            ("block_new_storage_when_untrusted", "Block untrusted USB Mass Storage devices (unauthorized data access / AutoRun defense)"),
            ("block_composite_network", "Block hidden network adapters on untrusted composite USB plugs"),
            ("lockdown_on_screen_lock", "Auto-lockdown: block ANY newly plugged device while screen is locked (even if allowlisted)"),
            ("protect_baseline_hid", "Safety lock: protect pre-existing keyboards & mice from being blocked (recommended)"),
        ]
        for key, text in labels:
            tk.Checkbutton(
                guard_card,
                text=text,
                variable=self.policy_vars[key],
                command=self._save_policy_toggles,
                bg=p["bg_card"],
                fg=p["text_primary"],
                selectcolor=p["bg_input"],
                activebackground=p["bg_card"],
                activeforeground=p["text_primary"],
                highlightthickness=0,
                anchor=tk.W,
                font=(FONT_FAMILY, 9),
            ).pack(fill=tk.X, pady=2)

        # Interfaces & Per-Capability Control Table
        iface_card = tk.Frame(
            body, bg=p["bg_card"], highlightthickness=1, highlightbackground=p["border"],
            padx=14, pady=12,
        )
        iface_card.pack(fill=tk.BOTH, expand=True, pady=(0, 12))

        i_head = tk.Frame(iface_card, bg=p["bg_card"])
        i_head.pack(fill=tk.X, pady=(0, 8))
        tk.Label(
            i_head, text="DEVICE INTERFACES & CAPABILITY CONTROL", bg=p["bg_card"],
            fg=p["text_primary"], font=(FONT_FAMILY, 10, "bold"),
        ).pack(side=tk.LEFT)
        make_button(
            i_head, "Enable / Unblock", self._unblock_selected,
            p["border"], p["text_primary"], padx=10, pady=5, font_size=8,
        ).pack(side=tk.RIGHT)
        make_button(
            i_head, "Block Capability", lambda: self._set_capability_rule(ACTION_BLOCK),
            p["accent_red"], p["btn_light_text"], padx=10, pady=5, font_size=8,
        ).pack(side=tk.RIGHT, padx=(0, 6))
        make_button(
            i_head, "Allow Capability", lambda: self._set_capability_rule(ACTION_ALLOW),
            p["accent_green"], p["btn_dark_text"], padx=10, pady=5, font_size=8,
        ).pack(side=tk.RIGHT, padx=(0, 6))

        i_cols = [
            ("desc", "Device / Interface", 180),
            ("cap", "Capability", 86),
            ("mi", "Interface", 70),
            ("vid_pid", "VID : PID", 86),
            ("baseline", "Baseline", 66),
            ("blocked", "State", 78),
            ("instance_id", "PnP Instance ID", 240),
        ]
        i_wrap, self.iface_tree = create_table(iface_card, i_cols, p, height=7)
        i_wrap.pack(fill=tk.BOTH, expand=True)

        # Enforcement Audit Log + Rules side by side
        bottom = tk.Frame(body, bg=p["bg_root"])
        bottom.pack(fill=tk.X)
        bottom.grid_columnconfigure(0, weight=1)
        bottom.grid_columnconfigure(1, weight=2)

        rule_card = tk.Frame(
            bottom, bg=p["bg_card"], highlightthickness=1, highlightbackground=p["border"],
            padx=12, pady=10,
        )
        rule_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        r_head = tk.Frame(rule_card, bg=p["bg_card"])
        r_head.pack(fill=tk.X, pady=(0, 6))
        tk.Label(r_head, text="CAPABILITY RULES", bg=p["bg_card"], fg=p["text_primary"],
                 font=(FONT_FAMILY, 9, "bold")).pack(side=tk.LEFT)
        make_button(r_head, "Delete", self._delete_rule, p["accent_red"], p["btn_light_text"],
                    padx=8, pady=3, font_size=8).pack(side=tk.RIGHT)
        r_cols = [
            ("action", "Action", 62),
            ("cap", "Capability", 78),
            ("fp", "Fingerprint", 110),
        ]
        r_wrap, self.rule_tree = create_table(rule_card, r_cols, p, height=6)
        r_wrap.pack(fill=tk.BOTH, expand=True)

        log_card = tk.Frame(
            bottom, bg=p["bg_card"], highlightthickness=1, highlightbackground=p["border"],
            padx=12, pady=10,
        )
        log_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        tk.Label(log_card, text="ENFORCEMENT AUDIT LOG", bg=p["bg_card"], fg=p["text_primary"],
                 font=(FONT_FAMILY, 9, "bold"), anchor=tk.W).pack(fill=tk.X, pady=(0, 6))
        a_cols = [
            ("ts", "Time", 76),
            ("action", "Action", 96),
            ("cap", "Cap", 64),
            ("name", "Device", 130),
            ("source", "Rule", 115),
            ("reason", "Reason", 210),
        ]
        a_wrap, self.audit_tree = create_table(log_card, a_cols, p, height=6)
        a_wrap.pack(fill=tk.BOTH, expand=True)

    def _save_policy_toggles(self) -> None:
        s = self.app.settings
        for k, var in self.policy_vars.items():
            setattr(s, k, bool(var.get()))
        self.app.config_manager.save(s)
        self.refresh()

    def _toggle_mode(self) -> None:
        s = self.app.settings
        if s.enforcement_mode == MODE_AUDIT:
            ok_env, msg = self.app.policy_service.enforcer.can_enforce_live()
            if not ok_env:
                messagebox.showwarning(
                    "Administrator / Windows Required",
                    f"{msg}\n\nYou can still test policy logic safely in AUDIT_ONLY mode.",
                    parent=self,
                )
                return
            if not messagebox.askyesno(
                "Enable ENFORCE Mode?",
                "ENFORCE mode executes Windows 'pnputil /disable-device' against blocked USB devices.\n\n"
                "Baseline keyboard/mouse protection is ON, and 'Emergency Unblock All' is available.\n"
                "Continue?",
                parent=self,
            ):
                return
            s.enforcement_mode = MODE_ENFORCE
        else:
            s.enforcement_mode = MODE_AUDIT
        self.app.config_manager.save(s)
        self.refresh()

    def _toggle_sim_lock(self) -> None:
        lm = self.app.policy_service.lock_monitor
        lm.set_simulated_lock(not lm.is_simulated)
        self.refresh()

    def _selected_iface(self) -> USBInterface | None:
        sel = self.iface_tree.selection()
        return self._ifaces_by_iid.get(sel[0]) if sel else None

    def _set_capability_rule(self, action: str) -> None:
        iface = self._selected_iface()
        if iface is None:
            return
        reason = (
            f"User explicitly {action.lower()}ed {iface.capability} on {iface.description}."
        )
        self.app.policy_repo.upsert_rule(
            PolicyRule(
                target_type="DEVICE_CAPABILITY",
                fingerprint=iface.fingerprint,
                capability=iface.capability,
                action=action,
                reason=reason,
            )
        )
        if action == ACTION_ALLOW and iface.is_blocked:
            self.app.policy_service.enforcer.unblock_interface(iface.instance_id, reason=reason)
        elif action == ACTION_BLOCK:
            self.app.manual_refresh()
        self.refresh()

    def _unblock_selected(self) -> None:
        iface = self._selected_iface()
        if iface is None:
            return
        self.app.policy_service.enforcer.unblock_interface(iface.instance_id)
        self.refresh()

    def _emergency_unblock(self) -> None:
        results = self.app.policy_service.enforcer.unblock_all()
        messagebox.showinfo(
            "Emergency Unblock Complete",
            f"Processed {len(results)} blocked interface(s).",
            parent=self,
        )
        self.refresh()

    def _delete_rule(self) -> None:
        sel = self.rule_tree.selection()
        if not sel:
            return
        rec = self._rules_by_iid.get(sel[0])
        if rec and rec.id is not None:
            self.app.policy_repo.delete_rule(rec.id)
            self.refresh()

    def refresh(self) -> None:
        p = self.palette
        s = self.app.settings
        if s.enforcement_mode == MODE_ENFORCE:
            self.lbl_mode.configure(text="MODE: ENFORCE", bg=p["accent_red_bg"], fg=p["accent_red"])
            self.btn_mode.configure(text="Switch to AUDIT_ONLY", bg=p["accent_green"], fg=p["btn_dark_text"])
        else:
            self.lbl_mode.configure(text="MODE: AUDIT_ONLY", bg=p["accent_amber_bg"], fg=p["accent_amber"])
            self.btn_mode.configure(text="Switch to ENFORCE Mode", bg=p["accent_amber"], fg=p["btn_dark_text"])

        ok_env, priv_msg = self.app.policy_service.enforcer.can_enforce_live()
        self.lbl_priv.configure(
            text="Privileges: Admin (Ready)" if ok_env else f"Privileges: Limited",
            bg=p["accent_green_bg"] if ok_env else p["bg_card_alt"],
            fg=p["accent_green"] if ok_env else p["text_secondary"],
        )

        lm = self.app.policy_service.lock_monitor
        locked = lm.is_screen_locked()
        lock_txt = "Session: LOCKED (Simulated)" if lm.is_simulated else ("Session: LOCKED" if locked else "Session: Unlocked")
        self.lbl_lock.configure(
            text=lock_txt,
            bg=p["accent_red_bg"] if locked else p["accent_green_bg"],
            fg=p["accent_red"] if locked else p["accent_green"],
        )
        self.btn_sim_lock.configure(
            text="Clear Simulated Lock" if lm.is_simulated else "Simulate Screen Lock"
        )

        autorun = check_windows_autorun_status()
        self.lbl_autorun.configure(
            text=f"AutoRun / AutoPlay Status: {autorun.summary}",
            fg=p["accent_green"] if autorun.hardened else (p["accent_amber"] if autorun.hardened is False else p["text_secondary"]),
        )

        for k, var in self.policy_vars.items():
            var.set(bool(getattr(s, k)))

        # Interfaces table
        self.iface_tree.delete(*self.iface_tree.get_children())
        self._ifaces_by_iid.clear()
        for idx, iface in enumerate(self.app.policy_repo.list_interfaces()):
            tag = "even" if idx % 2 == 0 else "odd"
            state_txt = "BLOCKED" if iface.is_blocked else "Active"
            level_tag = "REVIEW" if iface.is_blocked else "INFO"
            iid = self.iface_tree.insert(
                "",
                tk.END,
                values=(
                    iface.description,
                    iface.capability,
                    iface.interface_index or "-",
                    f"{iface.vid or '----'} : {iface.pid or '----'}",
                    "Yes" if iface.is_baseline else "No",
                    state_txt,
                    iface.instance_id,
                ),
                tags=(tag, level_tag),
            )
            self._ifaces_by_iid[iid] = iface

        # Rules table
        self.rule_tree.delete(*self.rule_tree.get_children())
        self._rules_by_iid.clear()
        for idx, r in enumerate(self.app.policy_repo.list_rules()):
            tag = "even" if idx % 2 == 0 else "odd"
            iid = self.rule_tree.insert(
                "",
                tk.END,
                values=(r.action, r.capability or "ALL", (r.fingerprint[:10] + "...") if r.fingerprint else "GLOBAL"),
                tags=(tag, "REVIEW" if r.action == ACTION_BLOCK else "INFO"),
            )
            self._rules_by_iid[iid] = r

        # Enforcement Audit log
        self.audit_tree.delete(*self.audit_tree.get_children())
        for idx, a in enumerate(self.app.policy_repo.list_actions(limit=100)):
            tag = "even" if idx % 2 == 0 else "odd"
            ts_short = a.timestamp[11:19] if len(a.timestamp) >= 19 else a.timestamp
            self.audit_tree.insert(
                "",
                tk.END,
                values=(ts_short, a.action, a.capability, a.device_name, a.rule_source, a.reason),
                tags=(tag, "REVIEW" if "BLOCK" in a.action else "INFO"),
            )
