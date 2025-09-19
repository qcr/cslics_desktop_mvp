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
# Date:     2024-10-16

import struct
from cslics_mqtt import comms
from enum import Enum
from typing import List, Optional, Tuple

mqtt_prefix: str = 'cslics_desktop'

topic_server_version: str = f'{mqtt_prefix}/server/{comms.TOPIC_POSTFIX_VERSION}'
topic_server_errors: str = f'{mqtt_prefix}/server/errors'
topic_client_connected: str = f'{mqtt_prefix}/client_connected'
topic_service_state: str = f'{mqtt_prefix}/state'
topic_stream: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_IMAGE_STREAM}'
topic_trigger: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_TRIGGER}'
topic_config_light: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_LIGHT_CONFIG}'
topic_config_camera: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_CAMERA_CONFIG}'
topic_config_model: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_MODEL}'
topic_result: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_RESULTS}'
topic_models_available: str = f'{mqtt_prefix}/available_models'
topic_model_metadata: str = f'{mqtt_prefix}/loaded_model'
topic_model_upload: str = f'{mqtt_prefix}/model_upload'
topic_model_delete: str = f'{mqtt_prefix}/model_delete'
topic_viewport_size: str = f'{mqtt_prefix}/viewport/size'
topic_viewport_drag: str = f'{mqtt_prefix}/viewport/drag'
topic_viewport_zoom: str = f'{mqtt_prefix}/viewport/zoom'

class ServiceState(Enum):
    UNINITIALISED = 0
    STREAMING = 1
    CAPTURING = 2


class ModelMetadataMessage:
    def __init__(self, name: str, labels: List[str]):
        self.__name: str = name
        self.__labels: List[str] = labels

    @property
    def name(self) -> str:
        return self.__name
    
    @property
    def labels(self) -> List[str]:
        return self.__labels
    
    def pack(self) -> bytes:
        buffer = bytearray(f'{self.name}\x00', comms.string_encoding)

        for label in self.labels:
            buffer.extend(f'{label}\x00'.encode(comms.string_encoding))

        return buffer
    
    @staticmethod
    def from_buffer(buffer: bytes) -> 'ModelMetadataMessage':
        terminator: Optional[int] = comms.next_null(buffer)

        if terminator is None:
            raise Exception(f'Invalid message for format: {ModelMetadataMessage.__name__}')
        
        name: str = buffer[:terminator].decode(comms.string_encoding)

        labels: List[str] = []
        
        while terminator is not None:
            start: int = terminator + 1
            terminator = comms.next_null(buffer, start)

            if terminator is None:
                break

            labels.append(buffer[start:terminator].decode(comms.string_encoding))

        return ModelMetadataMessage(name, labels)


class AvailableModelsMessage:
    def __init__(self, models: List[str]):
        self.__models: List[str] = models

    @property
    def models(self) -> List[str]:
        return self.__models
    
    def pack(self) -> bytes:
        buffer = bytearray()

        for model in self.models:
            buffer.extend(f'{model}\x00'.encode(comms.string_encoding))

        return buffer
    
    @staticmethod
    def from_buffer(buffer: bytes) -> 'AvailableModelsMessage':
        start: int = 0
        terminator: Optional[int] = None

        models: List[str] = []

        while start < len(buffer):
            terminator = comms.next_null(buffer, start)

            if terminator is None:
                break

            models.append(buffer[start:terminator].decode(comms.string_encoding))
            start = terminator + 1

        return AvailableModelsMessage(models)


class ViewportSizeMessage:
    __FORMAT: str = '<II'

    def __init__(self, width: int, height: int):
        self.__width: int = width
        self.__height: int = height

    @property
    def width(self) -> int:
        return self.__width
    
    @property
    def height(self) -> int:
        return self.__height
    
    def pack(self) -> bytes:
        return struct.pack(ViewportSizeMessage.__FORMAT, self.__width, self.__height)
    
    @staticmethod
    def from_buffer(buffer: bytes) -> 'ViewportSizeMessage':
        return ViewportSizeMessage(*struct.unpack(ViewportSizeMessage.__FORMAT, buffer))


class ViewportDragMessage:
    __FORMAT: str = '<ff'

    def __init__(self, delta_x: float, delta_y: float):
        self.__delta_x: float = delta_x
        self.__delta_y: float = delta_y

    @property
    def delta_x(self) -> float:
        return self.__delta_x
    
    @property
    def delta_y(self) -> float:
        return self.__delta_y
    
    @property
    def delta(self) -> Tuple[float, float]:
        return (self.__delta_x, self.__delta_y)
    
    def pack(self) -> bytes:
        return struct.pack(ViewportDragMessage.__FORMAT, self.__delta_x, self.__delta_y)
    
    @staticmethod
    def from_buffer(buffer: bytes) -> 'ViewportDragMessage':
        return ViewportDragMessage(*struct.unpack(ViewportDragMessage.__FORMAT, buffer))


class ViewportZoomMessage:
    __FORMAT: str = '<fff'

    def __init__(self, x: float, y: float, delta_z: float):
        self.__x: float = x
        self.__y: float = y
        self.__delta_z: float = delta_z

    @property
    def x(self) -> float:
        return self.__x
    
    @property
    def y(self) -> float:
        return self.__y
    
    @property
    def delta_z(self) -> float:
        return self.__delta_z
    
    def pack(self) -> bytes:
        return struct.pack(ViewportZoomMessage.__FORMAT, self.__x, self.__y, self.__delta_z)
    
    @staticmethod
    def from_buffer(buffer: bytes) -> 'ViewportZoomMessage':
        return ViewportZoomMessage(*struct.unpack(ViewportZoomMessage.__FORMAT, buffer))


class ModelUploadMessage:
    def __init__(self, name: str, data: bytes):
        self.__name: str = name
        self.__data: bytes = data

    @property
    def name(self) -> str:
        return self.__name
    
    @property
    def data(self) -> bytes:
        return self.__data
    
    def pack(self) -> bytes:
        buffer = bytearray(f'{self.name}\x00', encoding=comms.string_encoding, errors='strict')
        buffer.extend(self.__data)
        return buffer
    
    @staticmethod
    def from_buffer(buffer: bytes) -> 'ModelUploadMessage':
        terminator = comms.next_null(buffer)

        if terminator is None:
            raise Exception(f'Invalid message for format: {ModelUploadMessage.__name__}')
        
        name: str = buffer[:terminator].decode(encoding=comms.string_encoding, errors='strict')
        
        return ModelUploadMessage(name, buffer[terminator + 1:])

class ErrorMessage:
    def __init__(self, title: str, message: str):
        self.__title: str = title
        self.__message: str = message

    @property
    def title(self) -> str:
        return self.__title
    
    @property
    def message(self) -> str:
        return self.__message
    
    def pack(self) -> bytes:
        return bytearray(f'{self.title}\x00{self.message}', encoding=comms.string_encoding, errors='strict')
        
    @staticmethod
    def from_buffer(buffer: bytes) -> 'ErrorMessage':
        terminator = comms.next_null(buffer)

        if terminator is None:
            raise Exception(f'Invalid message for format: {ErrorMessage.__name__}')
        
        title: str = buffer[:terminator].decode(encoding=comms.string_encoding, errors='strict')
        message: str = buffer[terminator + 1:].decode(encoding=comms.string_encoding, errors='strict')

        return ErrorMessage(title, message)
