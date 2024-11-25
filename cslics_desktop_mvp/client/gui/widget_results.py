#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-22

from PySide6 import QtWidgets
from PySide6.QtCore import Qt
from typing import Optional
from .widgets import ImageDisplay
from ..session import Session

class ResultsWidget(QtWidgets.QWidget):
    def __init__(self, window_name: str):
        super().__init__()

        self.__session: Optional[Session] = None

        self.setWindowTitle(f'{window_name} - Results')

        self.__layout_base = QtWidgets.QHBoxLayout(self)
        
        self.__results_display = ImageDisplay(1024, 768)
        self.__layout_base.addWidget(self.__results_display)

        self.__right_panel = QtWidgets.QWidget()
        self.__right_panel.setFixedWidth(300)

        self.__layout_base.addWidget(self.__right_panel)

        self.__right_panel_layout = QtWidgets.QVBoxLayout(self.__right_panel)

        # Inputs:
        # - Volume of Fertilisation Tank (Default 80L)
        # - Volume of well in tray (Default 2mL)
        # - Volume of Rearing Tank (Default 500L)
        # - Target density of Rearing Tank (Default 1/mL)
        
        self.__input_fertilisation_tank_volume = QtWidgets.QDoubleSpinBox()
        self.__add_labelled_widget('Fertilisation Tank Volume (Litres)', self.__input_fertilisation_tank_volume)
        self.__input_fertilisation_tank_volume.setMinimum(0.01)
        self.__input_fertilisation_tank_volume.setMaximum(1000.0)
        self.__input_fertilisation_tank_volume.setSingleStep(10.0)
        self.__input_fertilisation_tank_volume.setValue(80.0)
        self.__input_fertilisation_tank_volume.valueChanged.connect(self.__on_fertilisation_tank_volume_changed)

        self.__input_imaging_volume = QtWidgets.QDoubleSpinBox()
        self.__add_labelled_widget('Tray Well Volume (Millilitres)', self.__input_imaging_volume)
        self.__input_imaging_volume.setMinimum(0.1)
        self.__input_imaging_volume.setMaximum(100.0)
        self.__input_imaging_volume.setSingleStep(0.1)
        self.__input_imaging_volume.setValue(2.0)
        self.__input_imaging_volume.valueChanged.connect(self.__on_tray_well_volume_changed)

        self.__input_rearing_tank_volume = QtWidgets.QSpinBox()
        self.__add_labelled_widget('Rearing Tank Volume (Litres)', self.__input_rearing_tank_volume)
        self.__input_rearing_tank_volume.setMinimum(1)
        self.__input_rearing_tank_volume.setMaximum(10000)
        self.__input_rearing_tank_volume.setSingleStep(50)
        self.__input_rearing_tank_volume.setValue(500)
        self.__input_rearing_tank_volume.valueChanged.connect(self.__on_rearing_tank_volume_changed)

        self.__input_target_density = QtWidgets.QDoubleSpinBox()
        self.__add_labelled_widget('Target Density (Corals per mL)', self.__input_target_density)
        self.__input_target_density.setMinimum(0.01)
        self.__input_target_density.setMaximum(10.0)
        self.__input_target_density.setSingleStep(0.1)
        self.__input_target_density.setValue(1.0)
        self.__input_target_density.valueChanged.connect(self.__on_target_density_changed)

        self.__right_panel_layout.addStretch()

        # Outputs:
        # - Number of samples taken
        # - Total corals counted -> Sum(corals)
        # - Total fluid imaged -> sample count * volume of well
        # - Corals per mL
        # - Average fertilisation ratio -> Sum(classes which aren't egg or damaged) / Sum(total corals counted)
        # - Volume of fluid required to make Rearing Tank at target density

        self.__label_session = self.__add_labelled_output('Session')
        self.__label_sample_count = self.__add_labelled_output('No. of Samples')
        self.__label_coral_total = self.__add_labelled_output('Total Corals')
        self.__label_fertilisation_count = self.__add_labelled_output('Fertilised Count')
        self.__label_fertilisation_ratio = self.__add_labelled_output('Fertilisation Ratio (%)')
        self.__label_damaged_count = self.__add_labelled_output('Damaged Count')
        self.__label_damaged_ratio = self.__add_labelled_output('Damaged Ratio (%)')
        self.__label_fluid_volume_imaged = self.__add_labelled_output('Fluid Volume Imaged (mL)')
        self.__label_corals_per_ml = self.__add_labelled_output('Imaged Corals per mL')
        self.__label_corals_in_fert_tank = self.__add_labelled_output('Corals in Fert Tank')
        self.__label_required_from_fertilisation_tank = self.__add_labelled_output('Volume from Fert Tank (L)')
        self.__label_required_additional_water = self.__add_labelled_output('Additional Water (L)')

        # Button to remove last sample from count

        self.__button_undo_last_sample = QtWidgets.QPushButton('Undo (Last Sample)')
        self.__button_undo_last_sample.clicked.connect(self.__undo_result)
        self.__right_panel_layout.addWidget(self.__button_undo_last_sample)

        # Button clear the existing results
        
        self.__button_clear = QtWidgets.QPushButton('Clear Results')
        self.__button_clear.clicked.connect(self.__clear_results)
        self.__right_panel_layout.addWidget(self.__button_clear)

    @property
    def has_session(self) -> bool:
        return self.__session is not None

    def closeEvent(self, event) -> None:
        event.ignore()
        self.hide()

    def __add_labelled_widget(self, label: str, widget: QtWidgets.QWidget) -> None:
        self.__right_panel_layout.addWidget(QtWidgets.QLabel(label))
        self.__right_panel_layout.addWidget(widget)

    def __add_labelled_output(self, label: str) -> QtWidgets.QLabel:
        layout = QtWidgets.QHBoxLayout()
        layout.addWidget(QtWidgets.QLabel(f'{label}:'), 0)

        output = QtWidgets.QLabel()
        output.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(output, 1)

        self.__right_panel_layout.addLayout(layout)

        return output
    
    def __on_fertilisation_tank_volume_changed(self, value: float) -> None:
        self.__session.volume_source = value * 1000.0

    def __on_tray_well_volume_changed(self, value: float) -> None:
        self.__session.volume_imaging = value

    def __on_rearing_tank_volume_changed(self, value: float) -> None:
        self.__session.volume_target = value * 1000.0

    def __on_target_density_changed(self, value: float) -> None:
        self.__session.corals_per_ml_target = value

    def __update_display(self) -> None:
        self.__button_undo_last_sample.setEnabled(self.__session.has_sample)
        self.__button_clear.setEnabled(self.__session.has_sample)

        self.__label_session.setText(self.__session.code)

        self.__label_sample_count.setText(f'{self.__session.sample_count:,}')
        self.__label_coral_total.setText(f'{self.__session.total_counted:,}')
        self.__label_fertilisation_count.setText(f'{self.__session.total_fertilised:,}')
        self.__label_fertilisation_ratio.setText(f'{self.__session.fertilisation_ratio * 100.0:,.2f}')
        self.__label_damaged_count.setText(f'{self.__session.total_damaged:,}')
        self.__label_damaged_ratio.setText(f'{self.__session.damaged_ratio * 100.0:,.2f}')
        self.__label_fluid_volume_imaged.setText(f'{self.__session.volume_imaged:,.2f}')
        self.__label_corals_per_ml.setText(f'{self.__session.corals_per_ml_measured:,.2f}')
        self.__label_corals_in_fert_tank.setText(f'{self.__session.corals_per_ml_measured * self.__session.volume_source:,.0f}')

        if self.__session.water_fertilisation_tank <= self.__session.volume_target:
            self.__label_required_from_fertilisation_tank.setText(f'{self.__session.water_fertilisation_tank / 1000.0:,.3f}')
            self.__label_required_additional_water.setText(f'{self.__session.water_additional / 1000.0:,.3f}')
        else:
            self.__label_required_from_fertilisation_tank.setText('')
            self.__label_required_additional_water.setText('Density too low!')

        if self.__session.has_sample and self.__session.latest.image_rendered is not None:
            self.__results_display.set_image(self.__session.latest.image_rendered)
        else:
            self.__results_display.clear_image()

        self.show()

    def __clear_results(self):
        self.__session.clear_results()

    def __undo_result(self) -> None:
        self.__session.pop_result()

    def set_session(self, session: Session) -> None:
        if self.__session is not None:
            self.__session.unregister_data_updated_callback(self.__update_display)

        session.corals_per_ml_target = self.__input_target_density.value()
        session.volume_source = self.__input_fertilisation_tank_volume.value() * 1000.0
        session.volume_imaging = self.__input_imaging_volume.value()
        session.volume_target = self.__input_rearing_tank_volume.value() * 1000.0
        session.register_data_updated_callback(self.__update_display)

        self.__session = session
        self.__update_display()
