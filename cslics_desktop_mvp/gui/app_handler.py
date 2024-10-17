#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-17

import numpy
from logging import Logger
from PySide6 import QtCore, QtGui, QtWidgets
from typing import Callable, List, Optional

class MainWidget(QtWidgets.QWidget):
    def __init__(self, logger: Logger):
        super().__init__()

        self.__logger: Logger = logger
        self.__close_callbacks: List[Callable[[], None]] = []

        self.__on_capture_callback: Optional[Callable[[], None]] = None

        self.setWindowTitle('CSLICS Desktop MVP')

        layout_base = QtWidgets.QHBoxLayout(self)
        
        self.__stream_display = QtWidgets.QLabel()
        layout_base.addWidget(self.__stream_display)

        self.__capture_button = QtWidgets.QPushButton('Capture!')
        layout_base.addWidget(self.__capture_button)

        self.__capture_button.clicked.connect(self.__on_capture)

        self.setFixedSize(1300, 800)

    def closeEvent(self, event):
        for callback in self.__close_callbacks:
            try:
                callback()
            except Exception as e:
                self.__logger.exception(e)

        super().closeEvent(event)

    @QtCore.Slot()
    def __on_capture(self) -> None:
        if self.__on_capture_callback is None:
            self.__logger.warning('On capture callback not yet set!')
            return
        
        self.__on_capture_callback()

    def update_stream_image(self, frame: numpy.ndarray) -> None:
        self.__stream_display.setPixmap(AppHandler.to_qpixmap(frame, 1024))

    def register_close_callback(self, on_close: Callable[[], None]) -> None:
        self.__close_callbacks.append(on_close)

    def set_on_capture_callback(self, on_capture: Callable[[], None]) -> None:
        self.__on_capture_callback = on_capture


class ResultsWidget(QtWidgets.QWidget):
    def __init__(self, on_close: Callable[[], None]):
        super().__init__()
        
        self.__on_close: Callable[[], None] = on_close

        self.setWindowTitle('CSLICS Desktop MVP - Results')

        layout_base = QtWidgets.QHBoxLayout(self)
        
        self.__results_display = QtWidgets.QLabel()
        layout_base.addWidget(self.__results_display)
        
        self.setFixedSize(1100, 800)

    def closeEvent(self, event):
        self.__on_close()
        super().closeEvent(event)

    def on_results(self, frame: numpy.ndarray) -> None:
        self.__results_display.setPixmap(AppHandler.to_qpixmap(frame, 1024))
        

class AppHandler:
    def __init__(self, logger: Logger):
        self.__logger: Logger = logger

        self.__app = QtWidgets.QApplication()

        self.__main_window = MainWidget(logger)
        self.__main_window.register_close_callback(self.close)
        self.__main_window.show()

        self.update_stream_image = self.__main_window.update_stream_image
        self.register_close_callback = self.__main_window.register_close_callback
        self.set_on_capture_callback = self.__main_window.set_on_capture_callback

        self.__results_window: Optional[ResultsWidget] = None
    
    def on_results_window_closed(self) -> None:
        self.__results_window = None
    
    def on_results(self, rendered_frame: numpy.ndarray) -> None:
        if self.__results_window is None:
            self.__results_window = ResultsWidget(self.on_results_window_closed)
            self.__results_window.show()

        self.__results_window.on_results(rendered_frame)

    def start(self) -> None:
        self.__app.exec()

    def close(self) -> None:
        self.__app.closeAllWindows()

    @staticmethod
    def to_qpixmap(frame: numpy.ndarray, desired_width: int) -> QtGui.QPixmap:
        height, width, channels = frame.shape
        image = QtGui.QImage(frame.data, width, height, width * channels, QtGui.QImage.Format.Format_BGR888)
        return QtGui.QPixmap.fromImage(image.scaledToWidth(desired_width))
