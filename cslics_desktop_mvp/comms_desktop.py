#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-16

from cslics_mqtt import comms
from typing import List, Optional

mqtt_prefix: str = 'cslics_desktop'

topic_client_connected: str = f'{mqtt_prefix}/client_connected'
topic_stream: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_THUMBNAIL}'
topic_trigger: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_TRIGGER}'
topic_config_light: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_LIGHT_CONFIG}'
topic_config_camera: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_CAMERA_CONFIG}'
topic_config_model: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_MODEL}'
topic_result_image: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_SCIENCE_DATA}'
topic_result_boxes: str = f'{mqtt_prefix}/{comms.TOPIC_POSTFIX_BOXES}'
topic_models_available: str = f'{mqtt_prefix}/available_models'
topic_model_metadata: str = f'{mqtt_prefix}/loaded_model'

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
