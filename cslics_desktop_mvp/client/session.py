#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-22

from cslics_utilities import CaptureResult
from typing import Callable, List, Optional

class Session:
    __max_samples_with_images_in_memory: int = 10

    def __init__(self, code: str):

        self.__code: str = code
        self.__results: List[CaptureResult] = []
        self.__on_data_updated_callbacks: List[Callable[[], None]] = []

        self.__corals_per_ml_target: float = 1.0
        self.__volume_source: float = 80000.0
        self.__volume_imaging: float = 2.0
        self.__volume_target: float = 500000.0

        self.__total_counted: int = 0
        self.__total_fertilised: int = 0
        self.__fertilisation_ratio: float = 0.0
        self.__total_eggs: int = 0
        self.__egg_ratio: float = 0.0
        self.__total_damaged: int = 0
        self.__damaged_ratio: float = 0.0
        self.__corals_per_ml_measured: float = 0.0
        self.__water_fertilisation_tank: float = 0.0

    @property
    def code(self) -> str:
        return self.__code

    @property
    def sample_count(self) -> int:
        return len(self.__results)

    @property
    def has_sample(self) -> bool:
        return self.sample_count != 0

    @property
    def latest(self) -> Optional[CaptureResult]:
        return self.__results[-1] if self.has_sample else None
    
    @property
    def samples(self) -> List[CaptureResult]:
        return self.__results
    
    @property
    def corals_per_ml_target(self) -> float:
        return self.__corals_per_ml_target
    
    @corals_per_ml_target.setter
    def corals_per_ml_target(self, value: float) -> None:
        self.__corals_per_ml_target = value
        self.__on_data_updated()

    @property
    def volume_source(self) -> float:
        return self.__volume_source
    
    @volume_source.setter
    def volume_source(self, value: float) -> None:
        self.__volume_source = value
        self.__on_data_updated()

    @property
    def volume_imaging(self) -> float:
        return self.__volume_imaging
    
    @volume_imaging.setter
    def volume_imaging(self, value: float) -> None:
        self.__volume_imaging = value
        self.__on_data_updated()
        
    @property
    def volume_target(self) -> float:
        return self.__volume_target
    
    @volume_target.setter
    def volume_target(self, value: float) -> None:
        self.__volume_target = value
        self.__on_data_updated()

    @property
    def total_counted(self) -> int:
        return self.__total_counted
    
    @property
    def total_damaged(self) -> int:
        return self.__total_damaged
    
    @property
    def damaged_ratio(self) -> float:
        return self.__damaged_ratio
    
    @property
    def total_eggs(self) -> int:
        return self.__total_eggs
    
    @property
    def egg_ratio(self) -> float:
        return self.__egg_ratio
    
    @property
    def total_fertilised(self) -> int:
        return self.__total_fertilised
    
    @property
    def fertilisation_ratio(self) -> float:
        return self.__fertilisation_ratio
    
    @property
    def volume_imaged(self) -> float:
        return self.sample_count * self.__volume_imaging
    
    @property
    def corals_per_ml_measured(self) -> float:
        return self.__corals_per_ml_measured
    
    @property
    def water_fertilisation_tank(self) -> float:
        return self.__water_fertilisation_tank
    
    @property
    def water_additional(self) -> float:
        return self.__volume_target - self.__water_fertilisation_tank
    
    def __update_result_calculations(self) -> None:
        self.__total_counted = 0
        self.__total_damaged = 0
        self.__total_eggs = 0
        self.__total_fertilised = 0

        for result in self.__results:
            self.__total_counted += result.counted
            self.__total_damaged += result.damaged
            self.__total_eggs += result.eggs
            self.__total_fertilised += result.fertilised

        self.__damaged_ratio = self.__total_damaged / self.__total_counted if self.__total_counted > 0 else 0.0
        self.__egg_ratio = self.__total_eggs / self.__total_counted if self.__total_counted > 0 else 0.0
        self.__fertilisation_ratio = self.__total_fertilised / self.__total_counted if self.__total_counted > 0 else 0.0
        self.__corals_per_ml_measured = self.__total_counted / self.volume_imaged if self.volume_imaged > 0.0 else 0.0
        self.__water_fertilisation_tank = (self.corals_per_ml_target * self.__volume_target) / self.__corals_per_ml_measured if self.__corals_per_ml_measured > 0.0 else 0.0

    def __on_data_updated(self) -> None:
        self.__update_result_calculations()
        
        for callback in self.__on_data_updated_callbacks:
            callback()

    def register_data_updated_callback(self, callback: Callable[[], None]) -> None:
        self.__on_data_updated_callbacks.append(callback)

    def unregister_data_updated_callback(self, callback: Callable[[], None]) -> None:
        self.__on_data_updated_callbacks.remove(callback)

    def add_capture(self, result: CaptureResult) -> None:
        self.__results.append(result)

        result_count: int = len(self.__results)
        if result_count > Session.__max_samples_with_images_in_memory:
            self.__results[-1 - Session.__max_samples_with_images_in_memory].clear_images()

        self.__on_data_updated()

    def pop_result(self) -> CaptureResult:
        result: CaptureResult = self.__results.pop()
        self.__on_data_updated()

        return result
    
    def clear_results(self) -> None:
        self.__results.clear()
        self.__on_data_updated()
