"""Redesigned anime-inspired dark Settings & Dashboard Window for MissionGuard."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from missionguard import __version__
from missionguard.blocklist import GlobalBlocklistStore
from missionguard.config import (
    AppSettings,
    ConfigStore,
    DiagnosticLogger,
    normalize_domain,
)
from missionguard.health import inspect_integration_health
from missionguard.theme import (
    APP_STYLESHEET,
    AnimatedToggleSwitch,
    AtmosphericCanvas,
    HoverButton,
    NavButton,
    make_card,
    make_icon,
)
from native_host.register_host import register_native_host


class SettingsWindow(QMainWindow):
    """Main MissionGuard desktop window with 7 sidebar pages and live health reporting."""

    test_playback_requested = Signal()
    settings_changed = Signal(object)

    def __init__(
        self,
        config_store: ConfigStore,
        logger: DiagnosticLogger,
        startup_setter: Callable[[bool], tuple[bool, str]] | None = None,
        global_store: GlobalBlocklistStore | None = None,
    ) -> None:
        super().__init__()
        self._config_store = config_store
        self._logger = logger
        self._startup_setter = startup_setter
        self._global_store = global_store or GlobalBlocklistStore()
        self._force_quit = False
        self._settings: AppSettings = self._config_store.load()

        self.setWindowTitle("MissionGuard")
        self.setMinimumSize(1020, 660)
        self.resize(1140, 720)

        root_canvas = AtmosphericCanvas()
        root_canvas.setObjectName("RootCanvas")
        self.setCentralWidget(root_canvas)

        shell_layout = QHBoxLayout(root_canvas)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        sidebar = self._build_sidebar()
        shell_layout.addWidget(sidebar)

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(24, 20, 24, 20)
        right_layout.setSpacing(16)

        right_layout.addLayout(self._build_top_header())

        self._pages = QStackedWidget()
        self._pages.addWidget(self._build_dashboard_page())
        self._pages.addWidget(self._build_protection_page())
        self._pages.addWidget(self._build_global_blocklist_page())
        self._pages.addWidget(self._build_personal_blocklist_page())
        self._pages.addWidget(self._build_video_page())
        self._pages.addWidget(self._build_app_settings_page())
        self._pages.addWidget(self._build_diagnostics_page())

        right_layout.addWidget(self._pages, stretch=1)
        shell_layout.addWidget(right_panel, stretch=1)

        self.setStyleSheet(APP_STYLESHEET)
        self._switch_page(0)
        self._apply_settings_to_ui()
        self.refresh_logs()
        self.refresh_health()

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(236)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(6)

        # Logo + Brand Header
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo_lbl = QLabel()
        logo_lbl.setPixmap(make_icon("shield", "#ef4444", 26).pixmap(26, 26))
        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        brand_title = QLabel("MissionGuard")
        brand_title.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff;")
        brand_sub = QLabel("STAY VIGILANT")
        brand_sub.setStyleSheet("font-size: 9px; font-weight: 700; letter-spacing: 1.5px; color: #ef4444;")
        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_sub)
        brand_row.addWidget(logo_lbl)
        brand_row.addLayout(brand_text, stretch=1)
        layout.addLayout(brand_row)
        layout.addSpacing(14)

        self._nav_buttons: list[NavButton] = []
        nav_items = [
            ("Dashboard", "System Monitor & Focus Guard", "dashboard"),
            ("Website Protection", "Blocking & Chrome Sync Controls", "globe"),
            ("Global Blocklist", "Built-in Protected Adult-Domain Dataset", "lock"),
            ("Personal Blocklist", "Custom User-Managed Domains", "shield"),
            ("Video Settings", "Local Motivational MP4 Interruption", "video"),
            ("Application Settings", "Startup, Tray & Extension Registration", "settings"),
            ("Diagnostics && About", "Logs, Health & Privacy Guarantees", "info"),
        ]
        self._page_meta = [(t, s) for t, s, _ in nav_items]

        for idx, (label, _, icon_kind) in enumerate(nav_items):
            btn = NavButton(label, icon=make_icon(icon_kind, "#cbd5e1", 16))
            btn.clicked.connect(lambda _=False, i=idx: self._switch_page(i))
            if icon_kind == "lock":
                btn.set_badge("LOCK")
            self._nav_buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch(1)

        self._sidebar_service_label = QLabel(f"●  Service: Running  •  v{__version__}")
        self._sidebar_service_label.setStyleSheet("font-size: 11px; color: #4ade80; font-weight: 600;")
        layout.addWidget(self._sidebar_service_label)
        return sidebar

    def _build_top_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self._page_title_label = QLabel("Dashboard")
        self._page_title_label.setProperty("role", "page-title")
        self._page_subtitle_label = QLabel("System Monitor & Focus Guard")
        self._page_subtitle_label.setProperty("role", "page-subtitle")
        title_col.addWidget(self._page_title_label)
        title_col.addWidget(self._page_subtitle_label)

        header.addLayout(title_col)
        header.addStretch(1)

        self._pill_extension = self._make_pill("Chrome Extension • Checking...")
        self._pill_host = self._make_pill("Native Host • Checking...")
        self._pill_mode = self._make_pill("Protected Mode • ACTIVE")

        settings_shortcut = HoverButton()
        settings_shortcut.setIcon(make_icon("settings", "#e2e8f0", 16))
        settings_shortcut.setIconSize(QSize(16, 16))
        settings_shortcut.setFixedSize(34, 30)
        settings_shortcut.setToolTip("Open Application Settings")
        settings_shortcut.clicked.connect(lambda: self._switch_page(5))

        header.addWidget(self._pill_extension)
        header.addWidget(self._pill_host)
        header.addWidget(self._pill_mode)
        header.addWidget(settings_shortcut)
        return header

    @staticmethod
    def _make_pill(text: str) -> QLabel:
        pill = QLabel(text)
        pill.setStyleSheet(
            "padding: 5px 11px; border-radius: 13px; font-size: 11px; font-weight: 600; "
            "background-color: rgba(24, 14, 18, 0.88); border: 1px solid rgba(148, 163, 184, 0.3);"
        )
        return pill

    def _set_pill_style(self, pill: QLabel, text: str, ok: bool, warn: bool = False) -> None:
        pill.setText(text)
        if ok:
            border, fg, bg = "rgba(34, 197, 94, 0.55)", "#86efac", "rgba(20, 83, 45, 0.42)"
        elif warn:
            border, fg, bg = "rgba(234, 179, 8, 0.55)", "#fde047", "rgba(113, 63, 18, 0.42)"
        else:
            border, fg, bg = "rgba(239, 68, 68, 0.55)", "#fca5a5", "rgba(127, 29, 29, 0.42)"
        pill.setStyleSheet(
            f"padding: 5px 11px; border-radius: 13px; font-size: 11px; font-weight: 600; "
            f"background-color: {bg}; border: 1px solid {border}; color: {fg};"
        )

    def _build_dashboard_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent;")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(container)
        layout.setSpacing(14)

        # Hero Protection Status Card
        hero = make_card(hero=True)
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(20, 16, 20, 16)
        hero_layout.setSpacing(16)

        hero_text_col = QVBoxLayout()
        hero_text_col.setSpacing(4)
        kicker = QLabel("PROTECTION PROTOCOL")
        kicker.setProperty("role", "section-kicker")
        self._dash_hero_title = QLabel("PROTECTION ACTIVE — Guardian Protocol Engaged")
        self._dash_hero_title.setStyleSheet("font-size: 18px; font-weight: 700; color: #ffffff;")
        self._dash_hero_sub = QLabel("Click switch to pause protection • Blocked domains are intercepted before loading")
        self._dash_hero_sub.setProperty("role", "muted")
        hero_text_col.addWidget(kicker)
        hero_text_col.addWidget(self._dash_hero_title)
        hero_text_col.addWidget(self._dash_hero_sub)

        toggle_col = QHBoxLayout()
        toggle_col.setSpacing(10)
        self._dash_toggle_state_lbl = QLabel("ACTIVE")
        self._dash_toggle_state_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #fca5a5;")
        self._dash_toggle_switch = AnimatedToggleSwitch()
        self._dash_toggle_switch.toggled.connect(self._on_hero_switch_toggled)
        toggle_col.addWidget(self._dash_toggle_state_lbl)
        toggle_col.addWidget(self._dash_toggle_switch)

        hero_layout.addLayout(hero_text_col, stretch=1)
        hero_layout.addLayout(toggle_col)
        layout.addWidget(hero)

        # Two-column dashboard grid matching Image 2
        columns = QHBoxLayout()
        columns.setSpacing(14)

        left_col = QVBoxLayout()
        left_col.setSpacing(14)

        # Browser Integration Card
        integ_card = make_card()
        integ_layout = QVBoxLayout(integ_card)
        integ_layout.setContentsMargins(18, 16, 18, 16)
        integ_layout.setSpacing(8)
        integ_title = QLabel("Browser Integration")
        integ_title.setProperty("role", "card-title")
        self._dash_ext_label = QLabel("Chrome Extension (MV3) • Checking...")
        self._dash_host_label = QLabel("Native Messaging Host • Checking...")
        self._dash_sync_label = QLabel("Last Sync: Never")
        self._dash_sync_label.setProperty("role", "muted")
        self._dash_recovery_label = QLabel("")
        self._dash_recovery_label.setWordWrap(True)
        self._dash_recovery_label.setStyleSheet("color: #fca5a5; font-size: 12px;")

        integ_btn_row = QHBoxLayout()
        refresh_health_btn = HoverButton("Refresh Status")
        refresh_health_btn.clicked.connect(self.refresh_health)
        open_setup_btn = HoverButton("Integration Setup")
        open_setup_btn.clicked.connect(lambda: self._switch_page(5))
        integ_btn_row.addWidget(refresh_health_btn)
        integ_btn_row.addWidget(open_setup_btn)
        integ_btn_row.addStretch(1)

        integ_layout.addWidget(integ_title)
        integ_layout.addWidget(self._dash_ext_label)
        integ_layout.addWidget(self._dash_host_label)
        integ_layout.addWidget(self._dash_sync_label)
        integ_layout.addWidget(self._dash_recovery_label)
        integ_layout.addStretch(1)
        integ_layout.addLayout(integ_btn_row)

        # Video Interruption Card
        vid_card = make_card()
        vid_layout = QVBoxLayout(vid_card)
        vid_layout.setContentsMargins(18, 16, 18, 16)
        vid_layout.setSpacing(10)
        vid_title = QLabel("Video Interruption")
        vid_title.setProperty("role", "card-title")

        vid_row = QHBoxLayout()
        vid_row.setSpacing(12)
        thumb = QFrame()
        thumb.setFixedSize(92, 54)
        thumb.setStyleSheet(
            "background-color: rgba(127, 29, 29, 0.35); border: 1px solid rgba(239, 68, 68, 0.45); "
            "border-radius: 8px;"
        )
        thumb_layout = QVBoxLayout(thumb)
        thumb_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb_icon = QLabel()
        thumb_icon.setPixmap(make_icon("play", "#ffffff", 20).pixmap(20, 20))
        thumb_layout.addWidget(thumb_icon)

        vid_meta = QVBoxLayout()
        vid_meta.setSpacing(4)
        self._dash_video_name = QLabel("No video selected")
        self._dash_video_name.setStyleSheet("font-weight: 600; color: #ffffff;")
        self._dash_video_status = QLabel("")
        self._dash_video_status.setProperty("role", "muted")
        vid_meta.addWidget(self._dash_video_name)
        vid_meta.addWidget(self._dash_video_status)

        vid_row.addWidget(thumb)
        vid_row.addLayout(vid_meta, stretch=1)

        vid_btns = QHBoxLayout()
        change_vid_btn = HoverButton("Change Video")
        change_vid_btn.clicked.connect(self._select_video)
        test_vid_btn = HoverButton("Test Playback", primary=True)
        test_vid_btn.clicked.connect(self.test_playback_requested.emit)
        vid_btns.addWidget(change_vid_btn)
        vid_btns.addWidget(test_vid_btn)
        vid_btns.addStretch(1)

        vid_layout.addWidget(vid_title)
        vid_layout.addLayout(vid_row)
        vid_layout.addLayout(vid_btns)

        left_col.addWidget(integ_card, stretch=1)
        left_col.addWidget(vid_card)

        right_col = QVBoxLayout()
        right_col.setSpacing(14)

        # Domain Statistics Card with split Global & Personal sub-cards
        stats_card = make_card()
        stats_layout = QVBoxLayout(stats_card)
        stats_layout.setContentsMargins(18, 16, 18, 16)
        stats_layout.setSpacing(10)
        stats_title = QLabel("Domain Statistics")
        stats_title.setProperty("role", "card-title")
        stats_layout.addWidget(stats_title)

        subcards_row = QHBoxLayout()
        subcards_row.setSpacing(12)

        global_sub = make_card(subcard=True)
        g_sub_layout = QVBoxLayout(global_sub)
        g_sub_layout.setContentsMargins(14, 12, 14, 12)
        g_sub_layout.setSpacing(4)
        g_hdr = QHBoxLayout()
        g_name = QLabel("Global Blocklist")
        g_name.setStyleSheet("font-size: 12px; font-weight: 600; color: #cbd5e1;")
        g_lock = QLabel()
        g_lock.setPixmap(make_icon("lock", "#ef4444", 14).pixmap(14, 14))
        g_hdr.addWidget(g_name)
        g_hdr.addStretch(1)
        g_hdr.addWidget(g_lock)
        self._dash_global_count = QLabel(str(self._global_store.metadata.count))
        self._dash_global_count.setProperty("role", "stat-number")
        g_sub_note = QLabel("Protected (Read-Only)")
        g_sub_note.setProperty("role", "muted")
        g_sub_layout.addLayout(g_hdr)
        g_sub_layout.addWidget(self._dash_global_count)
        g_sub_layout.addWidget(g_sub_note)
        g_sub_layout.addStretch(1)

        personal_sub = make_card(subcard=True)
        p_sub_layout = QVBoxLayout(personal_sub)
        p_sub_layout.setContentsMargins(14, 12, 14, 12)
        p_sub_layout.setSpacing(4)
        p_name = QLabel("Personal Blocklist")
        p_name.setStyleSheet("font-size: 12px; font-weight: 600; color: #cbd5e1;")
        self._dash_personal_count = QLabel("0")
        self._dash_personal_count.setProperty("role", "stat-number")
        p_sub_note = QLabel("Custom Domains • Added by User")
        p_sub_note.setProperty("role", "muted")
        quick_row = QHBoxLayout()
        quick_row.setSpacing(6)
        self._dash_quick_domain = QLineEdit()
        self._dash_quick_domain.setPlaceholderText("Add domain to blocklist...")
        self._dash_quick_domain.returnPressed.connect(self._quick_add_domain)
        quick_add_btn = HoverButton("+ Add", primary=True)
        quick_add_btn.clicked.connect(self._quick_add_domain)
        quick_row.addWidget(self._dash_quick_domain, stretch=1)
        quick_row.addWidget(quick_add_btn)
        p_sub_layout.addWidget(p_name)
        p_sub_layout.addWidget(self._dash_personal_count)
        p_sub_layout.addWidget(p_sub_note)
        p_sub_layout.addLayout(quick_row)

        subcards_row.addWidget(global_sub, stretch=1)
        subcards_row.addWidget(personal_sub, stretch=1)
        stats_layout.addLayout(subcards_row)

        # Recent Activity / Intercepts Card
        act_card = make_card()
        act_layout = QVBoxLayout(act_card)
        act_layout.setContentsMargins(18, 16, 18, 16)
        act_layout.setSpacing(8)
        act_title = QLabel("Recent Activity / Intercepts")
        act_title.setProperty("role", "card-title")
        self._dash_recent_list = QListWidget()
        self._dash_recent_list.setMaximumHeight(140)
        self._dash_recent_list.setWordWrap(True)
        self._dash_recent_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        act_layout.addWidget(act_title)
        act_layout.addWidget(self._dash_recent_list)

        right_col.addWidget(stats_card)
        right_col.addWidget(act_card, stretch=1)

        columns.addLayout(left_col, stretch=5)
        columns.addLayout(right_col, stretch=6)
        layout.addLayout(columns)
        layout.addStretch(1)

        scroll.setWidget(container)
        return scroll

    def _build_protection_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(14)

        card = make_card()
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(20, 18, 20, 18)
        c_layout.setSpacing(12)

        title = QLabel("Focus Interruption Control")
        title.setProperty("role", "card-title")
        self._enabled_checkbox = QCheckBox("Enable focus interruption for Global + Personal blocklists")
        self._enabled_checkbox.toggled.connect(self._on_enabled_toggled)

        info = QLabel(
            "When enabled, Google Chrome blocks matching domains (including subdomains) before the page loads "
            "via Manifest V3 declarativeNetRequest and triggers your full-screen motivational video."
        )
        info.setWordWrap(True)
        info.setProperty("role", "muted")

        nav_row = QHBoxLayout()
        btn_global = HoverButton("View Global Blocklist")
        btn_global.clicked.connect(lambda: self._switch_page(2))
        btn_personal = HoverButton("Manage Personal Blocklist", primary=True)
        btn_personal.clicked.connect(lambda: self._switch_page(3))
        nav_row.addWidget(btn_global)
        nav_row.addWidget(btn_personal)
        nav_row.addStretch(1)

        c_layout.addWidget(title)
        c_layout.addWidget(self._enabled_checkbox)
        c_layout.addWidget(info)
        c_layout.addLayout(nav_row)

        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _build_global_blocklist_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        meta = self._global_store.metadata
        info_card = make_card()
        i_layout = QVBoxLayout(info_card)
        i_layout.setContentsMargins(18, 14, 18, 14)
        i_layout.setSpacing(6)
        hdr = QLabel(f"Built-in Global Blocklist ({meta.count} protected domains — Read-Only)")
        hdr.setProperty("role", "card-title")
        details = QLabel(
            f"Source: {meta.source}  |  License: {meta.license}  |  Updated: {meta.updated_at}\n"
            f"Note: {meta.disclaimer}"
        )
        details.setWordWrap(True)
        details.setProperty("role", "muted")
        i_layout.addWidget(hdr)
        i_layout.addWidget(details)
        layout.addWidget(info_card)

        list_card = make_card()
        l_layout = QVBoxLayout(list_card)
        l_layout.setContentsMargins(18, 14, 18, 14)
        l_layout.setSpacing(10)
        self._global_search_input = QLineEdit()
        self._global_search_input.setPlaceholderText("Search protected global domains...")
        self._global_search_input.textChanged.connect(self._filter_global_list)

        self._global_list_widget = QListWidget()
        self._filter_global_list("")

        l_layout.addWidget(self._global_search_input)
        l_layout.addWidget(self._global_list_widget, stretch=1)
        layout.addWidget(list_card, stretch=1)
        return page

    def _build_personal_blocklist_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        card = make_card()
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(18, 16, 18, 16)
        c_layout.setSpacing(10)

        note = QLabel(
            "Personal domains are stored separately from the built-in Global Blocklist. "
            "Removing a personal entry never removes a matching protected global entry."
        )
        note.setWordWrap(True)
        note.setProperty("role", "muted")

        add_row = QHBoxLayout()
        self._domain_input = QLineEdit()
        self._domain_input.setPlaceholderText("Add custom domain (e.g. example.com)")
        self._domain_input.returnPressed.connect(self._add_domain)
        add_btn = HoverButton("Add Domain", primary=True)
        add_btn.clicked.connect(self._add_domain)
        add_row.addWidget(self._domain_input, stretch=1)
        add_row.addWidget(add_btn)

        self._personal_search_input = QLineEdit()
        self._personal_search_input.setPlaceholderText("Filter personal domains...")
        self._personal_search_input.textChanged.connect(self._filter_personal_list)

        self._domains_list = QListWidget()
        remove_btn = HoverButton("Remove Selected")
        remove_btn.clicked.connect(self._remove_selected_domain)

        c_layout.addWidget(note)
        c_layout.addLayout(add_row)
        c_layout.addWidget(self._personal_search_input)
        c_layout.addWidget(self._domains_list, stretch=1)
        c_layout.addWidget(remove_btn, alignment=Qt.AlignmentFlag.AlignRight)

        layout.addWidget(card, stretch=1)
        return page

    def _build_video_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(14)

        card = make_card()
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(20, 18, 20, 18)
        c_layout.setSpacing(12)

        title = QLabel("Motivational Interruption Video")
        title.setProperty("role", "card-title")

        row = QHBoxLayout()
        self._video_path_edit = QLineEdit()
        self._video_path_edit.setReadOnly(True)
        self._video_path_edit.setPlaceholderText("No video selected...")
        select_btn = HoverButton("Select Video...")
        select_btn.clicked.connect(self._select_video)
        test_btn = HoverButton("Test Video Playback", primary=True)
        test_btn.clicked.connect(self.test_playback_requested.emit)
        row.addWidget(self._video_path_edit, stretch=1)
        row.addWidget(select_btn)
        row.addWidget(test_btn)

        self._video_status_label = QLabel("")
        self._video_status_label.setProperty("role", "muted")

        behavior_note = QLabel(
            "When triggered, MissionGuard opens a full-screen Qt Multimedia window, plays your local MP4, "
            "and displays a 'Return to Previous Task' button once playback finishes. Missing or unreadable files "
            "fall back to a safe full-screen prompt instead of crashing."
        )
        behavior_note.setWordWrap(True)
        behavior_note.setProperty("role", "muted")

        c_layout.addWidget(title)
        c_layout.addLayout(row)
        c_layout.addWidget(self._video_status_label)
        c_layout.addWidget(behavior_note)

        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _build_app_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(14)

        startup_card = make_card()
        s_layout = QVBoxLayout(startup_card)
        s_layout.setContentsMargins(20, 18, 20, 18)
        s_layout.setSpacing(10)
        s_title = QLabel("Windows Startup & System Tray")
        s_title.setProperty("role", "card-title")
        self._startup_checkbox = QCheckBox("Start MissionGuard with Windows (minimized to tray)")
        self._startup_checkbox.toggled.connect(self._on_startup_toggled)
        tray_note = QLabel(
            "Closing this window keeps MissionGuard running in the Windows system tray. "
            "To exit completely, right-click the MissionGuard tray icon and choose Quit."
        )
        tray_note.setWordWrap(True)
        tray_note.setProperty("role", "muted")
        s_layout.addWidget(s_title)
        s_layout.addWidget(self._startup_checkbox)
        s_layout.addWidget(tray_note)
        layout.addWidget(startup_card)

        chrome_card = make_card()
        c_layout = QVBoxLayout(chrome_card)
        c_layout.setContentsMargins(20, 18, 20, 18)
        c_layout.setSpacing(10)
        c_title = QLabel("Chrome Native Messaging Registration")
        c_title.setProperty("role", "card-title")
        ext_row = QHBoxLayout()
        self._ext_id_input = QLineEdit()
        self._ext_id_input.setPlaceholderText("Paste 32-character Chrome Extension ID from chrome://extensions")
        reg_btn = HoverButton("Register Native Host", primary=True)
        reg_btn.clicked.connect(self._on_register_native_host)
        ext_row.addWidget(self._ext_id_input, stretch=1)
        ext_row.addWidget(reg_btn)

        policy_note = QLabel(
            "Note on chrome://extensions/: An ordinary unpacked extension can still be disabled by a user in "
            "chrome://extensions/. MissionGuard detects disconnection via Native Messaging sync health rather than "
            "applying hidden system-wide browser policies."
        )
        policy_note.setWordWrap(True)
        policy_note.setProperty("role", "muted")

        c_layout.addWidget(c_title)
        c_layout.addLayout(ext_row)
        c_layout.addWidget(policy_note)
        layout.addWidget(chrome_card)
        layout.addStretch(1)
        return page

    def _build_diagnostics_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        about_card = make_card()
        a_layout = QVBoxLayout(about_card)
        a_layout.setContentsMargins(18, 14, 18, 14)
        a_layout.setSpacing(4)
        a_title = QLabel(f"MissionGuard v{__version__} — Local-Only Focus Protection")
        a_title.setProperty("role", "card-title")
        a_desc = QLabel(
            "All configuration, blocklists, video playback, and diagnostic logs remain strictly local on your Windows PC. "
            "No browsing history, passwords, cookies, or form contents are ever collected or uploaded."
        )
        a_desc.setWordWrap(True)
        a_desc.setProperty("role", "muted")
        a_layout.addWidget(a_title)
        a_layout.addWidget(a_desc)
        layout.addWidget(about_card)

        logs_card = make_card()
        l_layout = QVBoxLayout(logs_card)
        l_layout.setContentsMargins(18, 14, 18, 14)
        l_layout.setSpacing(10)
        l_title = QLabel("Diagnostic Logs")
        l_title.setProperty("role", "card-title")
        self._logs_view = QPlainTextEdit()
        self._logs_view.setReadOnly(True)
        self._logs_view.setMaximumBlockCount(500)
        self._logs_view.setStyleSheet("font-family: Consolas, monospace; font-size: 11px;")

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        refresh_btn = HoverButton("Refresh")
        refresh_btn.clicked.connect(self._on_refresh_all)
        clear_btn = HoverButton("Clear Logs")
        clear_btn.clicked.connect(self._clear_logs)
        btn_row.addWidget(refresh_btn)
        btn_row.addWidget(clear_btn)

        l_layout.addWidget(l_title)
        l_layout.addWidget(self._logs_view, stretch=1)
        l_layout.addLayout(btn_row)
        layout.addWidget(logs_card, stretch=1)
        return page

    def _switch_page(self, index: int) -> None:
        self._pages.setCurrentIndex(index)
        title, subtitle = self._page_meta[index]
        self._page_title_label.setText(title.replace("&&", "&"))
        self._page_subtitle_label.setText(subtitle)
        for i, btn in enumerate(self._nav_buttons):
            btn.set_active(i == index)

    def set_force_quit(self, value: bool) -> None:
        self._force_quit = value

    def reload_settings(self) -> None:
        self._settings = self._config_store.load()
        self._apply_settings_to_ui()
        self.refresh_health()

    def _apply_settings_to_ui(self) -> None:
        self._video_path_edit.setText(self._settings.video_path)
        self._update_video_status()
        self._filter_personal_list(self._personal_search_input.text())

        self._enabled_checkbox.blockSignals(True)
        self._enabled_checkbox.setChecked(self._settings.enabled)
        self._enabled_checkbox.blockSignals(False)

        self._dash_toggle_switch.blockSignals(True)
        self._dash_toggle_switch.setChecked(self._settings.enabled)
        self._dash_toggle_switch.blockSignals(False)

        self._startup_checkbox.blockSignals(True)
        self._startup_checkbox.setChecked(self._settings.start_with_windows)
        self._startup_checkbox.blockSignals(False)

        self._ext_id_input.setText(self._settings.extension_id)

        personal_count = len(self._settings.blocked_domains)
        self._dash_personal_count.setText(str(personal_count))
        self._nav_buttons[3].set_badge(f"+{personal_count}" if personal_count > 0 else "")

        if self._settings.enabled:
            self._dash_hero_title.setText("PROTECTION ACTIVE — Guardian Protocol Engaged")
            self._dash_toggle_state_lbl.setText("ACTIVE")
            self._dash_toggle_state_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #fca5a5;")
            self._set_pill_style(self._pill_mode, "Protected Mode • ACTIVE", ok=True)
        else:
            self._dash_hero_title.setText("PROTECTION PAUSED — Focus Guard Disabled")
            self._dash_toggle_state_lbl.setText("PAUSED")
            self._dash_toggle_state_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #94a3b8;")
            self._set_pill_style(self._pill_mode, "Protected Mode • PAUSED", ok=False)

    def _on_hero_switch_toggled(self, checked: bool) -> None:
        if self._enabled_checkbox.isChecked() != checked:
            self._enabled_checkbox.setChecked(checked)

    def _filter_global_list(self, query: str) -> None:
        self._global_list_widget.clear()
        for domain in self._global_store.search(query):
            self._global_list_widget.addItem(domain)

    def _filter_personal_list(self, query: str) -> None:
        q = query.strip().lower()
        self._domains_list.clear()
        for domain in self._settings.blocked_domains:
            if not q or q in domain:
                self._domains_list.addItem(domain)

    def _update_video_status(self) -> None:
        path = self._settings.video_path
        if not path:
            self._video_status_label.setText("Status: No video selected.")
            self._dash_video_name.setText("No video selected")
            self._dash_video_status.setText("Select a local .mp4 file in Video Settings.")
        elif Path(path).is_file():
            self._video_status_label.setText("Status: Ready")
            self._dash_video_name.setText(Path(path).name)
            self._dash_video_status.setText("Plays full-screen when a blocked domain is accessed.")
        else:
            self._video_status_label.setText("Status: File not found at configured path.")
            self._dash_video_name.setText(Path(path).name)
            self._dash_video_status.setText("Missing file — fallback prompt will be shown.")

    def _save_and_notify(self) -> None:
        self._config_store.save(self._settings)
        self._apply_settings_to_ui()
        self.settings_changed.emit(self._settings)

    def _select_video(self) -> None:
        start_dir = (
            str(Path(self._settings.video_path).parent)
            if self._settings.video_path
            else str(Path.home())
        )
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Motivational Video",
            start_dir,
            "Video Files (*.mp4 *.m4v *.mov *.avi *.mkv);;All Files (*)",
        )
        if not file_path:
            return
        self._settings.video_path = file_path
        self._save_and_notify()
        self._logger.log("info", "video_selected", f"Selected video: {file_path}")
        self.refresh_logs()

    def _quick_add_domain(self) -> None:
        raw = self._dash_quick_domain.text()
        if self._add_domain_value(raw):
            self._dash_quick_domain.clear()

    def _add_domain(self) -> None:
        if self._add_domain_value(self._domain_input.text()):
            self._domain_input.clear()

    def _add_domain_value(self, raw: str) -> bool:
        try:
            domain = normalize_domain(raw)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Domain", str(exc))
            return False

        if domain in self._settings.blocked_domains:
            QMessageBox.information(self, "Duplicate Domain", f"{domain} is already in your personal list.")
            return False

        self._settings.blocked_domains.append(domain)
        self._save_and_notify()
        self._logger.log("info", "domain_added", f"Added personal blocked domain: {domain}")
        self.refresh_logs()
        self.refresh_health()
        return True

    def _remove_selected_domain(self) -> None:
        selected = self._domains_list.selectedItems()
        if not selected:
            return
        removed: list[str] = []
        for item in selected:
            domain = item.text()
            if domain in self._settings.blocked_domains:
                self._settings.blocked_domains.remove(domain)
                removed.append(domain)
        if removed:
            self._save_and_notify()
            self._logger.log("info", "domain_removed", f"Removed personal domains: {', '.join(removed)}")
            self.refresh_logs()
            self.refresh_health()

    def _on_enabled_toggled(self, checked: bool) -> None:
        self._settings.enabled = checked
        self._save_and_notify()
        self._logger.log("info", "feature_toggled", f"Interruption enabled={checked}")
        self.refresh_logs()

    def _on_startup_toggled(self, checked: bool) -> None:
        if self._startup_setter is not None:
            ok, msg = self._startup_setter(checked)
            if not ok:
                QMessageBox.warning(self, "Startup Configuration Error", msg)
                self._startup_checkbox.blockSignals(True)
                self._startup_checkbox.setChecked(not checked)
                self._startup_checkbox.blockSignals(False)
                self._logger.log("error", "startup_toggle_failed", msg)
                self.refresh_logs()
                return
        self._settings.start_with_windows = checked
        self._save_and_notify()
        self._logger.log("info", "startup_toggled", f"Start with Windows={checked}")
        self.refresh_logs()

    def _on_register_native_host(self) -> None:
        ext_id = self._ext_id_input.text().strip()
        try:
            manifest_path = register_native_host(ext_id)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Extension ID", str(exc))
            return
        except OSError as exc:
            QMessageBox.critical(self, "Registration Failed", str(exc))
            return

        self._settings.extension_id = ext_id
        self._save_and_notify()
        self._logger.log("info", "native_host_registered", f"Registered for {ext_id} ({manifest_path})")
        self.refresh_logs()
        self.refresh_health()
        QMessageBox.information(
            self,
            "Native Host Registered",
            "Native Messaging host registered. Open the MissionGuard extension in Chrome and click 'Sync Settings Now'.",
        )

    def _on_refresh_all(self) -> None:
        self.refresh_logs()
        self.refresh_health()

    def refresh_health(self) -> None:
        health = inspect_integration_health(
            data_dir=self._config_store.data_dir,
            settings=self._settings,
            global_store=self._global_store,
        )
        host_ok = health.native_host_registered and health.native_host_manifest_valid
        self._set_pill_style(
            self._pill_host,
            "Native Host • Active" if host_ok else "Native Host • Not Registered",
            ok=host_ok,
        )
        self._set_pill_style(
            self._pill_extension,
            f"Chrome Extension • {health.extension_status_label}",
            ok=health.extension_connected,
            warn=(host_ok and not health.extension_connected and not health.sync_error),
        )
        self._dash_ext_label.setText(f"Chrome Extension (MV3) • {health.extension_status_label}")
        self._dash_host_label.setText(
            f"Native Messaging Host • {'Active' if host_ok else health.native_host_error}"
        )
        self._dash_sync_label.setText(
            f"Last Sync: {health.last_sync_at}" if health.last_sync_at else "Last Sync: Never"
        )
        self._dash_recovery_label.setText(health.recovery_hint)
        self._dash_recovery_label.setVisible(bool(health.recovery_hint))
        self._dash_global_count.setText(str(health.global_count))

    def refresh_logs(self) -> None:
        entries = self._logger.get_recent(limit=150)
        lines = [
            f"[{e['timestamp']}] [{e['level']}] {e['event']}: {e['details']}"
            for e in entries
        ]
        self._logs_view.setPlainText("\n".join(lines))

        self._dash_recent_list.clear()
        intercept_events = [
            e for e in entries if e["event"] in ("blocked_navigation", "playback_started", "playback_finished")
        ][:10]
        if not intercept_events:
            self._dash_recent_list.addItem("No recent blocked-navigation activity yet.")
        else:
            for e in intercept_events:
                self._dash_recent_list.addItem(f"[{e['timestamp']}] {e['event']} — {e['details']}")

    def _clear_logs(self) -> None:
        self._logger.clear()
        self.refresh_logs()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._force_quit:
            event.accept()
            return
        event.ignore()
        self.hide()
