"""Reusable widgets: floating orb, dialogs, review card and a tiny bar chart."""

import math
import random
import sys

from PySide6.QtCore import QEvent, QPoint, QPropertyAnimation, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QMenu, QMessageBox, QProgressBar, QPushButton, QSpinBox, QTextEdit,
    QVBoxLayout, QWidget,
)

from . import theme
from .matching import is_close
from .theme import BALL_NAMES, ORBS, POKEMON, orb_icon, picture, pokemon_icon


def beep(ok):
    if sys.platform == "win32":
        import winsound
        winsound.MessageBeep(winsound.MB_OK if ok else winsound.MB_ICONHAND)


def clamp_to_screen(point, width, height):
    """Keep a widget of the given size fully visible on the screen nearest to point."""
    screen = QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()
    area = screen.availableGeometry()
    x = min(max(point.x(), area.left()), area.right() - width)
    y = min(max(point.y(), area.top()), area.bottom() - height)
    return QPoint(x, y)


class Orb(QWidget):
    """Draggable always-on-top orb. Click = add word; right click = menu."""
    moved = Signal(int, int)

    def __init__(self, on_click, menu_actions):
        super().__init__()
        self.on_click, self.menu_actions = on_click, menu_actions
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(94, 104)
        self.setToolTip("Bấm để thêm từ • kéo để di chuyển • chuột phải để mở menu")
        self.label = QLabel(self)
        self.label.setGeometry(7, 4, 80, 80)
        self.label.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hint = QLabel("+ TỪ MỚI", self)
        self.hint.setGeometry(0, 83, 94, 20)
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setStyleSheet(f"background:#22222a; color:#fff6df; border:1px solid #34343c; border-radius:9px; font:600 10px 'Segoe UI'")
        self.hint.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.drag_start = self.start_pos = None
        self.phase = 0.0
        self.bob = QTimer(self)
        self.bob.timeout.connect(self._bob)
        self.bob.start(60)

    def _bob(self):
        if self.drag_start is not None or not self.isVisible():
            return
        self.phase += 0.2
        self.label.move(7, 4 + round(3 * math.sin(self.phase)))

    def set_orb(self, name):
        self.label.setPixmap(picture(f"orb_{name}.png", 80))

    def set_badge(self, due):
        self.hint.setText(f"+ TỪ MỚI • {due}" if due else "+ TỪ MỚI")

    def place(self, x, y):
        self.move(clamp_to_screen(QPoint(x, y), self.width(), self.height()))

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        for title, callback in self.menu_actions:
            menu.addAction(title, callback)
        menu.exec(event.globalPos())

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_start = event.globalPosition().toPoint()
            self.start_pos = self.pos()

    def mouseMoveEvent(self, event):
        if self.drag_start is not None and event.buttons() & Qt.LeftButton:
            target = self.start_pos + event.globalPosition().toPoint() - self.drag_start
            self.move(clamp_to_screen(target, self.width(), self.height()))

    def mouseReleaseEvent(self, event):
        if self.drag_start is None:
            return
        delta = event.globalPosition().toPoint() - self.drag_start
        self.drag_start = None
        if delta.manhattanLength() < 6:
            self.on_click()
        else:
            self.moved.emit(self.x(), self.y())


class WordDialog(QDialog):
    def __init__(self, parent=None, word=None):
        super().__init__(parent)
        self.setWindowTitle("Sửa từ vựng" if word else "Bắt từ vựng mới")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        header = QLabel("✦ SỬA TỪ" if word else "✦ THÊM TỪ VÀO QUẢ CẦU")
        header.setObjectName("heading")
        layout.addWidget(header)
        form = QFormLayout()
        self.term = QLineEdit()
        self.kind = QComboBox()
        self.kind.setEditable(True)
        self.kind.addItems(["", "noun", "verb", "adjective", "adverb", "phrase", "other"])
        self.en = QLineEdit()
        self.vi = QLineEdit()
        self.example = QTextEdit()
        self.example.setAcceptRichText(False)
        self.example.setFixedHeight(90)
        self.example.setTabChangesFocus(True)
        for label, widget in (("Từ vựng *", self.term), ("Loại từ", self.kind),
                              ("Ý nghĩa tiếng Anh", self.en), ("Ý nghĩa tiếng Việt *", self.vi),
                              ("Ví dụ", self.example)):
            form.addRow(label, widget)
        layout.addLayout(form)
        if word:
            self.term.setText(word["term"])
            self.kind.setCurrentText(word["part_of_speech"])
            self.en.setText(word["meaning_en"])
            self.vi.setText(word["meaning_vi"])
            self.example.setPlainText(word["example"])
        buttons = QHBoxLayout()
        save = QPushButton("LƯU TỪ")
        save.setDefault(True)
        save.clicked.connect(self.validate)
        cancel = QPushButton("HỦY")
        cancel.setObjectName("ghost")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(save)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)
        self.term.returnPressed.connect(self.vi.setFocus)
        self.vi.returnPressed.connect(self.validate)
        self.term.setFocus()

    def validate(self):
        if not self.term.text().strip() or not self.vi.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Hãy điền từ vựng và ý nghĩa tiếng Việt.")
            return
        self.accept()

    def values(self):
        return (self.term.text(), self.kind.currentText(), self.en.text(),
                self.vi.text(), self.example.toPlainText())


class DeckDialog(QDialog):
    """Create or edit a deck: name, ball and companion Pokémon with live preview."""

    def __init__(self, parent=None, deck=None, title="Tạo quả cầu mới", name=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(430)
        self.form = QFormLayout(self)
        self.name = QLineEdit(deck["name"] if deck else name)
        self.name.setPlaceholderText("Ví dụ: Tiếng Anh công sở")
        self.orb = QComboBox()
        for key in ORBS:
            self.orb.addItem(orb_icon(key), BALL_NAMES[key], key)
        self.pokemon = QComboBox()
        for key in POKEMON:
            self.pokemon.addItem(pokemon_icon(key), key.title(), key)
        if deck:
            self.orb.setCurrentIndex(max(0, self.orb.findData(deck["orb"])))
            self.pokemon.setCurrentIndex(max(0, self.pokemon.findData(deck["pokemon"])))
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.form.addRow(self.preview)
        self.form.addRow("Tên bộ từ", self.name)
        self.form.addRow("Quả cầu", self.orb)
        self.form.addRow("Pokémon", self.pokemon)
        self.extra_rows()
        self.ok = QPushButton("LƯU" if deck else "TẠO")
        self.ok.setDefault(True)
        self.ok.clicked.connect(self.validate)
        self.form.addRow(self.ok)
        self.orb.currentIndexChanged.connect(self.update_preview)
        self.pokemon.currentIndexChanged.connect(self.update_preview)
        self.update_preview()

    def extra_rows(self):
        """Hook for subclasses to add rows before the confirm button."""

    def update_preview(self):
        self.preview.setText("")
        canvas = QPixmap(220, 100)
        canvas.fill(Qt.transparent)
        painter = QPainter(canvas)
        painter.drawPixmap(10, 10, picture(f"orb_{self.orb.currentData()}.png", 80))
        painter.setPen(QColor(theme.ACCENT))
        painter.drawText(QRect(95, 40, 30, 20), Qt.AlignCenter, "→")
        painter.drawPixmap(130, 10, picture(f"pokemon_{self.pokemon.currentData()}.png", 80))
        painter.end()
        self.preview.setPixmap(canvas)

    def validate(self):
        if not self.name.text().strip():
            QMessageBox.warning(self, "Thiếu tên", "Hãy đặt tên cho bộ từ.")
            return
        self.accept()

    def values(self):
        return self.name.text().strip(), self.orb.currentData(), self.pokemon.currentData()


class SetupDialog(DeckDialog):
    """First-run dialog: the first deck plus reminder preferences."""

    def __init__(self, parent=None, deck=None):
        super().__init__(parent, deck, title="Thiết lập lần đầu", name="Bộ từ đầu tiên")
        self.form.insertRow(0, self.make_title())
        self.ok.setText("BẮT ĐẦU")

    def make_title(self):
        title = QLabel("CHÀO MỪNG ĐẾN POKE REVIEW ✦")
        title.setObjectName("heading")
        return title

    def extra_rows(self):
        self.hours = QDoubleSpinBox()
        self.hours.setRange(0.1, 24)
        self.hours.setValue(1)
        self.hours.setSuffix(" giờ")
        self.count = QSpinBox()
        self.count.setRange(1, 50)
        self.count.setValue(5)
        self.water = QCheckBox("Nhắc uống nước và đi lại mỗi 30 phút")
        self.water.setChecked(True)
        self.autostart = QCheckBox("Chạy cùng Windows khi đăng nhập")
        self.autostart.setChecked(True)
        self.form.addRow("Chu kỳ ôn", self.hours)
        self.form.addRow("Số từ mỗi lần", self.count)
        self.form.addRow(self.water)
        self.form.addRow(self.autostart)


def bring_to_front(widget):
    """Pop a window above everything, even if the app is minimized or hidden in the tray."""
    widget.setWindowState((widget.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
    widget.show()
    widget.raise_()
    if sys.platform == "win32":
        try:  # Windows refuses focus to background apps; a synthetic Alt tap lifts that lock.
            import ctypes
            user32 = ctypes.windll.user32
            user32.keybd_event(0x12, 0, 0, 0)
            user32.keybd_event(0x12, 0, 2, 0)
            user32.SetForegroundWindow(int(widget.winId()))
        except Exception:
            pass
    widget.activateWindow()
    QApplication.alert(widget, 0)


class ReviewDialog(QDialog):
    """Flashcards: type the Vietnamese meaning, get a forgiving check.

    Right answers (or answers you overrule) feed the spaced-repetition schedule.
    Stages: ask -> pass | fail -> next card.
    """

    def __init__(self, store, words, orb, pokemon, sound=True, parent=None):
        super().__init__(parent)
        self.store, self.words, self.index = store, words, 0
        self.orb, self.pokemon, self.sound = orb, pokemon, sound
        self.correct, self.stage = 0, "ask"
        self.setWindowFlags(Qt.Window | Qt.WindowStaysOnTopHint | Qt.WindowTitleHint
                            | Qt.WindowCloseButtonHint | Qt.WindowMinimizeButtonHint)
        self.setWindowTitle("Poké Review • đến giờ ôn từ!")
        self.setMinimumSize(540, 600)
        layout = QVBoxLayout(self)
        self.mascot = QLabel()
        self.mascot.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.mascot)
        self.progress = QProgressBar()
        self.progress.setRange(0, len(words))
        self.progress.setFormat("THẺ %v / %m")
        layout.addWidget(self.progress)
        self.term = QLabel()
        self.term.setObjectName("cardTerm")
        self.term.setAlignment(Qt.AlignCenter)
        self.term.setWordWrap(True)
        layout.addWidget(self.term)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Gõ nghĩa (không cần dấu, đúng ý chính là được) • Space = không biết")
        self.input.installEventFilter(self)
        layout.addWidget(self.input)
        self.verdict = QLabel()
        self.verdict.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.verdict)
        self.details = QLabel()
        self.details.setObjectName("details")
        self.details.setWordWrap(True)
        self.details.setAlignment(Qt.AlignCenter)
        self.details.setMinimumHeight(120)
        layout.addWidget(self.details, 1)
        self.buttons = {}
        for stage, items in (("ask", (("check", "KIỂM TRA  (Enter)", ""), ("skip", "KHÔNG BIẾT  (Space)", "ghost"))),
                             ("pass", (("next", "TIẾP THEO →  (Enter)", "good"),)),
                             ("fail", (("bad", "✗  CHƯA NHỚ  (A)", "bad"), ("good", "✓  TÍNH LÀ ĐÚNG  (D)", "good")))):
            holder = QWidget()
            row = QHBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            for key, text, style in items:
                button = QPushButton(text)
                button.setObjectName(style)
                button.setAutoDefault(False)
                row.addWidget(button)
                self.buttons[key] = button
            layout.addWidget(holder)
            self.buttons[stage] = holder
        self.close_button = QPushButton("ĐÓNG")
        self.close_button.setAutoDefault(False)
        self.close_button.clicked.connect(self.accept)
        layout.addWidget(self.close_button)
        self.buttons["check"].clicked.connect(self.check)
        self.buttons["skip"].clicked.connect(self.give_up)
        self.buttons["next"].clicked.connect(self.next_card)
        self.buttons["bad"].clicked.connect(lambda: self.resolve(False))
        self.buttons["good"].clicked.connect(self.overrule)
        self.render()

    # -- keyboard ------------------------------------------------------------
    def eventFilter(self, obj, event):
        """Space on an empty answer box = "don't know" (typed spaces still work)."""
        if (obj is self.input and event.type() == QEvent.KeyPress and event.key() == Qt.Key_Space
                and self.stage == "ask" and not self.input.text()):
            self.give_up()
            return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        """After a miss: A = not remembered, D = remembered anyway."""
        if self.stage == "fail" and not event.isAutoRepeat():
            if event.key() == Qt.Key_A:
                self.resolve(False)
                return
            if event.key() == Qt.Key_D:
                self.resolve(True)
                return
        super().keyPressEvent(event)

    # -- stages ------------------------------------------------------------
    def show_stage(self, stage, default=None):
        self.stage = stage
        for name in ("ask", "pass", "fail"):
            self.buttons[name].setVisible(name == stage)
        self.input.setVisible(stage == "ask")
        self.close_button.setVisible(stage == "done")
        if default:
            self.buttons[default].setDefault(True)
            self.buttons[default].setFocus()

    def set_state(self, state):
        self.term.setProperty("state", state)
        self.term.style().unpolish(self.term)
        self.term.style().polish(self.term)

    def render(self):
        word = self.words[self.index]
        self.mascot.setPixmap(picture(f"pokemon_{self.pokemon}.png", 120))
        self.progress.setValue(self.index)
        self.set_state("")
        self.term.setText(word["term"])
        self.input.clear()
        self.verdict.setText("")
        self.details.setText("Nghĩ xem từ này nghĩa là gì, gõ vào ô trên rồi nhấn Enter ✦")
        self.show_stage("ask", "check")
        self.input.setFocus()

    def word_details(self, word):
        parts = [f"[{word['part_of_speech']}]" if word["part_of_speech"] else "",
                 word["meaning_en"], word["meaning_vi"],
                 f"Ví dụ: {word['example']}" if word["example"] else ""]
        return "\n".join(p for p in parts if p)

    def check(self):
        word = self.words[self.index]
        typed = self.input.text().strip()
        if not typed:
            self.verdict.setText("Hãy gõ nghĩa của từ — hoặc bấm KHÔNG BIẾT")
            self.input.setFocus()
            return
        self.details.setText(self.word_details(word))
        if is_close(typed, word["meaning_vi"]):
            self.record(True)
            self.verdict.setText("✓ Chính xác!")
            self.buttons["next"].setText("TIẾP THEO →  (Enter)")
            self.show_stage("pass", "next")
        else:
            self.verdict.setText("✗ Chưa khớp — đáp án ở bên dưới")
            self.set_state("bad")
            self.show_stage("fail", "bad")

    def give_up(self):
        """Don't know: counts as not remembered, but show the meaning so it can be learned."""
        self.record(False)
        self.details.setText(self.word_details(self.words[self.index]))
        self.verdict.setText("Không sao — đọc nghĩa rồi nhớ lần sau nhé!")
        self.buttons["next"].setText("ĐÃ ĐỌC • TIẾP THEO →  (Enter / Space)")
        self.show_stage("pass", "next")

    def overrule(self):
        self.resolve(True)

    def record(self, ok):
        self.store.record_review(self.words[self.index]["id"], ok)
        self.correct += ok
        self.set_state("ok" if ok else "bad")
        if self.sound:
            beep(ok)

    def resolve(self, ok):
        """Fail-stage decision (or a skip): record it, then move on."""
        self.record(ok)
        self.next_card()

    def next_card(self):
        self.index += 1
        if self.index < len(self.words):
            self.render()
            return
        total = len(self.words)
        self.progress.setValue(total)
        self.mascot.setPixmap(picture(f"orb_{self.orb}.png", 120))
        self.set_state("")
        self.term.setText("HOÀN THÀNH! ✦")
        self.verdict.setText(f"Nhớ {self.correct}/{total} từ")
        self.details.setText(("Xuất sắc!" if self.correct == total else "Những từ chưa nhớ sẽ sớm quay lại.")
                             + "\nLinh vật đã trở về quả cầu.")
        self.show_stage("done")
        self.close_button.setDefault(True)
        self.close_button.setFocus()


class BarChart(QWidget):
    """Minimal bar chart: list of (date, value)."""

    def __init__(self):
        super().__init__()
        self.data = []
        self.setMinimumHeight(170)

    def set_data(self, data):
        self.data = data
        self.update()

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.PANEL))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 14, 14)
        if not self.data:
            return
        top = max(1, max(v for _, v in self.data))
        w, h = self.width(), self.height()
        slot = (w - 20) / len(self.data)
        for i, (day, value) in enumerate(self.data):
            bar_h = int((h - 52) * value / top)
            x = int(10 + i * slot + slot * 0.18)
            bar_w = int(slot * 0.64)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(theme.ACCENT if i == len(self.data) - 1 else theme.BTN))
            painter.drawRoundedRect(x, h - 26 - bar_h, bar_w, max(bar_h, 4), 6, 6)
            painter.setPen(QColor(theme.TEXT))
            painter.drawText(QRect(x - 6, h - 26 - bar_h - 18, bar_w + 12, 16), Qt.AlignCenter, str(value))
            painter.setPen(QColor(theme.MUTED))
            painter.drawText(QRect(x - 6, h - 22, bar_w + 12, 18), Qt.AlignCenter, day.strftime("%d/%m"))
        painter.setPen(QColor(theme.BORDER))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(0, 0, w - 1, h - 1, 14, 14)


class WordPopup(QWidget):
    """A small card that fades in at a random spot on the screen, shows a word,
    reveals its meaning a moment later, then fades away. Click to dismiss."""
    WIDTH = 360
    answered = Signal(int, bool)

    def __init__(self):
        super().__init__()
        self.word_id = None
        self.drag_offset = None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedWidth(self.WIDTH)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.frame = QFrame()
        outer.addWidget(self.frame)
        row = QHBoxLayout(self.frame)
        row.setContentsMargins(14, 12, 16, 12)
        self.sprite = QLabel()
        self.sprite.setFixedWidth(64)
        row.addWidget(self.sprite)
        col = QVBoxLayout()
        row.addLayout(col, 1)
        self.term = QLabel()
        self.term.setWordWrap(True)
        self.details = QLabel()
        self.details.setWordWrap(True)
        self.meta = QLabel()
        head = QHBoxLayout()
        head.addWidget(self.term, 1)
        close = QPushButton("✕")
        close.setToolTip("Tắt thẻ")
        close.setCursor(Qt.PointingHandCursor)
        close.setFixedSize(24, 24)
        close.setStyleSheet("QPushButton { padding:0; border-radius:12px; background:transparent; font-size:12px; }"
                            "QPushButton:hover { background:#ff7b7b; color:#1a1a1a; }")
        close.clicked.connect(self._dismiss)
        head.addWidget(close, 0, Qt.AlignTop)
        col.addLayout(head)
        col.addWidget(self.details)
        col.addWidget(self.meta)
        self.buttons = QWidget()
        brow = QHBoxLayout(self.buttons)
        brow.setContentsMargins(0, 4, 0, 0)
        for text, name, ok in (("✗ Chưa nhớ", "bad", False), ("✓ Nhớ rồi", "good", True)):
            button = QPushButton(text)
            button.setObjectName(name)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _=False, ok=ok: self._answer(ok))
            brow.addWidget(button)
        col.addWidget(self.buttons)
        self.fade = QPropertyAnimation(self, b"windowOpacity", self)
        self.fade.finished.connect(self._faded)
        self.reveal_timer = QTimer(self, singleShot=True)
        self.reveal_timer.timeout.connect(self._reveal)
        self.out_timer = QTimer(self, singleShot=True)
        self.out_timer.timeout.connect(lambda: self._animate(1.0, 0.0, 700))

    def show_word(self, word, pokemon, seconds=10, meta=""):
        for timer in (self.reveal_timer, self.out_timer):
            timer.stop()
        self.fade.stop()
        self.frame.setStyleSheet(f"QFrame {{ background:{theme.PANEL}; border:2px solid {theme.ACCENT}; border-radius:16px; }}"
                                 "QLabel { background:transparent; border:none; }")
        self.term.setStyleSheet(f"font:600 22px 'Segoe UI'; color:{theme.ACCENT};")
        self.details.setStyleSheet(f"font:13px 'Segoe UI'; color:{theme.TEXT};")
        self.meta.setStyleSheet(f"font:11px 'Segoe UI'; color:{theme.MUTED};")
        self.meta.setText(meta)
        self.buttons.hide()
        self.word_id = word["id"]
        self.sprite.setPixmap(picture(f"pokemon_{pokemon}.png", 56))
        pos = f"  [{word['part_of_speech']}]" if word["part_of_speech"] else ""
        self.term.setText(word["term"] + pos)
        parts = [word["meaning_en"], word["meaning_vi"], f"“{word['example']}”" if word["example"] else ""]
        self._details_text = "\n".join(p for p in parts if p)
        self.details.setText("· · ·")
        self.adjustSize()
        screen = QGuiApplication.primaryScreen().availableGeometry()
        spot = QPoint(random.randint(screen.left(), max(screen.left(), screen.right() - self.WIDTH)),
                      random.randint(screen.top(), max(screen.top(), screen.bottom() - 220)))
        self.move(clamp_to_screen(spot, self.width(), self.height() + 120))
        self.setWindowOpacity(0.0)
        self.show()
        self._animate(0.0, 1.0, 450)
        self.reveal_timer.start(int(seconds * 1000 * 0.35))
        self.out_timer.start(max(1500, int(seconds * 1000) - 700))

    def _reveal(self):
        self.details.setText(self._details_text)
        self.buttons.show()
        self.adjustSize()
        self.move(clamp_to_screen(self.pos(), self.width(), self.height()))

    def _animate(self, start, end, ms):
        self.fade.stop()
        self.fade.setStartValue(start)
        self.fade.setEndValue(end)
        self.fade.setDuration(ms)
        self.fade.start()

    def _faded(self):
        if self.windowOpacity() < 0.05:
            self.hide()

    def _dismiss(self):
        self.reveal_timer.stop()
        self.out_timer.stop()
        self._animate(self.windowOpacity(), 0.0, 250)

    def _answer(self, ok):
        self.answered.emit(self.word_id, ok)
        self._dismiss()

    def mousePressEvent(self, event):
        """Drag the card anywhere; a plain click no longer closes it (use ✕)."""
        if event.button() == Qt.LeftButton:
            self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.out_timer.stop()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(clamp_to_screen(event.globalPosition().toPoint() - self.drag_offset,
                                      self.width(), self.height()))

    def mouseReleaseEvent(self, event):
        if self.drag_offset is not None:
            self.drag_offset = None
            self.unsetCursor()
            self.out_timer.start(8000)  # give time to read after moving it

    def enterEvent(self, event):
        """Hovering pauses the countdown so there is time to answer."""
        self.out_timer.stop()
        if self.windowOpacity() < 1.0:
            self._animate(self.windowOpacity(), 1.0, 150)

    def leaveEvent(self, event):
        if self.isVisible() and self.windowOpacity() > 0.05:
            self.out_timer.start(2500)
