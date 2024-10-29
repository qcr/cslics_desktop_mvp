#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-17

from logging import Logger
from PySide6 import QtWidgets
from PySide6.QtCore import QCoreApplication
from .main_window import MainWindow

class AppHandler:
    def __init__(self, version: str, logger: Logger):
        self.__app = QtWidgets.QApplication()

        QCoreApplication.setOrganizationDomain('QUT')
        QCoreApplication.setOrganizationDomain('qut.edu.au')
        QCoreApplication.setApplicationName('CSLICS Desktop MVP')

        self.__main_window = MainWindow(f'CSLICS Desktop MVP - {version}', logger)
        self.__main_window.register_close_callback(self.close)
        self.__main_window.show()

    @property
    def main_window(self) -> MainWindow:
        return self.__main_window

    def start(self) -> None:
        self.__app.exec()

    def close(self) -> None:
        self.__app.closeAllWindows()
