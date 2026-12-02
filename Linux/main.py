import sys
import re
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout,
    QVBoxLayout, QPushButton, QLabel, QTextEdit,
    QFrame, QComboBox
)
from PySide6.QtCore import Qt, QThread, Signal
from analyzer import pobierz_losowania, base_report, sprawdz, report_compare, report_analysis, report_combos


class FetchWorker(QThread):
    finished_data = Signal(object)
    error = Signal(str)

    def run(self):
        try:
            records = pobierz_losowania()
            if not records:
                raise ValueError("Brak wyników losowań")
            self.finished_data.emit(records)
        except Exception as exc:
            self.error.emit(str(exc))


class AnalysisWorker(QThread):
    result_ready = Signal(object)
    error = Signal(str)

    def __init__(self, current, records):
        super().__init__()
        self.current = current
        self.records = records

    def run(self):
        try:
            records = self.records
            if records is None:
                records = pobierz_losowania()

            report = report_analysis(self.current, records)
            self.result_ready.emit((report, records))

        except Exception as exc:
            self.error.emit(str(exc))


class CombosWorker(QThread):
    result_ready = Signal(object)
    error = Signal(str)

    def __init__(self, current, records):
        super().__init__()
        self.current = current
        self.records = records

    def run(self):
        try:
            records = self.records
            if records is None:
                records = pobierz_losowania()

            report = report_combos(self.current, records)
            self.result_ready.emit((report, records))

        except Exception as exc:
            self.error.emit(str(exc))


class MultiMultiAnalyzer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Multi Multi Analyzer 3.8")
        self.resize(1100, 720)
        self.setMinimumSize(800, 550)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)

        sidebar = QFrame()
        sidebar.setFixedWidth(340)
        sidebar.setObjectName("sidebar")
        menu = QVBoxLayout(sidebar)

        title = QLabel("MULTI MULTI\nANALYZER 3.8")
        title.setAlignment(Qt.AlignCenter)
        title.setObjectName("title")
        menu.addWidget(title)

        actions = [
            "Pobierz ostatnie losowanie",
            "Oblicz wpisane liczby",
            "Porównaj 31 losowań",
            "Analizuj i typuj",
            "Generuj kombinacje 6–10",
            "Pozostałe liczby",
            "Porównaj wybraną grupę",
            "Analizuj i typuj wybraną grupę",
            "Generuj kombinacje wybranej grupy 6–10",
            "Porównaj wszystkie zestawy"
        ]

        self.buttons = {}
        for name in actions:
            button = QPushButton(name)
            button.setMinimumHeight(45)
            menu.addWidget(button)
            self.buttons[name] = button

        menu.addStretch()
        author = QLabel(
            "Autor: Wiktor Czaja\n"
            "Tel. +48 606 981 693\n"
            "E-mail: wiktorc80@gmail.com\n"
            "© 2026 Wiktor Czaja"
        )
        author.setAlignment(Qt.AlignCenter)
        author.setWordWrap(True)
        author.setStyleSheet(
            "color: #55B8FF; font-size: 12px; padding: 8px;"
        )
        menu.addWidget(author)


        menu.addWidget(QLabel("Linux LMDE 7 | Wersja 3.8"))
        layout.addWidget(sidebar)

        content = QVBoxLayout()
        heading = QLabel("PANEL ANALIZY")
        heading.setObjectName("heading")
        content.addWidget(heading)

        content.addWidget(QLabel("Wprowadź 20 liczb:"))
        self.entry = QTextEdit()
        self.entry.setMaximumHeight(65)
        self.entry.setPlaceholderText(
            "Wpisz 20 liczb oddzielonych spacjami lub przecinkami"
        )
        content.addWidget(self.entry)

        self.group_picker = QComboBox()
        self.group_picker.addItem("Wszystkie grupy")
        self.group_picker.setMinimumHeight(38)
        self.group_picker.currentTextChanged.connect(
            self.show_selected_group
        )
        content.addWidget(self.group_picker)

        self.status = QLabel("Status: Gotowy")
        content.addWidget(self.status)

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText(
            "Tutaj pojawią się wyniki analizy..."
        )
        content.addWidget(self.output)

        layout.addLayout(content, 1)

        self.records = None
        self.current = {'nums': None, 'timestamp': None, 'desc': ''}
        self.worker = None

        self.buttons["Pozostałe liczby"].clicked.connect(
            self.show_remaining
        )

        self.buttons["Generuj kombinacje 6–10"].clicked.connect(
            self.combos
        )

        self.buttons["Analizuj i typuj"].clicked.connect(
            self.analyze
        )

        self.buttons["Porównaj 31 losowań"].clicked.connect(
            self.compare
        )

        self.buttons["Oblicz wpisane liczby"].clicked.connect(
            self.manual
        )

        self.buttons["Pobierz ostatnie losowanie"].clicked.connect(
            self.fetch
        )

        self.buttons["Porównaj wybraną grupę"].clicked.connect(
            self.compare_selected_group
        )
        self.buttons["Analizuj i typuj wybraną grupę"].clicked.connect(
            self.analyze_selected_group
        )
        self.buttons["Generuj kombinacje wybranej grupy 6–10"].clicked.connect(
            self.combos_selected_group
        )
        self.buttons["Porównaj wszystkie zestawy"].clicked.connect(
            self.compare_all_sets
        )
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #141922;
                color: #E5EAF2;
                font-size: 14px;
            }
            QFrame#sidebar {
                background-color: #202938;
                border-radius: 8px;
            }
            QLabel#title {
                color: #55B8FF;
                font-size: 21px;
                font-weight: bold;
                padding: 22px;
            }
            QLabel#heading {
                font-size: 24px;
                font-weight: bold;
                padding: 12px;
            }
            QPushButton {
                background-color: #303D51;
                border: 1px solid #46566B;
                border-radius: 6px;
                padding: 8px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #2374B8;
            }
            QTextEdit {
                background-color: #10151E;
                border: 1px solid #39485C;
                border-radius: 6px;
                padding: 10px;
                color: #E5EAF2;
            }
        """)


    def compare_all_sets(self):
        if self.current['nums'] is None:
            self.output.setPlainText(
                "Najpierw pobierz losowanie lub wpisz 20 liczb."
            )
            return

        from analyzer import report_all_sets_compare

        try:
            self.status.setText("Status: Porównywanie wszystkich zestawów...")
            QApplication.processEvents()

            if self.records is None:
                self.records = pobierz_losowania()

            report = report_all_sets_compare(
                self.current, self.records
            )

            self.output.setPlainText(report)
            self.status.setText("Status: Gotowe")

        except Exception as exc:
            self.status.setText("Status: Błąd")
            self.output.setPlainText("BŁĄD: " + str(exc))

    def combos_selected_group(self):
        if self.current['nums'] is None:
            self.output.setPlainText(
                "Najpierw pobierz losowanie lub wpisz 20 liczb."
            )
            return

        from analyzer import report_remaining_combos

        try:
            self.status.setText("Status: Generowanie kombinacji...")
            QApplication.processEvents()

            if self.records is None:
                self.records = pobierz_losowania()

            selection = self.group_picker.currentText()

            report = report_remaining_combos(
                self.current, self.records, selection
            )

            self.output.setPlainText(report)
            self.status.setText("Status: Gotowe")

        except Exception as exc:
            self.status.setText("Status: Błąd")
            self.output.setPlainText("BŁĄD: " + str(exc))

    def analyze_selected_group(self):
        if self.current['nums'] is None:
            self.output.setPlainText(
                "Najpierw pobierz losowanie lub wpisz 20 liczb."
            )
            return

        from analyzer import report_remaining_analysis

        try:
            self.status.setText("Status: Analizowanie grupy...")
            QApplication.processEvents()

            if self.records is None:
                self.records = pobierz_losowania()

            selection = self.group_picker.currentText()

            report = report_remaining_analysis(
                self.current, self.records, selection
            )

            self.output.setPlainText(report)
            self.status.setText("Status: Gotowe")

        except Exception as exc:
            self.status.setText("Status: Błąd")
            self.output.setPlainText("BŁĄD: " + str(exc))

    def compare_selected_group(self):
        if self.current['nums'] is None:
            self.output.setPlainText(
                "Najpierw pobierz losowanie lub wpisz 20 liczb."
            )
            return

        from analyzer import report_remaining_compare

        try:
            self.status.setText("Status: Porównywanie grupy...")
            if self.records is None:
                self.records = pobierz_losowania()

            selection = self.group_picker.currentText()
            report = report_remaining_compare(
                self.current, self.records, selection
            )
            self.output.setPlainText(report)
            self.status.setText("Status: Gotowe")
        except Exception as exc:
            self.status.setText("Status: Błąd")
            self.output.setPlainText("BŁĄD: " + str(exc))

    def show_selected_group(self, selection):
        if self.current['nums'] is None:
            return

        from analyzer import grupy_pozostalych, report_remaining

        if selection == "Wszystkie grupy":
            self.output.setPlainText(
                report_remaining(self.current)
            )
        else:
            groups = grupy_pozostalych(self.current['nums'])
            numbers = groups.get(selection, [])
            self.output.setPlainText(
                selection + "\n\n" +
                "Liczby: " + " ".join(map(str, numbers))
            )

        self.status.setText("Status: " + selection)

    def refresh_groups(self):
        from analyzer import grupy_pozostalych

        self.group_picker.clear()
        self.group_picker.addItem("Wszystkie grupy")

        if self.current['nums'] is None:
            return

        groups = grupy_pozostalych(self.current['nums'])

        for name in groups:
            self.group_picker.addItem(name)

        print("LISTA GRUP:", [
            self.group_picker.itemText(i)
            for i in range(self.group_picker.count())
        ], flush=True)

    def show_remaining(self):
        if self.current['nums'] is None:
            self.output.setPlainText(
                "Najpierw pobierz losowanie lub wpisz 20 liczb."
            )
            return

        from analyzer import report_remaining
        self.output.setPlainText(report_remaining(self.current))
        self.status.setText("Status: Pozostałe liczby")

    def combos(self):
        if self.current['nums'] is None:
            self.output.setPlainText(
                "Najpierw pobierz losowanie lub wpisz 20 liczb."
            )
            return

        if getattr(self, "combos_worker", None) is not None:
            if self.combos_worker.isRunning():
                return

        self.status.setText("Status: Generowanie kombinacji...")
        self.buttons["Generuj kombinacje 6–10"].setEnabled(False)

        self.combos_worker = CombosWorker(
            self.current.copy(),
            self.records
        )
        self.combos_worker.result_ready.connect(self.combos_done)
        self.combos_worker.error.connect(self.fetch_error)
        self.combos_worker.finished.connect(
            lambda: self.buttons["Generuj kombinacje 6–10"].setEnabled(True)
        )
        self.combos_worker.start()

    def combos_done(self, result):
        report, records = result
        self.records = records
        self.output.setPlainText(report)
        self.status.setText("Status: Gotowe")

    def analyze(self):
        if self.current['nums'] is None:
            self.output.setPlainText(
                "Najpierw pobierz losowanie lub wpisz 20 liczb."
            )
            return

        self.status.setText("Status: Analizowanie...")
        self.buttons["Analizuj i typuj"].setEnabled(False)

        self.analysis_worker = AnalysisWorker(
            self.current.copy(),
            self.records
        )
        self.analysis_worker.result_ready.connect(
            self.analysis_done
        )
        self.analysis_worker.error.connect(
            self.fetch_error
        )
        self.analysis_worker.finished.connect(
            lambda: self.buttons["Analizuj i typuj"].setEnabled(True)
        )
        self.analysis_worker.start()

    def analysis_done(self, result):
        report, records = result
        self.records = records
        self.output.setPlainText(report)
        self.status.setText("Status: Gotowe")

    def compare(self):
        if self.current['nums'] is None:
            self.output.setPlainText(
                "Najpierw pobierz losowanie lub wpisz 20 liczb."
            )
            return

        self.status.setText("Status: Porównywanie...")

        try:
            if self.records is None:
                self.records = pobierz_losowania()

            report = report_compare(self.current, self.records)
            self.output.setPlainText(report)
            self.status.setText("Status: Gotowe")

        except Exception as exc:
            self.status.setText("Status: Błąd")
            self.output.setPlainText("BŁĄD: " + str(exc))

    def manual(self):
        try:
            nums = [
                int(x)
                for x in re.split(r'[\s,;]+', self.entry.toPlainText().strip())
                if x
            ]
            sprawdz(nums)

            self.current = {
                'nums': nums,
                'timestamp': None,
                'desc': 'Dane ręczne'
            }

            self.refresh_groups()

            report, _ = base_report(nums, 'Dane ręczne')
            self.output.setPlainText(report)
            self.status.setText("Status: Gotowe")

        except Exception as exc:
            self.status.setText("Status: Błąd")
            self.output.setPlainText("BŁĄD: " + str(exc))

    def fetch(self):
        if self.worker is not None and self.worker.isRunning():
            return

        self.status.setText("Status: Pobieranie wyników...")
        self.buttons["Pobierz ostatnie losowanie"].setEnabled(False)

        self.worker = FetchWorker()
        self.worker.finished_data.connect(self.fetch_done)
        self.worker.error.connect(self.fetch_error)
        self.worker.finished.connect(
            lambda: self.buttons["Pobierz ostatnie losowanie"].setEnabled(True)
        )
        self.worker.start()

    def fetch_done(self, records):
        self.records = records
        stamp, date, nums = records[0]

        self.current = {
            'nums': nums,
            'timestamp': stamp,
            'desc': 'Losowanie: ' + date
        }

        self.entry.setPlainText(
            ' '.join(map(str, sorted(nums)))
        )

        self.refresh_groups()

        report, _ = base_report(nums, self.current['desc'])
        self.output.setPlainText(report)
        self.status.setText("Status: Gotowe")

    def fetch_error(self, message):
        self.status.setText("Status: Błąd")
        self.output.setPlainText("BŁĄD: " + message)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MultiMultiAnalyzer()
    window.show()
    sys.exit(app.exec())
