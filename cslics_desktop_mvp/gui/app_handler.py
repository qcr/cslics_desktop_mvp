#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-17

from logging import Logger
from PySide6 import QtWidgets
from .main_window import MainWindow

class AppHandler:
    def __init__(self, logger: Logger):
        self.__app = QtWidgets.QApplication()

        self.__main_window = MainWindow(logger)
        self.__main_window.register_close_callback(self.close)
        self.__main_window.show()

    @property
    def main_window(self) -> MainWindow:
        return self.__main_window

    def start(self) -> None:
        self.__app.exec()

    def close(self) -> None:
        self.__app.closeAllWindows()
