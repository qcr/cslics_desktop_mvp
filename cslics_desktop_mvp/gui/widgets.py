#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-22

from PySide6 import QtWidgets
from PySide6.QtCore import Qt
from typing import Callable, List, Optional, Tuple


class SliderExtended(QtWidgets.QSlider):
    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)

        self.__value: int = 0

        self.__on_edit: Optional[Callable[[int], None]] = None
        self.__on_end_edit: Optional[Callable[[int], None]] = None

        self.setMaximum(255)

        self.valueChanged.connect(self.__on_value_changed)
        self.sliderReleased.connect(self.__on_released)

    def __on_value_changed(self, value: int) -> None:
        self.__value = value

        if self.__on_edit is None:
            return

        self.__on_edit(value)

    def __on_released(self) -> None:
        if self.__on_end_edit is None:
            return

        self.__on_end_edit(self.__value)

    def set_value(self, value: int) -> None:
        self.__value = value
        self.setValue(value)

    def set_on_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_edit = callback

    def set_on_end_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_end_edit = callback


class ComboboxExtended(QtWidgets.QComboBox):
    def __init__(self, items: List[str]):
        super().__init__()

        self.__items: List[str] = []
        self.__on_edit: Optional[Callable[[str], None]] = None

        self.set_items(items)
        self.currentIndexChanged.connect(self.__on_value_changed)

    @property
    def items(self) -> List[str]:
        return self.__items

    def __on_value_changed(self, value: int) -> None:
        if self.__on_edit is None:
            return
        
        self.__on_edit(self.__items[value])

    def set_items(self, items: List[str]) -> None:
        self.clear()
        self.__items = items
        self.addItems(items)

    def set_value(self, value: int) -> None:
        if value >= len(self.__items):
            raise IndexError(f'Index {value} was out of range! Must be < {len(self.__items)}')
        
        self.setCurrentIndex(value)

    def set_value(self, value: str) -> None:
        index: int = self.__items.index(value)
        self.setCurrentIndex(index)

    def set_on_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_edit = callback


class LineEditExtended(QtWidgets.QLineEdit):
    def __init__(self):
        super().__init__()

        self.__on_end_edit: Optional[Callable[[str], None]] = None

        self.editingFinished.connect(self.__on_value_changed)
        
    def __on_value_changed(self) -> None:
        if self.__on_end_edit is None:
            return
        
        self.__on_end_edit(self.text())

    def set_on_end_edit(self, callback: Callable[[str], None]) -> None:
        self.__on_end_edit = callback

class QRow(QtWidgets.QWidget):
    def __init__(self, contents: List[QtWidgets.QWidget]):
        super().__init__()

        self.__layout = QtWidgets.QHBoxLayout()
        margins: Tuple[int, int, int, int] = self.__layout.getContentsMargins()
        self.__layout.setContentsMargins(0, margins[1], 0, margins[3])

        for widget in contents:
            self.__layout.addWidget(widget)
        
        self.setLayout(self.__layout)
