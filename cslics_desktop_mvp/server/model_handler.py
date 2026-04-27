#!/usr/bin/env python3

# Public licence for commercial/non-commercial use RRA (internationally)
# 
# Each Project IP Owner grants to, or must obtain for, each other Party and any member of the public a perpetual, irrevocable, worldwide, non-exclusive, royalty-free, non-transferable licence (including a right of sub-license to any person (in the case of GBRF including, but not limited to, the Department)) to Use the Project IP and Project Improvements, in the field of reef restoration and adaptation, for:
# 
#   (a) non-commercial purposes, educational and/or research purposes (including for the performance of Core Commonwealth Functions by the Department); and/or
#   (b) commercial purposes, whether in Australia or elsewhere.
# 
# Each Project IP Owner acknowledges that any licence granted to the Department for Core Commonwealth Functions will not be restricted to use in the field of reef restoration and adaptation.
# 
# Derivative works must be distributed with a copy of this licence which does not further restrict the rights of licensees.
# 
# Amendment providing additional Limitation of Liability for QUT
# 
# QUT does not warrant that:
# 
#   (a) software/code is fit for the Approved Purpose, or that it has any particular qualities or characteristics;
#   (b) the software/code is free from errors, viruses, worms, or similar defects;
#   (c) the use of the software/code by the Licensee will lead to any particular result; or
#   (d) the use of the software/code will not infringe the rights (including Intellectual Property rights) of any person.
# 
# Copyright (C) 2025 Queensland University of Technology
# 

# Author:   Alec Tutin
# Date:     2024-10-15

import cv2, numpy, os
from cslics_mqtt.comms import Box
from logging import Logger
from pathlib import Path
from typing import List, Optional
from ultralytics import YOLO
from ultralytics.engine.results import Results
from ..comms_desktop import ModelUploadMessage

class ModelHandler:
    def __init__(self, models_path: Path, logger: Logger, *, conf: float = 0.25, iou: float = 0.7):
        self.__logger: Logger = logger.getChild(ModelHandler.__name__)
        self.__models_path: Path = models_path
        self.__model_name: Optional[str] = None
        self.__model: Optional[YOLO] = None
        self.__model_size: Optional[int] = None
        self.__is_fused: bool = False
        self.__conf: float = conf
        self.__iou: float = iou

    def __to_model_size(self, frame: numpy.ndarray) -> numpy.ndarray:
        if self.__model is None:
            raise Exception('No model has been loaded!')
        
        height, width, _ = frame.shape
        
        frame_ratio: float = height / width

        # the image size used for raw images in ML
        output_height: int = self.__model_size
        output_width: int = self.__model_size

        if width > height:
            output_height = int(round(self.__model_size * frame_ratio))
        elif height > width:
            output_width = int(round(self.__model_size / frame_ratio))

        return cv2.resize(frame, (output_height, output_width))

    def get_available_models(self) -> List[str]:
        models: List[str] = []

        for model_file in self.__models_path.glob('*.pt'):
            models.append(model_file.stem)

        return models
    
    def get_model_labels(self) -> List[str]:
        if self.__model is None:
            return []

        labels: List[str] = []
            
        for i in self.__model.names:
            labels.append(self.__model.names[i])

        return labels
    
    def update_settings(self, conf: float, iou: float) -> None:
        self.__conf = conf
        self.__iou = iou

    def load_model(self, name: str) -> bool:
        if self.__model_name == name:
            return False

        to_load: Optional[Path] = None

        for model_file in self.__models_path.glob('*.pt'):
            if model_file.stem != name:
                continue

            to_load = model_file
            break

        if to_load is None:
            raise FileNotFoundError(f'No model in "{self.__models_path}" with name "{name}.pt"!')
        
        self.__is_fused = False
        self.__model = YOLO(to_load)
        self.__model_size = self.__model.overrides['imgsz']
        self.__model_name = name

        return True
    
    def store_model(self, message: ModelUploadMessage) -> None:
        model_path: Path = self.__models_path.joinpath(message.name)

        self.__logger.info(f'Writing model to: {model_path.absolute()}')
        model_path.write_bytes(message.data)
        self.__logger.info('Model successfully written to storage!')

        try:
            load = YOLO(model_path)
        except Exception as e:
            self.__logger.warning(f'Unable to load model: {message.name}')
            self.__logger.exception(e)
            os.remove(model_path)
            raise e
        
    def delete_model(self, name: str) -> None:
        to_delete: Optional[Path] = None

        for model_file in self.__models_path.glob('*.pt'):
            if model_file.stem != name:
                continue

            to_delete = model_file
            break

        if to_delete is None:
            raise FileNotFoundError(f'Unable to find model file with stem: {name}!')

        os.remove(to_delete)

    def process_frame(self, frame: numpy.ndarray) -> List[Box]:
        """
        raises: Exception
        """
        if self.__model is None:
            raise Exception('No model has been loaded!')
        
        if not self.__is_fused:
            self.__model.fuse()
            self.__is_fused = True
        
        # the model from YOLO Ultralytics will assume that a numpy frame from OpenCV is in BGR format, but the model was trained on RGB images, so we need to convert it to RGB before processing
        # we also increase max_det to 9999, because in very high density image situations for CSLICS Desktop, we can easily exceed 3000 detections
        frame_BGR = cv2.cvtColor(frame, cv2.COLOR_BGR2BGR)
        results: Results = self.__model(frame_BGR, agnostic_nms=True, max_det=9999, conf=self.__conf, iou=self.__iou)[0]

        result_count: int = len(results)

        self.__logger.info(f'Detected {result_count} corals!')

        boxes: List[Box] = []

        for i in range(result_count):
            label = int(results.boxes.cls[i].item())
            boxes.append(Box(*results.boxes.xyxyn[i], label=label))
        
        return boxes
