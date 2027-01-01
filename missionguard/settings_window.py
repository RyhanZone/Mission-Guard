"""MissionGuard dark coral desktop interface matching missionguard-ui.html."""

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
    ACCENT_CORAL,
    APP_STYLESHEET,
    COLOR_ERROR,
    COLOR_SUCCESS,
    COLOR_WARNING,
    AnimatedToggleSwitch,
    AtmosphericCanvas,
    HoverButton,
    NavButton,
    make_card,
    make_icon,
)
from native_host.register_host import register_native_host


class SettingsWindow(QMainWindow):
    """Main MissionGuard desktop window with 6 sidebar screens and real state."""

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
        self.setMinimumSize(980, 650)
        self.resize(1160, 740)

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
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        right_layout.addWidget(self._build_top_header())

        content_wrap = QWidget()
        content_layout = QVBoxLayout(content_wrap)
        content_layout.setContentsMargins(28, 20, 28, 24)
        content_layout.setSpacing(0)

        self._pages = QStackedWidget()
        self._pages.addWidget(self._build_dashboard_page())
        self._pages.addWidget(self._build_protection_page())
        self._pages.addWidget(self._build_personal_blocklist_page())
        self._pages.addWidget(self._build_video_page())
        self._pages.addWidget(self._build_app_settings_page())
        self._pages.addWidget(self._build_diagnostics_page())

        content_layout.addWidget(self._pages, stretch=1)
        right_layout.addWidget(content_wrap, stretch=1)
        shell_layout.addWidget(right_panel, stretch=1)

        self.setStyleSheet(APP_STYLESHEET)
        self._switch_page(0)
        self._apply_settings_to_ui()
        self.refresh_logs()
        self.refresh_health()

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(214)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 22, 12, 18)
        layout.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(6, 0, 6, 0)
        brand_row.setSpacing(10)
        logo_lbl = QLabel()
        logo_lbl.setPixmap(make_icon("shield", ACCENT_CORAL, 28).pixmap(28, 28))
        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        brand_title = QLabel("MissionGuard")
        brand_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #F5F5F5;")
        brand_sub = QLabel("STAY VIGILANT")
        brand_sub.setStyleSheet("font-size: 9px; font-weight: 600; letter-spacing: 1.4px; color: #777D83;")
        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_sub)
        brand_row.addWidget(logo_lbl)
        brand_row.addLayout(brand_text, stretch=1)
        layout.addLayout(brand_row)
        layout.addSpacing(22)

        self._nav_buttons: list[NavButton] = []
        nav_items = [
            ("Dashboard", "Your focus at a glance", "dashboard"),
            ("Website Protection", "Built-in global domains", "globe"),
            ("Personal Blocklist", "Sites you choose to block", "list"),
            ("Video Settings", "Your interruption video", "video"),
            ("Application Settings", "How the app behaves", "settings"),
            ("Diagnostics && About", "Component status and help", "info"),
        ]
        self._page_meta = [(t, s) for t, s, _ in nav_items]

        for idx, (label, _, icon_kind) in enumerate(nav_items):
            btn = NavButton(label, icon=make_icon(icon_kind, "#A6A9AD", 16))
            btn.clicked.connect(lambda _=False, i=idx: self._switch_page(i))
            self._nav_buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch(1)

        self._sidebar_service_label = QLabel(f"●  Service running\n    Version {__version__}")
        self._sidebar_service_label.setStyleSheet(
            "font-size: 11px; color: #777D83; padding: 0 8px; line-height: 1.4;"
        )
        layout.addWidget(self._sidebar_service_label)
        return sidebar

    def _build_top_header(self) -> QWidget:
        header_widget = QWidget()
        header_widget.setObjectName("TopHeader")
        header_widget.setFixedHeight(74)
        header = QHBoxLayout(header_widget)
        header.setContentsMargins(28, 0, 28, 0)
        header.setSpacing(14)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_col.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self._page_title_label = QLabel("Dashboard")
        self._page_title_label.setProperty("role", "page-title")
        self._page_subtitle_label = QLabel("Your focus at a glance")
        self._page_subtitle_label.setProperty("role", "page-subtitle")
        title_col.addWidget(self._page_title_label)
        title_col.addWidget(self._page_subtitle_label)

        header.addLayout(title_col)
        header.addStretch(1)

        self._pill_extension = self._make_pill("●  Chrome Extension · Checking")
        self._pill_host = self._make_pill("●  Native Host · Checking")
        self._pill_mode = self._make_pill("●  Protection · Active")

        settings_shortcut = HoverButton()
        settings_shortcut.setIcon(make_icon("settings", "#A6A9AD", 16))
        settings_shortcut.setIconSize(QSize(16, 16))
        settings_shortcut.setFixedSize(34, 32)
        settings_shortcut.setToolTip("Open application settings")
        settings_shortcut.clicked.connect(lambda: self._switch_page(4))

        header.addWidget(self._pill_extension)
        header.addWidget(self._pill_host)
        header.addWidget(self._pill_mode)
        header.addWidget(settings_shortcut)
        return header_widget

    @staticmethod
    def _make_pill(text: str) -> QLabel:
        pill = QLabel(text)
        pill.setStyleSheet("font-size: 11px; color: #A6A9AD; padding: 4px 8px;")
        return pill

    def _set_pill_style(self, pill: QLabel, text: str, status: str) -> None:
        dot_color = {
            "ok": COLOR_SUCCESS,
            "warn": COLOR_WARNING,
            "err": COLOR_ERROR,
        }.get(status, "#777D83")
        pill.setText(f"●  {text}")
        pill.setStyleSheet(
            f"font-size: 11px; font-weight: 500; color: #F5F5F5; padding: 4px 10px; "
            f"border-radius: 12px; background-color: rgba(36, 40, 45, 0.85); "
            f"border: 1px solid rgba(255, 255, 255, 0.09); border-left: 3px solid {dot_color};"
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
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        # 1. Hero Protection Card (with Ronin artwork inside)
        hero = make_card(hero=True)
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(26, 22, 26, 22)
        hero_layout.setSpacing(20)

        hero_text_col = QVBoxLayout()
        hero_text_col.setSpacing(4)
        self._dash_hero_title = QLabel("Protection active")
        self._dash_hero_title.setStyleSheet("font-size: 30px; font-weight: 600; color: #F5F5F5;")
        self._dash_hero_sub = QLabel("Guardian Protocol Engaged")
        self._dash_hero_sub.setStyleSheet("font-size: 13px; font-weight: 600; color: #FF8A65;")
        self._dash_hero_desc = QLabel(
            "Blocked sites are interrupted in Chrome and your chosen motivational video plays."
        )
        self._dash_hero_desc.setProperty("role", "secondary")
        hero_text_col.addWidget(self._dash_hero_title)
        hero_text_col.addWidget(self._dash_hero_sub)
        hero_text_col.addWidget(self._dash_hero_desc)

        hero_right = QVBoxLayout()
        hero_right.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_right.setSpacing(6)
        self._dash_toggle_switch = AnimatedToggleSwitch()
        self._dash_toggle_switch.toggled.connect(self._on_hero_switch_toggled)
        self._dash_toggle_state_lbl = QLabel("ACTIVE")
        self._dash_toggle_state_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._dash_toggle_state_lbl.setStyleSheet("font-size: 10px; font-weight: 700; color: #FF8A65;")
        hero_right.addWidget(self._dash_toggle_switch, alignment=Qt.AlignmentFlag.AlignCenter)
        hero_right.addWidget(self._dash_toggle_state_lbl, alignment=Qt.AlignmentFlag.AlignCenter)

        hero_layout.addLayout(hero_text_col, stretch=1)
        hero_layout.addLayout(hero_right)
        layout.addWidget(hero)

        # 2. Three Real Metric Cards Row (c4 / c4 / c4)
        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(14)

        personal_card = make_card()
        p_layout = QVBoxLayout(personal_card)
        p_layout.setContentsMargins(18, 16, 18, 16)
        p_layout.setSpacing(4)
        p_lbl = QLabel("Personal domains")
        p_lbl.setProperty("role", "secondary")
        self._dash_personal_count = QLabel("0")
        self._dash_personal_count.setProperty("role", "stat-number")
        p_meta = QLabel("Managed by you")
        p_meta.setProperty("role", "muted")
        p_layout.addWidget(p_lbl)
        p_layout.addWidget(self._dash_personal_count)
        p_layout.addWidget(p_meta)

        global_card = make_card()
        g_layout = QVBoxLayout(global_card)
        g_layout.setContentsMargins(18, 16, 18, 16)
        g_layout.setSpacing(4)
        g_hdr = QHBoxLayout()
        g_lbl = QLabel("Global domains")
        g_lbl.setProperty("role", "secondary")
        g_lock = QLabel()
        g_lock.setPixmap(make_icon("lock", "#FF8A65", 14).pixmap(14, 14))
        g_hdr.addWidget(g_lbl)
        g_hdr.addStretch(1)
        g_hdr.addWidget(g_lock)
        self._dash_global_count = QLabel(str(self._global_store.metadata.count))
        self._dash_global_count.setProperty("role", "stat-number")
        g_meta = QLabel("Protected, read-only")
        g_meta.setProperty("role", "muted")
        g_layout.addLayout(g_hdr)
        g_layout.addWidget(self._dash_global_count)
        g_layout.addWidget(g_meta)

        integ_card = make_card()
        i_layout = QVBoxLayout(integ_card)
        i_layout.setContentsMargins(18, 16, 18, 16)
        i_layout.setSpacing(6)
        i_hdr = QHBoxLayout()
        i_lbl = QLabel("Browser integration")
        i_lbl.setProperty("role", "secondary")
        refresh_btn = HoverButton("Refresh")
        refresh_btn.clicked.connect(self.refresh_health)
        i_hdr.addWidget(i_lbl)
        i_hdr.addStretch(1)
        i_hdr.addWidget(refresh_btn)
        self._dash_ext_label = QLabel("Extension: Checking...")
        self._dash_host_label = QLabel("Native Host: Checking...")
        self._dash_sync_label = QLabel("Last sync: Never")
        self._dash_sync_label.setProperty("role", "muted")
        i_layout.addLayout(i_hdr)
        i_layout.addWidget(self._dash_ext_label)
        i_layout.addWidget(self._dash_host_label)
        i_layout.addWidget(self._dash_sync_label)

        metrics_row.addWidget(personal_card, stretch=1)
        metrics_row.addWidget(global_card, stretch=1)
        metrics_row.addWidget(integ_card, stretch=1)
        layout.addLayout(metrics_row)

        # 3. Bottom Grid: Quick Controls (c5) + Recent Activity (c7)
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(14)

        quick_card = make_card()
        q_layout = QVBoxLayout(quick_card)
        q_layout.setContentsMargins(18, 16, 18, 16)
        q_layout.setSpacing(10)
        q_title = QLabel("Quick controls")
        q_title.setProperty("role", "card-title")
        q_layout.addWidget(q_title)

        add_row = QHBoxLayout()
        add_row.setSpacing(8)
        self._dash_quick_domain = QLineEdit()
        self._dash_quick_domain.setPlaceholderText("example.com")
        self._dash_quick_domain.returnPressed.connect(self._quick_add_domain)
        quick_add_btn = HoverButton("Add", primary=True)
        quick_add_btn.clicked.connect(self._quick_add_domain)
        add_row.addWidget(self._dash_quick_domain, stretch=1)
        add_row.addWidget(quick_add_btn)
        q_layout.addLayout(add_row)

        vid_row = QHBoxLayout()
        vid_row.setSpacing(8)
        change_vid_btn = HoverButton("Change video")
        change_vid_btn.clicked.connect(self._select_video)
        test_vid_btn = HoverButton("Test playback", primary=True)
        test_vid_btn.clicked.connect(self.test_playback_requested.emit)
        vid_row.addWidget(change_vid_btn)
        vid_row.addWidget(test_vid_btn)
        vid_row.addStretch(1)
        q_layout.addLayout(vid_row)

        self._dash_video_name = QLabel("No video selected")
        self._dash_video_name.setStyleSheet("font-weight: 600; color: #F5F5F5;")
        self._dash_video_status = QLabel("")
        self._dash_video_status.setProperty("role", "muted")
        self._dash_recovery_label = QLabel("")
        self._dash_recovery_label.setWordWrap(True)
        self._dash_recovery_label.setStyleSheet("color: #F0B45A; font-size: 11px;")

        q_layout.addWidget(self._dash_video_name)
        q_layout.addWidget(self._dash_video_status)
        q_layout.addWidget(self._dash_recovery_label)
        q_layout.addStretch(1)

        act_card = make_card()
        a_layout = QVBoxLayout(act_card)
        a_layout.setContentsMargins(18, 16, 18, 16)
        a_layout.setSpacing(8)
        a_title = QLabel("Recent activity")
        a_title.setProperty("role", "card-title")
        self._dash_recent_list = QListWidget()
        self._dash_recent_list.setMinimumHeight(150)
        self._dash_recent_list.setWordWrap(True)
        self._dash_recent_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        a_layout.addWidget(a_title)
        a_layout.addWidget(self._dash_recent_list, stretch=1)

        bottom_row.addWidget(quick_card, stretch=5)
        bottom_row.addWidget(act_card, stretch=7)
        layout.addLayout(bottom_row)
        layout.addStretch(1)

        scroll.setWidget(container)
        return scroll

    def _build_protection_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        meta = self._global_store.metadata
        hero_card = make_card(hero=True)
        h_layout = QHBoxLayout(hero_card)
        h_layout.setContentsMargins(22, 18, 22, 18)
        h_text = QVBoxLayout()
        h_text.setSpacing(4)
        h_title = QLabel(f"Global protection ({meta.count} read-only domains)")
        h_title.setProperty("role", "card-title")
        h_desc = QLabel(
            f"Built-in entries are read-only ({meta.source}, {meta.license}, updated {meta.updated_at}). "
            "Your own sites live in Personal Blocklist."
        )
        h_desc.setWordWrap(True)
        h_desc.setProperty("role", "secondary")
        h_text.addWidget(h_title)
        h_text.addWidget(h_desc)
        btn_personal = HoverButton("Open Personal Blocklist", primary=True)
        btn_personal.clicked.connect(lambda: self._switch_page(2))
        h_layout.addLayout(h_text, stretch=1)
        h_layout.addWidget(btn_personal)
        layout.addWidget(hero_card)

        list_card = make_card()
        l_layout = QVBoxLayout(list_card)
        l_layout.setContentsMargins(18, 16, 18, 16)
        l_layout.setSpacing(10)
        l_title = QLabel("Global domains (protected, read-only)")
        l_title.setProperty("role", "card-title")
        self._global_search_input = QLineEdit()
        self._global_search_input.setPlaceholderText("Search global domains...")
        self._global_search_input.textChanged.connect(self._filter_global_list)

        self._global_list_widget = QListWidget()
        self._filter_global_list("")

        l_layout.addWidget(l_title)
        l_layout.addWidget(self._global_search_input)
        l_layout.addWidget(self._global_list_widget, stretch=1)
        layout.addWidget(list_card, stretch=1)
        return page

    def _build_personal_blocklist_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        add_card = make_card()
        a_layout = QVBoxLayout(add_card)
        a_layout.setContentsMargins(18, 16, 18, 16)
        a_layout.setSpacing(8)
        a_title = QLabel("Add a site")
        a_title.setProperty("role", "card-title")
        a_note = QLabel(
            "Personal entries are stored separately from the Global Blocklist. "
            "Removing a personal entry never removes a protected global domain."
        )
        a_note.setWordWrap(True)
        a_note.setProperty("role", "secondary")
        add_row = QHBoxLayout()
        add_row.setSpacing(8)
        self._domain_input = QLineEdit()
        self._domain_input.setPlaceholderText("example.com")
        self._domain_input.returnPressed.connect(self._add_domain)
        add_btn = HoverButton("Add", primary=True)
        add_btn.clicked.connect(self._add_domain)
        add_row.addWidget(self._domain_input, stretch=1)
        add_row.addWidget(add_btn)
        a_layout.addWidget(a_title)
        a_layout.addWidget(a_note)
        a_layout.addLayout(add_row)
        layout.addWidget(add_card)

        list_card = make_card()
        l_layout = QVBoxLayout(list_card)
        l_layout.setContentsMargins(18, 16, 18, 16)
        l_layout.setSpacing(10)
        self._personal_list_title = QLabel("Your domains: 0")
        self._personal_list_title.setProperty("role", "card-title")
        self._personal_search_input = QLineEdit()
        self._personal_search_input.setPlaceholderText("Search your domains...")
        self._personal_search_input.textChanged.connect(self._filter_personal_list)
        self._domains_list = QListWidget()
        remove_btn = HoverButton("Remove Selected")
        remove_btn.clicked.connect(self._remove_selected_domain)

        l_layout.addWidget(self._personal_list_title)
        l_layout.addWidget(self._personal_search_input)
        l_layout.addWidget(self._domains_list, stretch=1)
        l_layout.addWidget(remove_btn, alignment=Qt.AlignmentFlag.AlignRight)
        layout.addWidget(list_card, stretch=1)
        return page

    def _build_video_page(self) -> QWidget:
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(14)

        left_card = make_card()
        l_layout = QVBoxLayout(left_card)
        l_layout.setContentsMargins(20, 18, 20, 18)
        l_layout.setSpacing(12)
        title = QLabel("Selected video")
        title.setProperty("role", "card-title")

        thumb = QFrame()
        thumb.setFixedHeight(190)
        thumb.setStyleSheet(
            "background-color: #111418; border: 1px solid rgba(255, 255, 255, 0.09); border-radius: 8px;"
        )
        t_layout = QVBoxLayout(thumb)
        t_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t_icon = QLabel()
        t_icon.setPixmap(make_icon("play", ACCENT_CORAL, 36).pixmap(36, 36))
        t_layout.addWidget(t_icon)

        self._video_path_edit = QLineEdit()
        self._video_path_edit.setReadOnly(True)
        self._video_path_edit.setPlaceholderText("No video selected...")
        self._video_status_label = QLabel("")
        self._video_status_label.setProperty("role", "muted")

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        select_btn = HoverButton("Choose video file", primary=True)
        select_btn.clicked.connect(self._select_video)
        test_btn = HoverButton("Test playback")
        test_btn.clicked.connect(self.test_playback_requested.emit)
        clear_btn = HoverButton("Clear selection")
        clear_btn.clicked.connect(self._clear_video_selection)
        btn_row.addWidget(select_btn)
        btn_row.addWidget(test_btn)
        btn_row.addWidget(clear_btn)
        btn_row.addStretch(1)

        l_layout.addWidget(title)
        l_layout.addWidget(thumb)
        l_layout.addWidget(self._video_path_edit)
        l_layout.addWidget(self._video_status_label)
        l_layout.addLayout(btn_row)
        l_layout.addStretch(1)

        right_card = make_card()
        r_layout = QVBoxLayout(right_card)
        r_layout.setContentsMargins(20, 18, 20, 18)
        r_layout.setSpacing(10)
        r_title = QLabel("Playback behaviour")
        r_title.setProperty("role", "card-title")
        r_text = QLabel(
            "When a blocked domain is visited in Google Chrome, MissionGuard immediately blocks the page "
            "before load, opens a full-screen Qt Multimedia window, plays your selected local MP4, and "
            "displays a 'Return to Previous Task' button once playback finishes.\n\n"
            "If the configured video file is missing or unreadable, a safe full-screen fallback prompt is shown."
        )
        r_text.setWordWrap(True)
        r_text.setProperty("role", "secondary")
        r_layout.addWidget(r_title)
        r_layout.addWidget(r_text)
        r_layout.addStretch(1)

        row.addWidget(left_card, stretch=7)
        row.addWidget(right_card, stretch=5)
        return page

    def _build_app_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        pref_card = make_card()
        p_layout = QVBoxLayout(pref_card)
        p_layout.setContentsMargins(20, 18, 20, 18)
        p_layout.setSpacing(12)
        p_title = QLabel("Preferences")
        p_title.setProperty("role", "card-title")

        self._enabled_checkbox = QCheckBox("Enable focus interruption for Global + Personal blocklists")
        self._enabled_checkbox.toggled.connect(self._on_enabled_toggled)

        self._startup_checkbox = QCheckBox("Launch at Windows startup (minimized to system tray)")
        self._startup_checkbox.toggled.connect(self._on_startup_toggled)

        tray_note = QLabel(
            "Keep in system tray: Closing this window hides MissionGuard to the Windows system tray. "
            "Use Quit from the tray icon menu to exit completely."
        )
        tray_note.setWordWrap(True)
        tray_note.setProperty("role", "muted")

        p_layout.addWidget(p_title)
        p_layout.addWidget(self._enabled_checkbox)
        p_layout.addWidget(self._startup_checkbox)
        p_layout.addWidget(tray_note)
        layout.addWidget(pref_card)

        chrome_card = make_card()
        c_layout = QVBoxLayout(chrome_card)
        c_layout.setContentsMargins(20, 18, 20, 18)
        c_layout.setSpacing(10)
        c_title = QLabel("Chrome Native Messaging Registration")
        c_title.setProperty("role", "card-title")
        ext_row = QHBoxLayout()
        ext_row.setSpacing(8)
        self._ext_id_input = QLineEdit()
        self._ext_id_input.setPlaceholderText("Paste 32-character Chrome Extension ID from chrome://extensions")
        reg_btn = HoverButton("Register Native Host", primary=True)
        reg_btn.clicked.connect(self._on_register_native_host)
        ext_row.addWidget(self._ext_id_input, stretch=1)
        ext_row.addWidget(reg_btn)

        policy_note = QLabel(
            "Note on chrome://extensions/: An ordinary unpacked extension can still be disabled by a user in "
            "chrome://extensions/. MissionGuard detects disconnection via Native Messaging sync health."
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
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        status_row = QHBoxLayout()
        status_row.setSpacing(14)

        ext_card = make_card()
        e_lay = QVBoxLayout(ext_card)
        e_lay.setContentsMargins(16, 14, 16, 14)
        e_title = QLabel("Extension")
        e_title.setProperty("role", "card-title")
        self._diag_ext_status = QLabel("Checking...")
        self._diag_ext_status.setProperty("role", "secondary")
        e_lay.addWidget(e_title)
        e_lay.addWidget(self._diag_ext_status)

        host_card = make_card()
        h_lay = QVBoxLayout(host_card)
        h_lay.setContentsMargins(16, 14, 16, 14)
        h_title = QLabel("Native host")
        h_title.setProperty("role", "card-title")
        self._diag_host_status = QLabel("Checking...")
        self._diag_host_status.setProperty("role", "secondary")
        h_lay.addWidget(h_title)
        h_lay.addWidget(self._diag_host_status)

        vid_card = make_card()
        v_lay = QVBoxLayout(vid_card)
        v_lay.setContentsMargins(16, 14, 16, 14)
        v_title = QLabel("Video file")
        v_title.setProperty("role", "card-title")
        self._diag_vid_status = QLabel("Checking...")
        self._diag_vid_status.setProperty("role", "secondary")
        v_lay.addWidget(v_title)
        v_lay.addWidget(self._diag_vid_status)

        status_row.addWidget(ext_card, stretch=1)
        status_row.addWidget(host_card, stretch=1)
        status_row.addWidget(vid_card, stretch=1)
        layout.addLayout(status_row)

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(14)

        logs_card = make_card()
        l_layout = QVBoxLayout(logs_card)
        l_layout.setContentsMargins(18, 16, 18, 16)
        l_layout.setSpacing(10)
        l_title = QLabel("Event log")
        l_title.setProperty("role", "card-title")
        self._logs_view = QPlainTextEdit()
        self._logs_view.setReadOnly(True)
        self._logs_view.setMaximumBlockCount(500)
        self._logs_view.setStyleSheet("font-family: Consolas, monospace; font-size: 11px;")

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        refresh_btn = HoverButton("Refresh")
        refresh_btn.clicked.connect(self._on_refresh_all)
        clear_btn = HoverButton("Clear logs")
        clear_btn.clicked.connect(self._clear_logs)
        btn_row.addWidget(refresh_btn)
        btn_row.addWidget(clear_btn)

        l_layout.addWidget(l_title)
        l_layout.addWidget(self._logs_view, stretch=1)
        l_layout.addLayout(btn_row)

        about_card = make_card()
        a_layout = QVBoxLayout(about_card)
        a_layout.setContentsMargins(18, 16, 18, 16)
        a_layout.setSpacing(8)
        a_title = QLabel(f"MissionGuard {__version__}")
        a_title.setProperty("role", "card-title")
        a_desc = QLabel(
            "All configuration, blocklists, video playback, and diagnostic logs remain strictly local on your "
            "Windows PC. No browsing history, passwords, cookies, or form contents are ever collected.\n\n"
            "Troubleshooting: ensure the unpacked Chrome extension is enabled in chrome://extensions, its ID "
            "is registered in Application Settings, and click 'Sync Settings Now' in the extension popup."
        )
        a_desc.setWordWrap(True)
        a_desc.setProperty("role", "secondary")
        a_layout.addWidget(a_title)
        a_layout.addWidget(a_desc)
        a_layout.addStretch(1)

        bottom_row.addWidget(logs_card, stretch=7)
        bottom_row.addWidget(about_card, stretch=5)
        layout.addLayout(bottom_row, stretch=1)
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
        self._personal_list_title.setText(f"Your domains: {personal_count}")
        self._nav_buttons[2].set_badge(str(personal_count) if personal_count > 0 else "")

        if self._settings.enabled:
            self._dash_hero_title.setText("Protection active")
            self._dash_hero_sub.setText("Guardian Protocol Engaged")
            self._dash_hero_desc.setText(
                "Blocked sites are interrupted in Chrome and your chosen motivational video plays."
            )
            self._dash_toggle_state_lbl.setText("ACTIVE")
            self._dash_toggle_state_lbl.setStyleSheet("font-size: 10px; font-weight: 700; color: #FF8A65;")
            self._set_pill_style(self._pill_mode, "Protection · Active", "ok")
        else:
            self._dash_hero_title.setText("Protection paused")
            self._dash_hero_sub.setText("Guardian Protocol Standing Down")
            self._dash_hero_desc.setText("Blocked-domain interruptions are currently paused.")
            self._dash_toggle_state_lbl.setText("PAUSED")
            self._dash_toggle_state_lbl.setStyleSheet("font-size: 10px; font-weight: 700; color: #777D83;")
            self._set_pill_style(self._pill_mode, "Protection · Paused", "warn")

    def _on_hero_switch_toggled(self, checked: bool) -> None:
        if self._enabled_checkbox.isChecked() != checked:
            self._enabled_checkbox.setChecked(checked)

    def _filter_global_list(self, query: str) -> None:
        self._global_list_widget.clear()
        for domain in self._global_store.search(query):
            self._global_list_widget.addItem(f"{domain}   (Read-only)")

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
            self._dash_video_status.setText("Choose a local .mp4 file in Video Settings.")
            self._diag_vid_status.setText("Not configured")
        elif Path(path).is_file():
            self._video_status_label.setText("Status: Ready")
            self._dash_video_name.setText(Path(path).name)
            self._dash_video_status.setText("Ready for full-screen interruption")
            self._diag_vid_status.setText(f"Ready ({Path(path).name})")
        else:
            self._video_status_label.setText("Status: File not found at configured path.")
            self._dash_video_name.setText(Path(path).name)
            self._dash_video_status.setText("Missing file — fallback prompt will be shown.")
            self._diag_vid_status.setText("Missing file")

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

    def _clear_video_selection(self) -> None:
        if not self._settings.video_path:
            return
        self._settings.video_path = ""
        self._save_and_notify()
        self._logger.log("info", "video_cleared", "Cleared selected motivational video")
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
            "Native Host · Active" if host_ok else "Native Host · Not Registered",
            "ok" if host_ok else "err",
        )
        ext_status = "ok" if health.extension_connected else (
            "warn" if (host_ok and not health.sync_error) else "err"
        )
        self._set_pill_style(
            self._pill_extension,
            f"Chrome Extension · {health.extension_status_label}",
            ext_status,
        )
        self._dash_ext_label.setText(f"Extension: {health.extension_status_label}")
        self._dash_host_label.setText(
            f"Native Host: {'Active' if host_ok else health.native_host_error}"
        )
        self._dash_sync_label.setText(
            f"Last sync: {health.last_sync_at}" if health.last_sync_at else "Last sync: Never"
        )
        self._dash_recovery_label.setText(health.recovery_hint)
        self._dash_recovery_label.setVisible(bool(health.recovery_hint))
        self._dash_global_count.setText(str(health.global_count))

        self._diag_ext_status.setText(health.extension_status_label)
        self._diag_host_status.setText("Active" if host_ok else health.native_host_error)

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
            self._dash_recent_list.addItem("No blocked-navigation activity recorded yet.")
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
