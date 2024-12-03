#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-22

from logging import Logger
from PySide6 import QtWidgets
from PySide6.QtCore import QRegularExpression, QSettings, Qt, Signal, Slot
from PySide6.QtGui import QFontMetrics, QRegularExpressionValidator
from typing import Callable, List, Optional
from .widgets import QAlert, QConfirmationDialog, QImageDisplay, QRow, QSliderExtended
from .widget_results import ResultsWidget
from ..session import Session

class MainWindow(QtWidgets.QMainWindow):
    __signal_set_output_directory = Signal(str)
    __signal_set_available_models = Signal(list)
    __signal_set_session = Signal(Session)
    __signal_set_capture_ready = Signal(bool)
    __signal_show_alert = Signal(str, str)

    def __init__(self, window_name: str, logger: Logger):
        super().__init__()

        self.__logger: Logger = logger

        self.__close_callbacks: List[Callable[[], None]] = []

        self.__on_output_directory_changed: Optional[Callable[[str], None]] = None
        self.__on_session_code_changed: Optional[Callable[[str], None]] = None
        self.__on_capture_callback: Optional[Callable[[], None]] = None
        self.__on_model_upload_selection: Optional[Callable[[str], None]] = None
        self.__on_model_selection: Optional[Callable[[str], None]] = None
        self.__on_model_delete: Optional[Callable[[str], None]] = None

        self.setWindowTitle(window_name)

        self.__base_widget = QtWidgets.QWidget()
        self.__layout_base = QtWidgets.QHBoxLayout(self.__base_widget)
        
        self.__stream_display = QImageDisplay(1024, 768)
        self.__layout_base.addWidget(self.__stream_display)

        self.__controls_column_widget = QtWidgets.QFrame()
        self.__controls_column_widget.setFrameStyle(QtWidgets.QFrame.Shape.StyledPanel | QtWidgets.QFrame.Shadow.Plain)
        self.__controls_column_widget.setFixedWidth(400)

        self.__controls_column = QtWidgets.QVBoxLayout(self.__controls_column_widget)

        self.__layout_base.addWidget(self.__controls_column_widget)

        self.__about_button = QtWidgets.QPushButton('About')
        self.__about_button.clicked.connect(self.__on_about)
        self.__controls_column.addWidget(self.__about_button)

        self.__controls_column.addSpacing(10)

        self.__directory_text = QtWidgets.QLabel('Please select a directory!')
        self.__directory_text.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        self.__directory_select_button = QtWidgets.QPushButton('Select')
        self.__directory_select_button.clicked.connect(self.__select_directory)
        self.__directory_selection_row = QRow([self.__directory_text, self.__directory_select_button])
        self.__add_labelled_widget('Output Directory', self.__directory_selection_row)

        self.__light_intensity_slider = QSliderExtended()
        self.__add_labelled_widget('Light Intensity', self.__light_intensity_slider)

        self.__camera_focus_slider = QSliderExtended()
        self.__add_labelled_widget('Camera Focus', self.__camera_focus_slider)

        model_label = QtWidgets.QLabel('Model')
        model_label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        self.__model_upload_button = QtWidgets.QPushButton('Upload')
        self.__model_upload_button.clicked.connect(self.__select_model_for_upload)
        self.__controls_column.addWidget(QRow([model_label, self.__model_upload_button]))
        self.__model_combobox = QtWidgets.QComboBox()
        self.__model_combobox.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        self.__model_combobox.currentTextChanged.connect(self.__on_model_selected)
        self.__model_combobox.setEnabled(False)
        self.__model_delete_button = QtWidgets.QPushButton('Delete')
        self.__model_delete_button.clicked.connect(self.__delete_selected_model)
        self.__model_delete_button.setEnabled(False)
        self.__controls_column.addWidget(QRow([self.__model_combobox, self.__model_delete_button]))

        self.__controls_column.addStretch()

        session_code_regex = QRegularExpression('^[0-9A-z_-]+$')

        self.__session_code_input = QtWidgets.QLineEdit()
        self.__session_code_input.setEnabled(False)
        self.__session_code_input.setValidator(QRegularExpressionValidator(session_code_regex))

        self.__session_code_apply_button = QtWidgets.QPushButton('Apply')
        self.__session_code_apply_button.setEnabled(False)
        self.__session_code_apply_button.clicked.connect(self.__on_apply_session_code)

        self.__session_code_row = QRow([self.__session_code_input, self.__session_code_apply_button])

        self.__add_labelled_widget('Session Code', self.__session_code_row)

        self.__capture_ready: bool = False
        self.__output_path_set: bool = False
        self.__capture_button = QtWidgets.QPushButton('Capture!')
        self.__capture_button.setEnabled(False)
        self.__capture_button.clicked.connect(self.__on_capture)
        self.__controls_column.addWidget(self.__capture_button)

        self.__signal_set_session.connect(self.__set_session)
        self.__signal_set_capture_ready.connect(self.__set_capture_ready)
        self.__signal_set_output_directory.connect(self.__set_output_directory)
        self.__signal_set_available_models.connect(self.__set_available_models)
        self.__signal_show_alert.connect(self.__show_alert)

        self.setCentralWidget(self.__base_widget)

        self.__results_window = ResultsWidget(window_name)

    def closeEvent(self, event) -> None:        
        for callback in self.__close_callbacks:
            try:
                callback()
            except Exception as e:
                self.__logger.exception(e)

        super().closeEvent(event)

    def __add_labelled_widget(self, label: str, widget: QtWidgets.QWidget) -> None:
        self.__controls_column.addWidget(QtWidgets.QLabel(label))
        self.__controls_column.addWidget(widget)
    
    @property
    def settings(self) -> QSettings:
        return QSettings()
    
    @property
    def stream_display(self) -> QImageDisplay:
        return self.__stream_display
    
    @Slot()
    def __on_about(self) -> None:
        window_title: str = f'{self.windowTitle()} - About'

        text: str = '''
Developed for the Australian Institute of Marine Science (AIMS)
by the Queensland University of Technology (QUT)
Robotics and Autonomous Systems Group (RaAS-G)

Developer(s):
Alec Tutin - a.tutin@qut.edu.au
'''

        QtWidgets.QMessageBox.about(self, window_title, text)

    @Slot()
    def __select_directory(self) -> None:
        if self.__on_output_directory_changed is None:
            QAlert('Unable to Select Directory', 'Interface is not yet ready!').exec()
            return

        dialog = QtWidgets.QFileDialog(self, 'Select the output directory')
        dialog.setFileMode(QtWidgets.QFileDialog.FileMode.Directory)
        
        if not dialog.exec():
            return
        
        directory: str = dialog.selectedFiles()[0]
        self.__set_output_directory(directory)
        
        self.__on_output_directory_changed(directory)

    @Slot()
    def __select_model_for_upload(self) -> None:
        if self.__on_model_upload_selection is None:
            QAlert('Unable to Upload Model', 'Interface is not yet ready!').exec()
            return

        dialog = QtWidgets.QFileDialog(self, 'Select a model to upload')
        dialog.setFileMode(QtWidgets.QFileDialog.FileMode.ExistingFile)
        dialog.setNameFilter('*.pt')

        if not dialog.exec():
            return
        
        file: str = dialog.selectedFiles()[0]

        self.__logger.debug(f'Selected file: {file}')
        self.__on_model_upload_selection(file)

    @Slot(str)
    def __on_model_selected(self, value: str) -> None:
        if self.__on_model_selection is None:
            QAlert('Unable to Select Model', 'Interface is not yet ready!').exec()
            return
        
        self.__model_delete_button.setEnabled(value != '')
        self.__on_model_selection(value)

    @Slot()
    def __delete_selected_model(self) -> None:
        if self.__on_model_delete is None:
            QAlert('Unable to Delete Model', 'Interface is not yet ready!').exec()
            return
        
        if self.__model_combobox.count() == 0:
            return
        
        selected_model: str = self.__model_combobox.currentText()

        if selected_model == '':
            return

        confirmation_dialog = QConfirmationDialog('Confirm Delete Model', f'Are you sure you want to delete:\n{selected_model}')

        if confirmation_dialog.exec():
            self.__on_model_delete(selected_model)

    @Slot()
    def __on_apply_session_code(self) -> None:
        if self.__on_session_code_changed is None:
            QAlert('Unable to Apply Session Code', 'Interface is not yet ready!').exec()
            return

        text: str = self.__session_code_input.text()

        if len(text) == 0:
            return

        self.__on_session_code_changed(text)

    @Slot()
    def __on_capture(self) -> None:
        if self.__on_capture_callback is None:
            self.__logger.warning('On capture callback not yet set!')
            QAlert('Unable to Capture', 'Interface is not yet ready!').exec()
            return

        self.__on_capture_callback()

    @Slot(Session)
    def __set_session(self, session: Session) -> None:
        self.__results_window.set_session(session)
        self.__update_capture_enabled()

    @Slot(bool)
    def __set_capture_ready(self, value: bool) -> None:
        self.__capture_ready = value
        self.__update_capture_enabled()

    @Slot(str)
    def __set_output_directory(self, directory: str) -> None:
        metrics = QFontMetrics(self.__directory_text.font())
        elided_text: str = metrics.elidedText(directory, Qt.TextElideMode.ElideLeft, self.__directory_text.width())
        self.__directory_text.setText(elided_text)
        self.__output_path_set = True
        self.__session_code_input.setEnabled(True)
        self.__session_code_apply_button.setEnabled(True)

    @Slot(list)
    def __set_available_models(self, models: List[str]) -> None:
        selection: str = self.__model_combobox.currentText()
        self.__model_combobox.clear()
        self.__model_combobox.addItems(models)

        if selection in models:
            self.__model_combobox.setCurrentText(selection)
        
        self.__model_combobox.setEnabled(len(models) > 0)

    @Slot(str, str)
    def __show_alert(self, title: str, message: str) -> None:
        QAlert(title, message).exec()

    def __update_capture_enabled(self) -> None:
        enabled: bool = self.__output_path_set and self.__capture_ready and self.__results_window.has_session
        self.__capture_button.setEnabled(enabled)

    def set_output_directory(self, directory: str) -> None:
        self.__signal_set_output_directory.emit(directory)

    def set_available_models(self, models: List[str]) -> None:
        self.__signal_set_available_models.emit(models)

    def set_session(self, session: Session) -> None:
        self.__signal_set_session.emit(session)

    def set_capture_ready(self, value: bool) -> None:
        self.__signal_set_capture_ready.emit(value)

    def set_light_intensity_value(self, value: int) -> None:
        self.__light_intensity_slider.set_value(value)

    def set_light_intensity_callbacks(self, on_edit: Callable[[int], None], on_end_edit: Callable[[int], None]) -> None:
        self.__light_intensity_slider.set_on_edit(on_edit)
        self.__light_intensity_slider.set_on_end_edit(on_end_edit)

    def set_camera_focus_value(self, value: int) -> None:
        self.__camera_focus_slider.set_value(value)

    def set_camera_focus_callbacks(self, on_edit: Callable[[int], None], on_end_edit: Callable[[int], None]) -> None:
        self.__camera_focus_slider.set_on_edit(on_edit)
        self.__camera_focus_slider.set_on_end_edit(on_end_edit)

    def set_on_output_directory_changed(self, callback: Callable[[str], None]) -> None:
        self.__on_output_directory_changed = callback

    def set_on_session_code_changed(self, callback: Callable[[str], None]) -> None:
        self.__on_session_code_changed = callback

    def set_on_capture_callback(self, callback: Callable[[], None]) -> None:
        self.__on_capture_callback = callback

    def set_on_model_upload_selection(self, callback: Callable[[str], None]) -> None:
        self.__on_model_upload_selection = callback

    def set_on_model_selection(self, callback: Callable[[str], None]) -> None:
        self.__on_model_selection = callback

    def set_on_model_delete(self, callback: Callable[[str], None]) -> None:
        self.__on_model_delete = callback

    def show_alert(self, title: str, message: str) -> None:
        self.__signal_show_alert.emit(title, message)

    def register_close_callback(self, callback: Callable[[], None]) -> None:
        self.__close_callbacks.append(callback)
