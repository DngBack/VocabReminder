"""Vocal Reminder Poke Version — Windows desktop UI."""

import random
import sqlite3
import sys
import time
from pathlib import Path

from PySide6.QtCore import QLockFile, Qt, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QPushButton, QSpinBox, QSystemTrayIcon, QTabWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QComboBox,
)

from .storage import Store, data_dir
from . import theme
from .theme import app_icon, picture
from .widgets import BarChart, DeckDialog, bring_to_front, Orb, ReviewDialog, SetupDialog, WordDialog, WordPopup

APP_KEY = "VocalReminderPoke"
WATER_SECONDS = 1800
TICK_MS = 15000


def startup_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else sys.executable
    return f'"{exe}" "{Path(__file__).resolve().parents[1] / "main.py"}" --minimized'


def set_autostart(enabled):
    if sys.platform != "win32":
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run",
                        0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_KEY, 0, winreg.REG_SZ, startup_command())
        else:
            try:
                winreg.DeleteValue(key, APP_KEY)
            except FileNotFoundError:
                pass


def stat_card(name):
    """Returns (frame, value_label)."""
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    value = QLabel("0")
    value.setObjectName("statValue")
    value.setAlignment(Qt.AlignCenter)
    label = QLabel(name)
    label.setObjectName("statName")
    label.setAlignment(Qt.AlignCenter)
    box.addWidget(value)
    box.addWidget(label)
    return frame, value


class MainWindow(QMainWindow):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.review = None
        self.hint_shown = False
        self.popup = WordPopup()
        self.popup.answered.connect(self.popup_answered)
        self.popup_timer = QTimer(self, singleShot=True)
        self.popup_timer.timeout.connect(self.popup_due)
        self.setWindowTitle("Vocal Reminder Poke Version")
        self.setWindowIcon(app_icon())
        self.resize(940, 700)
        self.setup_ui()
        self.build_tray()
        self.orb = Orb(self.add_word, [("＋ Thêm từ", self.add_word), ("▶ Ôn ngay", self.review_now),
                                       ("Mở bảng điều khiển", self.show_main), ("Ẩn quả cầu", self.toggle_orb)])
        self.orb.moved.connect(self.save_orb_position)
        self.orb.place(self.store.settings("orb_x", 45), self.store.settings("orb_y", 220))
        if self.store.settings("orb_visible", True):
            self.orb.show()
        self.refresh_all()
        now = time.time()
        if self.store.settings("next_review") is None:
            self.store.set_setting("next_review", now + self.interval.value() * 3600)
        if self.store.settings("next_water") is None:
            self.store.set_setting("next_water", now + WATER_SECONDS)
        if self.store.settings("autostart", False):
            try:  # keep the Run entry pointing at the EXE that is actually running
                set_autostart(True)
            except OSError:
                pass
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(TICK_MS)
        self.schedule_popup()
        if not self.store.settings("onboarded", False):
            QTimer.singleShot(0, self.first_setup)

    # ---- construction ----------------------------------------------------
    def build_tray(self):
        self.tray = QSystemTrayIcon(app_icon(), self)
        menu = QMenu()
        for title, callback in (("Mở bảng điều khiển", self.show_main), ("Thêm từ", self.add_word),
                                ("Ôn ngay", self.review_now), ("Hiện một từ ngẫu nhiên", self.show_random_word),
                                ("Hoãn nhắc 1 giờ", self.snooze),
                                ("Hiện/ẩn quả cầu", self.toggle_orb), ("Thoát", self.quit_app)):
            action = QAction(title, self)
            action.triggered.connect(callback)
            menu.addAction(action)
        self.tray_menu = menu  # keep a reference so Qt doesn't drop it
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda r: self.show_main() if r == QSystemTrayIcon.Trigger else None)
        self.tray.show()

    def setup_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        heading = QLabel("◈  VOCAL REMINDER  /  POKE VERSION")
        heading.setObjectName("heading")
        outer.addWidget(heading)
        tagline = QLabel("Thu thập từ • Gặp lại đúng lúc • Học từng thẻ")
        tagline.setObjectName("muted")
        outer.addWidget(tagline)
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs)
        self.tabs.addTab(self.build_home(), "Quả cầu")
        self.tabs.addTab(self.build_words(), "Từ vựng")
        self.tabs.addTab(self.build_dashboard(), "Dashboard")
        self.tabs.addTab(self.build_settings(), "Cài đặt")
        self.tabs.currentChanged.connect(lambda _: self.refresh_deck())

    def build_home(self):
        home = QWidget()
        h = QVBoxLayout(home)
        row = QHBoxLayout()
        row.addWidget(QLabel("QUẢ CẦU ĐANG DÙNG"))
        self.deck_combo = QComboBox()
        self.deck_combo.currentIndexChanged.connect(self.refresh_deck)
        row.addWidget(self.deck_combo, 1)
        for title, callback in (("+ TẠO", self.create_deck), ("SỬA", self.edit_deck), ("XÓA", self.delete_deck)):
            btn = QPushButton(title)
            btn.setObjectName("ghost" if title != "+ TẠO" else "")
            btn.clicked.connect(callback)
            row.addWidget(btn)
        h.addLayout(row)
        art = QHBoxLayout()
        self.deck_art, self.pokemon_art = QLabel(), QLabel()
        for label in (self.deck_art, self.pokemon_art):
            label.setAlignment(Qt.AlignCenter)
        arrow = QLabel("→")
        arrow.setObjectName("heading")
        art.addStretch()
        art.addWidget(self.deck_art)
        art.addWidget(arrow)
        art.addWidget(self.pokemon_art)
        art.addStretch()
        h.addLayout(art)
        self.deck_summary = QLabel()
        self.deck_summary.setObjectName("heading")
        self.deck_summary.setAlignment(Qt.AlignCenter)
        h.addWidget(self.deck_summary)
        self.due_label = QLabel()
        self.due_label.setAlignment(Qt.AlignCenter)
        h.addWidget(self.due_label)
        actions = QHBoxLayout()
        for title, callback in (("+ THÊM TỪ", self.add_word), ("▶ ÔN NGAY", self.review_now)):
            btn = QPushButton(title)
            btn.clicked.connect(callback)
            actions.addWidget(btn)
        h.addLayout(actions)
        h.addStretch()
        return home

    def build_words(self):
        tab = QWidget()
        w = QVBoxLayout(tab)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm theo từ, nghĩa hoặc ví dụ…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh_words)
        top.addWidget(self.search, 1)
        for title, callback in (("NHẬP CSV", self.import_csv), ("XUẤT CSV", self.export_csv)):
            btn = QPushButton(title)
            btn.setObjectName("ghost")
            btn.clicked.connect(callback)
            top.addWidget(btn)
        w.addLayout(top)
        self.word_table = QTableWidget(0, 5)
        self.word_table.setHorizontalHeaderLabels(["Từ", "Loại", "Nghĩa EN", "Nghĩa VI", "Ví dụ"])
        self.word_table.horizontalHeader().setStretchLastSection(True)
        self.word_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.word_table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.word_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.word_table.setAlternatingRowColors(True)
        self.word_table.verticalHeader().hide()
        self.word_table.cellDoubleClicked.connect(lambda *_: self.edit_word())
        w.addWidget(self.word_table)
        bottom = QHBoxLayout()
        self.word_count = QLabel()
        self.word_count.setObjectName("muted")
        bottom.addWidget(self.word_count, 1)
        for title, callback, style in (("SỬA TỪ", self.edit_word, "ghost"), ("XÓA TỪ ĐÃ CHỌN", self.delete_words, "")):
            btn = QPushButton(title)
            btn.setObjectName(style)
            btn.clicked.connect(callback)
            bottom.addWidget(btn)
        w.addLayout(bottom)
        return tab

    def build_dashboard(self):
        tab = QWidget()
        d = QVBoxLayout(tab)
        grid = QGridLayout()
        self.cards = {}
        names = (("total", "TỪ ĐÃ LƯU"), ("reviewed", "TỪ ĐÃ GẶP LẠI"), ("sessions", "LƯỢT ÔN TẬP"),
                 ("today", "THẺ HÔM NAY"), ("due", "TỪ ĐẾN HẠN"), ("accuracy", "TỈ LỆ NHỚ"),
                 ("streak", "CHUỖI NGÀY"), ("mastered", "TỪ ĐÃ THUỘC"))
        for i, (key, name) in enumerate(names):
            frame, value = stat_card(name)
            self.cards[key] = value
            grid.addWidget(frame, i // 4, i % 4)
        d.addLayout(grid)
        caption = QLabel("LƯỢT ÔN 7 NGÀY GẦN NHẤT")
        caption.setObjectName("muted")
        d.addWidget(caption)
        self.chart = BarChart()
        d.addWidget(self.chart, 1)
        return tab

    def build_settings(self):
        tab = QWidget()
        form = QFormLayout(tab)
        self.interval = QDoubleSpinBox()
        self.interval.setRange(0.1, 24.0)
        self.interval.setSingleStep(0.5)
        self.interval.setValue(float(self.store.settings("interval", 1.0)))
        self.interval.setSuffix(" giờ")
        self.batch = QSpinBox()
        self.batch.setRange(1, 50)
        self.batch.setValue(int(self.store.settings("batch", 5)))
        self.theme_box = QComboBox()
        self.theme_box.addItem("Tối (nền đen)", "dark")
        self.theme_box.addItem("Sáng (nền trắng)", "light")
        self.theme_box.setCurrentIndex(max(0, self.theme_box.findData(self.store.settings("theme", "dark"))))
        self.popup_on = QCheckBox("Tự hiện từ ngẫu nhiên trên màn hình")
        self.popup_on.setChecked(bool(self.store.settings("popup", True)))
        self.popup_scope = QComboBox()
        self.popup_scope.addItem("Tất cả quả cầu", "all")
        self.popup_scope.addItem("Chỉ quả cầu đang dùng", "deck")
        self.popup_scope.setCurrentIndex(max(0, self.popup_scope.findData(self.store.settings("popup_scope", "all"))))
        self.popup_minutes = QDoubleSpinBox()
        self.popup_minutes.setRange(0.2, 180.0)
        self.popup_minutes.setValue(float(self.store.settings("popup_minutes", 5.0)))
        self.popup_minutes.setSuffix(" phút (ngẫu nhiên ±50%)")
        self.popup_seconds = QSpinBox()
        self.popup_seconds.setRange(3, 60)
        self.popup_seconds.setValue(int(self.store.settings("popup_seconds", 10)))
        self.popup_seconds.setSuffix(" giây")
        self.auto_review = QCheckBox("Tự mở thẻ ôn tập theo chu kỳ")
        self.auto_review.setChecked(bool(self.store.settings("auto_review", True)))
        self.sound = QCheckBox("Âm thanh khi trả lời")
        self.sound.setChecked(bool(self.store.settings("sound", True)))
        self.water = QCheckBox("Nhắc uống nước và đi lại mỗi 30 phút")
        self.water.setChecked(bool(self.store.settings("water", True)))
        self.autostart = QCheckBox("Chạy cùng Windows khi đăng nhập (khởi động ẩn dưới khay)")
        self.autostart.setChecked(bool(self.store.settings("autostart", False)))
        form.addRow("Chu kỳ ôn tập", self.interval)
        form.addRow("Số từ mỗi lần", self.batch)
        form.addRow("Giao diện", self.theme_box)
        form.addRow(self.popup_on)
        form.addRow("Lấy từ", self.popup_scope)
        form.addRow("Hiện từ sau khoảng", self.popup_minutes)
        form.addRow("Hiện trong", self.popup_seconds)
        for box in (self.auto_review, self.sound, self.water, self.autostart):
            form.addRow(box)
        try_popup = QPushButton("HIỆN THỬ MỘT TỪ NGẪU NHIÊN")
        try_popup.setObjectName("ghost")
        try_popup.clicked.connect(lambda: self.show_random_word())
        form.addRow(try_popup)
        save = QPushButton("LƯU CÀI ĐẶT")
        save.clicked.connect(lambda: self.save_settings())
        form.addRow(save)
        return tab

    # ---- state -----------------------------------------------------------
    def current_deck(self):
        return self.deck_combo.currentData()

    def current_deck_row(self):
        return self.store.deck(self.current_deck())

    def refresh_all(self):
        selected = self.store.settings("selected_deck")
        self.deck_combo.blockSignals(True)
        self.deck_combo.clear()
        for deck in self.store.decks():
            self.deck_combo.addItem(deck["name"], deck["id"])
        self.deck_combo.setCurrentIndex(max(0, self.deck_combo.findData(selected)))
        self.deck_combo.blockSignals(False)
        self.refresh_deck()

    def refresh_deck(self, *_):
        deck_id = self.current_deck()
        if deck_id is None:
            return
        deck = self.current_deck_row()
        self.store.set_setting("selected_deck", deck_id)
        self.deck_art.setPixmap(picture(f"orb_{deck['orb']}.png", 170))
        self.pokemon_art.setPixmap(picture(f"pokemon_{deck['pokemon']}.png", 170))
        self.orb.set_orb(deck["orb"])
        total, reviewed, sessions, today = self.store.stats(deck_id)
        extra = self.store.detailed_stats(deck_id)
        self.orb.set_badge(extra["due"])
        self.deck_summary.setText(f"{deck['name']}  •  {deck['pokemon'].title()}  •  {total} từ")
        self.due_label.setText(f"{extra['due']} từ đã đến hạn ôn" if extra["due"] else "Chưa có từ nào đến hạn — vẫn có thể ôn thêm")
        self.tray.setToolTip(f"{deck['name']}: {total} từ, {extra['due']} đến hạn")
        accuracy = "—" if extra["accuracy"] is None else f"{round(extra['accuracy'] * 100)}%"
        values = {"total": total, "reviewed": reviewed, "sessions": sessions, "today": today,
                  "due": extra["due"], "accuracy": accuracy, "streak": extra["streak"],
                  "mastered": extra["mastered"]}
        for key, value in values.items():
            self.cards[key].setText(str(value))
        self.chart.set_data(extra["last_days"])
        self.refresh_words()

    def refresh_words(self, *_):
        deck_id = self.current_deck()
        if deck_id is None:
            return
        words = self.store.words(deck_id, self.search.text())
        self.word_table.setRowCount(len(words))
        for row, word in enumerate(words):
            for col, key in enumerate(("term", "part_of_speech", "meaning_en", "meaning_vi", "example")):
                item = QTableWidgetItem(word[key])
                item.setData(Qt.UserRole, word["id"])
                self.word_table.setItem(row, col, item)
        self.word_table.resizeColumnsToContents()
        total = self.store.stats(deck_id)[0]
        self.word_count.setText(f"{len(words)} / {total} từ")

    def selected_word_ids(self):
        rows = {i.row() for i in self.word_table.selectedItems()}
        return [self.word_table.item(r, 0).data(Qt.UserRole) for r in sorted(rows)]

    # ---- decks -------------------------------------------------------------
    def create_deck(self):
        dialog = DeckDialog(self)
        if dialog.exec() != DeckDialog.Accepted:
            return
        try:
            deck_id = self.store.add_deck(*dialog.values())
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, "Tên đã có", "Một quả cầu đã dùng tên này.")
            return
        self.store.set_setting("selected_deck", deck_id)
        self.refresh_all()

    def edit_deck(self):
        dialog = DeckDialog(self, self.current_deck_row(), title="Sửa quả cầu")
        if dialog.exec() != DeckDialog.Accepted:
            return
        try:
            self.store.update_deck(self.current_deck(), *dialog.values())
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, "Tên đã có", "Một quả cầu đã dùng tên này.")
            return
        self.refresh_all()

    def delete_deck(self):
        deck = self.current_deck_row()
        if len(self.store.decks()) <= 1:
            QMessageBox.information(self, "Không thể xóa", "Cần giữ lại ít nhất một quả cầu.")
            return
        total = self.store.stats(deck["id"])[0]
        if QMessageBox.question(self, "Xóa quả cầu",
                                f"Xóa “{deck['name']}” cùng {total} từ bên trong? Không thể hoàn tác.") != QMessageBox.Yes:
            return
        self.store.delete_deck(deck["id"])
        self.store.set_setting("selected_deck", None)
        self.refresh_all()

    def first_setup(self):
        dialog = SetupDialog(self, self.current_deck_row())
        if dialog.exec() != SetupDialog.Accepted:
            return
        self.store.update_deck(self.current_deck(), *dialog.values())
        self.interval.setValue(dialog.hours.value())
        self.batch.setValue(dialog.count.value())
        self.water.setChecked(dialog.water.isChecked())
        self.autostart.setChecked(dialog.autostart.isChecked())
        if self.save_settings(show_message=False):
            self.store.set_setting("onboarded", True)
        self.refresh_all()

    # ---- words -------------------------------------------------------------
    def add_word(self):
        dialog = WordDialog(self)
        if dialog.exec() != WordDialog.Accepted:
            return
        try:
            self.store.add_word(self.current_deck(), *dialog.values())
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, "Từ đã có", "Từ này đã nằm trong quả cầu hiện tại.")
            return
        self.refresh_deck()
        self.tray.showMessage("Đã bắt được từ mới!", dialog.term.text().strip(), QSystemTrayIcon.Information, 3000)

    def edit_word(self):
        ids = self.selected_word_ids()
        if len(ids) != 1:
            QMessageBox.information(self, "Sửa từ", "Hãy chọn đúng một từ để sửa.")
            return
        word = next((w for w in self.store.words(self.current_deck()) if w["id"] == ids[0]), None)
        if word is None:
            return
        dialog = WordDialog(self, word)
        if dialog.exec() != WordDialog.Accepted:
            return
        try:
            self.store.update_word(ids[0], *dialog.values())
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, "Từ đã có", "Từ này đã nằm trong quả cầu hiện tại.")
            return
        self.refresh_deck()

    def delete_words(self):
        ids = self.selected_word_ids()
        if not ids:
            return
        if QMessageBox.question(self, "Xóa từ", f"Xóa {len(ids)} từ đã chọn khỏi bộ từ?") == QMessageBox.Yes:
            self.store.delete_words(ids)
            self.refresh_deck()

    def import_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Nhập từ vựng từ CSV", "", "CSV (*.csv)")
        if not path:
            return
        try:
            added, skipped = self.store.import_csv(self.current_deck(), path)
        except (OSError, UnicodeDecodeError) as exc:
            QMessageBox.warning(self, "Không đọc được file", str(exc))
            return
        self.refresh_deck()
        QMessageBox.information(self, "Nhập CSV", f"Đã thêm {added} từ, bỏ qua {skipped} dòng "
                                "(trùng từ hoặc thiếu từ/nghĩa tiếng Việt).\n"
                                "Các cột: term, part_of_speech, meaning_en, meaning_vi, example.")

    def export_csv(self):
        name = self.current_deck_row()["name"]
        path, _ = QFileDialog.getSaveFileName(self, "Xuất từ vựng ra CSV", f"{name}.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            count = self.store.export_csv(self.current_deck(), path)
        except OSError as exc:
            QMessageBox.warning(self, "Không ghi được file", str(exc))
            return
        QMessageBox.information(self, "Xuất CSV", f"Đã xuất {count} từ.")

    # ---- review / reminders -------------------------------------------------
    def review_now(self):
        if self.review is not None:
            bring_to_front(self.review)
            return
        deck = self.current_deck_row()
        words = self.store.next_batch(deck["id"], self.batch.value())
        if not words:
            QMessageBox.information(self, "Chưa có từ", "Hãy thêm từ vựng vào quả cầu trước nhé.")
            return
        self.review = ReviewDialog(self.store, words, deck["orb"], deck["pokemon"], self.sound.isChecked())
        self.review.setAttribute(Qt.WA_DeleteOnClose)
        self.review.finished.connect(self.review_closed)
        bring_to_front(self.review)

    def review_closed(self, _):
        self.review = None
        self.store.set_setting("next_review", time.time() + self.interval.value() * 3600)
        self.refresh_deck()

    def schedule_popup(self):
        """Arm the timer for the next random word, 0.5x-1.5x of the chosen interval."""
        self.popup_timer.stop()
        if self.popup_on.isChecked():
            minutes = self.popup_minutes.value() * random.uniform(0.5, 1.5)
            self.popup_timer.start(max(5000, int(minutes * 60000)))

    def popup_due(self):
        paused = time.time() < self.store.settings("paused_until", 0)
        if not paused and self.review is None:
            self.show_random_word(quiet=True)
        self.schedule_popup()

    def show_random_word(self, quiet=False):
        scope = None if self.popup_scope.currentData() == "all" else self.current_deck()
        word = self.store.pick_popup_word(scope)
        if word is None:
            if not quiet:
                QMessageBox.information(self, "Chưa có từ", "Hãy thêm từ vựng vào quả cầu trước nhé.")
            return
        deck = self.store.deck(word["deck_id"])
        self.store.mark_shown(word["id"])
        state = ("đã thuộc" if self.store.mastery(word) >= 1 else "đang nhớ" if word["reps"] > 0 else "chưa thuộc")
        self.popup.show_word(word, deck["pokemon"], self.popup_seconds.value(),
                             f"{deck['name']} • {state} • hiện lần thứ {word['shown_count'] + 1}")

    def popup_answered(self, word_id, ok):
        self.store.record_review(word_id, ok)
        self.refresh_deck()

    def snooze(self):
        until = time.time() + 3600
        self.store.set_setting("paused_until", until)
        self.tray.showMessage("Đã hoãn nhắc", "Các lời nhắc sẽ tạm nghỉ 1 giờ.", QSystemTrayIcon.Information, 3000)

    def tick(self):
        now = time.time()
        if now < self.store.settings("paused_until", 0):
            return
        if now >= self.store.settings("next_review", now + 1):
            self.store.set_setting("next_review", now + self.interval.value() * 3600)
            if self.auto_review.isChecked() and self.review is None and self.store.words(self.current_deck()):
                self.review_now()
        if self.water.isChecked() and now >= self.store.settings("next_water", now + 1):
            self.store.set_setting("next_water", now + WATER_SECONDS)
            self.tray.showMessage("Nghỉ một chút nhé!", "Uống nước và đứng dậy đi lại vài phút 💧",
                                  QSystemTrayIcon.Information, 10000)

    def save_settings(self, show_message=True):
        try:
            set_autostart(self.autostart.isChecked())
        except OSError as exc:
            QMessageBox.warning(self, "Không thể lưu khởi động cùng Windows", str(exc))
            return False
        now = time.time()
        for key, value in (("interval", self.interval.value()), ("batch", self.batch.value()),
                           ("water", self.water.isChecked()), ("autostart", self.autostart.isChecked()),
                           ("auto_review", self.auto_review.isChecked()), ("sound", self.sound.isChecked()),
                           ("theme", self.theme_box.currentData()),
                           ("popup", self.popup_on.isChecked()), ("popup_minutes", self.popup_minutes.value()),
                           ("popup_seconds", self.popup_seconds.value()),
                           ("popup_scope", self.popup_scope.currentData()),
                           ("next_review", now + self.interval.value() * 3600),
                           ("next_water", now + WATER_SECONDS)):
            self.store.set_setting(key, value)
        QApplication.instance().setStyleSheet(theme.build_style(self.theme_box.currentData()))
        self.chart.update()
        self.schedule_popup()
        if show_message:
            QMessageBox.information(self, "Đã lưu", "Cài đặt mới đã được áp dụng.")
        return True

    # ---- window / orb --------------------------------------------------------
    def toggle_orb(self):
        visible = not self.orb.isVisible()
        self.orb.setVisible(visible)
        self.store.set_setting("orb_visible", visible)

    def save_orb_position(self, x, y):
        self.store.set_setting("orb_x", x)
        self.store.set_setting("orb_y", y)

    def show_main(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        self.hide()
        event.ignore()
        if not self.hint_shown:
            self.hint_shown = True
            self.tray.showMessage("Vẫn đang chạy", "Ứng dụng nằm ở khay hệ thống. Chọn Thoát trong menu khay để tắt hẳn.",
                                  QSystemTrayIcon.Information, 4000)

    def quit_app(self):
        self.timer.stop()
        self.popup_timer.stop()
        self.popup.close()
        self.tray.hide()
        self.orb.close()
        self.store.close()
        QApplication.instance().quit()


def run():
    app = QApplication(sys.argv)
    app.setWindowIcon(app_icon())
    lock = QLockFile(str(data_dir() / "app.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(None, "Đang chạy", "Vocal Reminder Poke đã chạy trên máy này.")
        return 0
    app.setQuitOnLastWindowClosed(False)
    store = Store()
    app.setStyleSheet(theme.build_style(store.settings("theme", "dark")))
    window = MainWindow(store)
    if "--minimized" not in sys.argv[1:] or not window.store.settings("onboarded", False):
        window.show()
    result = app.exec()
    lock.unlock()
    return result
