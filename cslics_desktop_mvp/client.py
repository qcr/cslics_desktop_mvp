#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-16

import cv2, logging, numpy, time
from argparse import ArgumentParser
from cslics_mqtt import comms
from cslics_utilities import CaptureHandler, RendererNeuralResult
from datetime import datetime
from logging import Logger
from paho.mqtt.client import Client as MQTTClient, MQTTMessage
from paho.mqtt.enums import CallbackAPIVersion
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from typing import Callable, Optional
from . import comms_desktop
from .gui.app_handler import AppHandler

SOFTWARE_NAME: str = 'cslics_desktop_mvp_client'
SOFTWARE_VERSION: str = 'v0.0'
SOFTWARE_TAG: str = f'{SOFTWARE_NAME} {SOFTWARE_VERSION}'

class Options:
    __broker_host: str = 'cslics-desktop.local'
    __broker_port: int = 1883
    __output_path: Path

    def __init__(self):
        parser = ArgumentParser(SOFTWARE_TAG, description='Host for the Minimum Viable Product of CSLICS Desktop')
        parser.add_argument('-b', '--broker-host', metavar='host', default=self.__broker_host, help='URI for the MQTT broker host')
        parser.add_argument('-p', '--broker-port', metavar='port', default=self.__broker_port, type=int, help='Port for the MQTT broker host')
        parser.add_argument('-o', '--output-path', required=True, metavar='/path/to/output/directory/', help='Path to directory used to store output')
        args = parser.parse_args()

        self.__broker_host = args.broker_host
        self.__broker_port = args.broker_port
        self.__output_path = Path(args.output_path)
    
    @property
    def broker_host(self) -> str:
        return self.__broker_host
    
    @property
    def broker_port(self) -> int:
        return self.__broker_port
    
    @property
    def output_path(self) -> Path:
        return self.__output_path


class CslicsDesktopClient:
    def __init__(self, options: Options, app_handler: AppHandler, logger: Logger):
        self.__logger: Logger = logger.getChild(CslicsDesktopClient.__name__)
        self.__options: Options = options
        self.__app_handler: AppHandler = app_handler

        self.__shutdown_event = Event()
        self.__running: bool = True

        self.__available_models: Optional[comms_desktop.AvailableModelsMessage] = None
        self.__model_metadata: Optional[comms_desktop.ModelMetadataMessage] = None

        self.__camera_configuration = comms.CameraSettings(0, 128, True, 128, True)
        self.__light_intensity = int(0.2 * 255)

        self.__capture_handler = CaptureHandler('.', options.output_path, logger, on_render=self.__on_capture_rendered)

        self.__client = MQTTClient(CallbackAPIVersion.VERSION2, SOFTWARE_TAG)

        self.__display_thread_queue = Queue[Callable[[], None]]()
        self.__display_thread = Thread(target=self.__display_thread_loop, name='display_loop')
        
        self.__app_handler.main_window.register_close_callback(self.__shutdown)
        self.__app_handler.main_window.set_on_capture_callback(self.__trigger)

        self.__app_handler.main_window.light_intensity_slider.set_value(self.__light_intensity)
        self.__app_handler.main_window.light_intensity_slider.set_on_edit(self.__on_set_light_intensity)

        self.__app_handler.main_window.camera_focus_slider.set_on_end_edit(self.__on_set_camera_focus)
        
        self.__app_handler.main_window.model_combobox.set_on_edit(self.__on_set_model)

    def __connect_to_mqtt(self) -> bool:
        self.__logger.info(f'Connecting to MQTT broker at {self.__options.broker_host}:{self.__options.broker_port}')

        connected: bool = False
        
        while self.__running and not connected:
            try:
                self.__client.connect(self.__options.broker_host, self.__options.broker_port)
                connected = True
            except:
                time.sleep(1.0)
        
        if connected:
            self.__subscribe()
            self.__client.loop_start()
            self.__client.publish(comms_desktop.topic_client_connected, comms.pack_bool_message(True), retain=True)
        
        return connected
    
    def __subscribe(self) -> None:
        self.__subscribe_topic(comms_desktop.topic_stream, self.__on_message_stream, qos=1)
        self.__subscribe_topic(comms_desktop.topic_models_available, self.__on_message_models_available, qos=2)
        self.__subscribe_topic(comms_desktop.topic_model_metadata, self.__on_message_model_metadata, qos=2)
        self.__subscribe_topic(comms_desktop.topic_result_image, self.__on_message_result_image, qos=2)
        self.__subscribe_topic(comms_desktop.topic_result_boxes, self.__on_message_result_boxes, qos=2)

    def __subscribe_topic(self, topic: str, callback: Callable[[MQTTMessage], None], qos: int = 0) -> None:
        self.__client.subscribe(topic, qos=qos)
        self.__client.message_callback_add(topic, lambda client, user_data, message: callback(message))

    def __on_message_stream(self, message: MQTTMessage) -> None:
        encoded: numpy.ndarray = numpy.frombuffer(message.payload, dtype=numpy.uint8)
        decoded: numpy.ndarray = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
        self.__display_thread_queue.put(lambda: self.__update_streamed_frame(decoded))

    def __on_message_models_available(self, message: MQTTMessage) -> None:
        try:
            self.__available_models = comms_desktop.AvailableModelsMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            return

        self.__app_handler.main_window.model_combobox.set_items(self.__available_models.models)

    def __on_message_model_metadata(self, message: MQTTMessage) -> None:
        try:
            self.__model_metadata = comms_desktop.ModelMetadataMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            return
        
        self.__logger.info(f'Model "{self.__model_metadata.name}" loaded!')
        self.__capture_handler.set_renderer(RendererNeuralResult(self.__model_metadata.labels, self.__logger.parent, colour_timestamp=(0, 0, 0)))

    def __on_message_result_image(self, message: MQTTMessage) -> None:
        timestamp: datetime = datetime.now()

        success, image_index, data = comms.try_parse_image_payload(message.payload)

        if not success:
            self.__logger.error('Unable to unpack image!')
            return
        
        self.__capture_handler.set_image(timestamp, image_index, data)

    def __on_message_result_boxes(self, message: MQTTMessage) -> None:
        timestamp: str = datetime.now()

        boxes: comms.BoxesMessage = comms.BoxesMessage.from_buffer(message.payload)

        self.__capture_handler.set_boxes(timestamp, boxes.image_index, boxes)

    def __request_model(self, name: str, confidence_threshold: float = 0.5, iou: float = 0.7) -> None:
        self.__client.publish(comms_desktop.topic_config_model, comms.ModelMessage(name, confidence_threshold, iou).pack(), retain=True)

    def __trigger(self) -> None:
        self.__client.publish(comms_desktop.topic_trigger)

    def __on_set_light_intensity(self, value: int) -> None:
        self.__light_intensity = value
        
        self.__client.publish(comms_desktop.topic_config_light, comms.lite.LightConfiguration(value).pack(), retain=True)

    def __on_set_camera_focus(self, value: int) -> None:
        self.__camera_configuration = comms.CameraSettings(
            value,
            self.__camera_configuration.exposure,
            self.__camera_configuration.exposure_auto,
            self.__camera_configuration.temperature,
            self.__camera_configuration.temperature_auto
        )
        
        self.__client.publish(comms_desktop.topic_config_camera, self.__camera_configuration.pack(), retain=True)

    def __on_set_model(self, value: str) -> None:
        if self.__model_metadata is not None and self.__model_metadata.name is value:
            return

        self.__request_model(value)

    def __update_streamed_frame(self, frame: numpy.ndarray) -> None:
        self.__display_thread_queue.put(lambda: self.__app_handler.main_window.update_stream_image(frame))

    def __on_capture_rendered(self, rendered: numpy.ndarray) -> None:
        self.__display_thread_queue.put(lambda: self.__app_handler.on_results(rendered))

    def __display_thread_loop(self) -> None:
        while self.__running:
            job: Optional[Callable[[], None]] = None

            try:
                job = self.__display_thread_queue.get(1.0)
            except Empty:
                pass

            if job is not None:
                job()

    def __shutdown(self) -> None:
        self.__client.publish(comms_desktop.topic_client_connected, comms.pack_bool_message(False), retain=True)

        self.__running = False
        self.__shutdown_event.set()
        self.__client.disconnect()
        self.__display_thread_queue.put(lambda: self.__logger.info('Shutting down the render thread...'))
        
    def start(self) -> None:
        self.__display_thread.start()

        connected: bool = self.__connect_to_mqtt()

        if not connected:
            raise Exception('Unable to establish a connection to the MQTT broker!')
        
        self.__logger.info('Connection successful!')


def main() -> None:
    logging.basicConfig(level=logging.DEBUG)
    logger: Logger = logging.getLogger(SOFTWARE_NAME)

    logger.info(f'Starting {SOFTWARE_TAG}')

    options: Options = Options()

    app = AppHandler(logger)

    client = CslicsDesktopClient(options, app, logger)
    client.start()
    
    app.start()


if __name__ == '__main__':
    main()
