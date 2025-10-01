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

import json, logging
from argparse import ArgumentParser
from cslics_desktop_mvp import software_version
from cslics_mqtt import comms
from cslics_utilities import RendererNeuralResult
from cslics_utilities.capture_handler import CaptureHandler, CaptureResult, encode_boxes_as_json
from datetime import datetime
from logging import Logger
from paho.mqtt.client import Client as MQTTClient, MQTTMessage
from paho.mqtt.enums import CallbackAPIVersion
from pathlib import Path
from PySide6.QtCore import QSettings
from queue import Empty, Queue
from threading import Event, Thread
from typing import Callable, Optional
from .. import comms_desktop
from .session import Session
from .gui.app_handler import AppHandler, MainWindow

SOFTWARE_NAME: str = 'cslics_desktop_mvp_client'
SOFTWARE_TAG: str = f'{SOFTWARE_NAME} {software_version}'

file_timestamp_format: str = '%Y%m%d_%H%M%S'

class Options:
    def __init__(self):
        self.__broker_host: str = 'cslics-desktop.local'
        self.__broker_port: int = 1883

        parser = ArgumentParser(SOFTWARE_TAG, description='Host for the Minimum Viable Product of CSLICS Desktop')
        parser.add_argument('-b', '--broker-host', metavar='host', default=self.__broker_host, help='URI for the MQTT broker host')
        parser.add_argument('-p', '--broker-port', metavar='port', default=self.__broker_port, type=int, help='Port for the MQTT broker host')
        args = parser.parse_args()

        self.__broker_host = args.broker_host
        self.__broker_port = args.broker_port
    
    @property
    def broker_host(self) -> str:
        return self.__broker_host
    
    @property
    def broker_port(self) -> int:
        return self.__broker_port


class CslicsDesktopClient:
    __store_output_path: str = 'output_path'
    __store_camera_focus: str = 'camera_focus'
    __store_light_intensity: str = 'light_intensity'

    def __init__(self, options: Options, app: MainWindow, logger: Logger):
        self.__logger: Logger = logger.getChild(CslicsDesktopClient.__name__)
        self.__options: Options = options
        self.__client_window: MainWindow = app

        self.__connection_event = Event()
        self.__running: bool = True

        self.__service_state = comms_desktop.ServiceState.UNINITIALISED
        self.__model_metadata: Optional[comms_desktop.ModelMetadataMessage] = None

        self.__settings: QSettings = app.settings
        stored_path: Optional[str] = self.__settings.value(CslicsDesktopClient.__store_output_path, None, str)
        self.__output_path: Optional[Path]

        if len(stored_path) == 0:
            self.__output_path = None
        else:
            self.__output_path = Path(stored_path).absolute()
            self.__client_window.set_output_directory(str(self.__output_path))

        light_intensity = self.__settings.value(CslicsDesktopClient.__store_light_intensity, int(0.2 * 255), int)
        camera_focus: int = self.__settings.value(CslicsDesktopClient.__store_camera_focus, 0, int)
        self.__camera_configuration = comms.CameraSettings(camera_focus, 128, True, 128, True, light_intensity)

        self.__session: Optional[Session] = None

        self.__capture_handler = CaptureHandler(logger, on_capture_completed=self.__on_capture_completed)

        self.__client: MQTTClient
        self.__broker_connected: bool = False
        self.__connection_thread = Thread(target=self.__connection_thread_loop, name='connection_thread')

        self.__data_thread_queue = Queue[Callable[[], None]]()
        self.__data_thread = Thread(target=self.__data_thread_loop, name='data_thread')

        self.__client_window.register_close_callback(self.__shutdown)

        self.__client_window.set_light_intensity_value(light_intensity)
        self.__client_window.set_camera_focus_value(camera_focus)

        self.__client_window.set_on_session_code_changed(self.__on_set_session_code)
        self.__client_window.set_on_capture_callback(self.__trigger)
        self.__client_window.set_on_output_directory_changed(self.__on_output_directory_changed)
        self.__client_window.set_on_model_upload_selection(self.__on_model_upload_selection)
        self.__client_window.set_on_model_selection(self.__on_set_model)
        self.__client_window.set_on_model_delete(self.__on_model_delete)
        self.__client_window.set_light_intensity_callbacks(self.__on_set_light_intensity, self.__on_store_light_intensity)
        self.__client_window.set_camera_focus_callbacks(self.__on_set_camera_focus, self.__on_store_camera_focus)

        self.__client_window.stream_display.on_drag_listener = self.__stream_on_drag
        self.__client_window.stream_display.on_zoom_listener = self.__stream_on_zoom
        self.__client_window.stream_display.on_viewport_changed_listener = self.__stream_on_viewport_changed
    
    def __on_disconnect(self, client: MQTTClient, userdata, disconnect_flags, reason_code, properties) -> None:
        if not self.__broker_connected or not self.__running:
            return
        
        self.__logger.error('Lost connection to the MQTT broker!')
        self.__client.loop_stop()
        
        self.__broker_connected = False
        self.__connection_event.set()

    def __connect_to_mqtt(self) -> bool:
        self.__logger.info(f'Connecting to MQTT broker at {self.__options.broker_host}:{self.__options.broker_port}')
        self.__client_window.set_connected_state(False)
        
        self.__client = MQTTClient(CallbackAPIVersion.VERSION2, SOFTWARE_TAG)
        self.__client.on_disconnect = self.__on_disconnect

        connected: bool = False
        
        while self.__running and not connected:
            try:
                self.__client.connect(self.__options.broker_host, self.__options.broker_port)
                connected = True
            except:
                self.__connection_event.wait(5.0)
                self.__connection_event.clear()
        
        self.__client_window.set_connected_state(connected)

        if connected:
            self.__logger.info('Connected to the MQTT Broker!')
            self.__subscribe()
            self.__client.loop_start()
            self.__client.publish(comms_desktop.topic_client_connected, comms.pack_bool_message(True), retain=True)
            self.__initialise_server_configuration()
        
        return connected
    
    def __subscribe(self) -> None:
        self.__subscribe_topic(comms_desktop.topic_service_state, self.__on_message_service_state, qos=2)
        self.__subscribe_topic(comms_desktop.topic_stream, self.__on_message_stream, qos=1)
        self.__subscribe_topic(comms_desktop.topic_models_available, self.__on_message_models_available, qos=2)
        self.__subscribe_topic(comms_desktop.topic_model_metadata, self.__on_message_model_metadata, qos=2)
        self.__subscribe_topic(comms_desktop.topic_result, self.__on_message_result, qos=2)
        self.__subscribe_topic(comms_desktop.topic_server_errors, self.__on_message_server_error, qos=0)

    def __subscribe_topic(self, topic: str, callback: Callable[[MQTTMessage], None], qos: int = 0) -> None:
        self.__client.subscribe(topic, qos=qos)
        self.__client.message_callback_add(topic, lambda client, user_data, message: callback(message))

    def __initialise_server_configuration(self) -> None:
        light_intensity: int = self.__settings.value(CslicsDesktopClient.__store_light_intensity, int(0.2 * 255), int)
        camera_focus: int = self.__settings.value(CslicsDesktopClient.__store_camera_focus, 0, int)
        
        self.__on_set_light_intensity(light_intensity)
        self.__on_set_camera_focus(camera_focus)

    def __update_capture_availability(self) -> None:
        capture_available: bool = self.__service_state == comms_desktop.ServiceState.STREAMING and self.__model_metadata is not None
        self.__data_thread_queue.put(lambda: self.__client_window.set_capture_ready(capture_available))

    def __on_message_service_state(self, message: MQTTMessage) -> None:
        self.__service_state = comms_desktop.ServiceState(int(message.payload))
        self.__update_capture_availability()

    def __on_message_stream(self, message: MQTTMessage) -> None:
        self.__client_window.stream_display.set_image(message.payload)

    def __on_message_models_available(self, message: MQTTMessage) -> None:
        try:
            available_models = comms_desktop.AvailableModelsMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            self.__client_window.show_alert('Invalid Message Received', f'Unable to decode {comms_desktop.AvailableModelsMessage.__name__} message!')
            return

        self.__client_window.set_available_models(available_models.models)

    def __on_message_model_metadata(self, message: MQTTMessage) -> None:
        if message.payload is None:
            self.__model_metadata = None

        try:
            self.__model_metadata = comms_desktop.ModelMetadataMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            self.__client_window.show_alert('Invalid Message Received', f'Unable to decode {comms_desktop.ModelMetadataMessage.__name__} message!')
            return
        
        self.__logger.info(f'Model "{self.__model_metadata.name}" loaded!')
        self.__capture_handler.set_renderer(RendererNeuralResult(self.__model_metadata.labels, self.__logger.parent, colour_timestamp=(0, 0, 0), label_value=0.6))
        self.__update_capture_availability()

    def __on_message_result(self, message: MQTTMessage) -> None:
        timestamp: str = datetime.now()

        try:
            result: comms.ResultMessage = comms.ResultMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            self.__client_window.show_alert('Invalid Message Received', f'Unable to decode {comms.ResultMessage.__name__} message!')
            return

        self.__capture_handler.on_data(result, timestamp)

    def __on_message_server_error(self, message: MQTTMessage) -> None:
        try:
            error: comms_desktop.ErrorMessage = comms_desktop.ErrorMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            self.__client_window.show_alert('Invalid Message Received', f'Unable to decode {comms_desktop.ErrorMessage.__name__} message!')
            return
        
        self.__client_window.show_alert(error.title, error.message)

    def __stream_on_drag(self, delta_x: float, delta_y: float) -> None:
        self.__client.publish(comms_desktop.topic_viewport_drag, comms_desktop.ViewportDragMessage(delta_x, delta_y).pack(), qos=2)

    def __stream_on_zoom(self, x: float, y: float, scroll: int) -> None:
        delta_z: float = scroll * (0.05 / 120.0)
        self.__client.publish(comms_desktop.topic_viewport_zoom, comms_desktop.ViewportZoomMessage(x, y, delta_z).pack(), qos=2)

    def __stream_on_viewport_changed(self, width: int, height: int) -> None:
        self.__client.publish(comms_desktop.topic_viewport_size, comms_desktop.ViewportSizeMessage(width, height).pack(), qos=2, retain=True)

    def __request_model(self, name: str, confidence_threshold: float = 0.5, iou: float = 0.7) -> None:
        self.__client.publish(comms_desktop.topic_config_model, comms.ModelMessage(name, confidence_threshold, iou).pack())

    def __trigger(self) -> None:
        self.__client.publish(comms_desktop.topic_trigger)

    def __on_set_light_intensity(self, value: int) -> None:
        self.__camera_configuration = comms.CameraSettings(
            self.__camera_configuration.focus,
            self.__camera_configuration.exposure,
            self.__camera_configuration.exposure_auto,
            self.__camera_configuration.temperature,
            self.__camera_configuration.temperature_auto,
            value
        )
        
        self.__client.publish(comms_desktop.topic_config_camera, self.__camera_configuration.pack(), retain=True)

    def __on_store_light_intensity(self, value: int) -> None:
        self.__settings.setValue(CslicsDesktopClient.__store_light_intensity, value)

    def __on_set_camera_focus(self, value: int) -> None:
        self.__camera_configuration = comms.CameraSettings(
            value,
            self.__camera_configuration.exposure,
            self.__camera_configuration.exposure_auto,
            self.__camera_configuration.temperature,
            self.__camera_configuration.temperature_auto,
            self.__camera_configuration.light_intensity
        )
        
        self.__client.publish(comms_desktop.topic_config_camera, self.__camera_configuration.pack(), retain=True)

    def __on_store_camera_focus(self, value: int) -> None:
        self.__settings.setValue(CslicsDesktopClient.__store_camera_focus, value)

    def __on_set_model(self, value: str) -> None:
        if value == '':
            return
        
        if self.__model_metadata is not None and self.__model_metadata.name is value:
            return

        self.__request_model(value)

    def __on_model_delete(self, value: str) -> None:
        self.__client.publish(comms_desktop.topic_model_delete, value.encode(encoding=comms.string_encoding, errors='strict'))

    def __on_output_directory_changed(self, value: str) -> None:
        self.__output_path = Path(value).absolute()
        self.__settings.setValue(CslicsDesktopClient.__store_output_path, str(self.__output_path))

    def __on_model_upload_selection(self, value: str) -> None:
        self.__data_thread_queue.put(lambda: self.__upload_model_to_server(value))

    def __upload_model_to_server(self, filename: str) -> None:
        path: Path = Path(filename)

        if not path.exists():
            self.__logger.error(f'Unable to upload! Model does not exist at path: {path.absolute()}')
            self.__client_window.show_alert('Model Upload Failed', f'Unable to upload! Model does not exist at path: {path.absolute()}')
            return
        
        file_size: int = path.stat().st_size

        if file_size > 250 * 1024 * 1024:
            self.__logger.error(f'Model file at "{path.absolute()}" is too large!')
            self.__client_window.show_alert('Model Upload Failed', f'Model file at "{path.absolute()}" is too large!')
            return
        
        try:
            message = comms_desktop.ModelUploadMessage(path.name, path.read_bytes())
        except Exception as e:
            self.__logger.exception(e)
            self.__client_window.show_alert('Model Upload Failed', f'Unable to encode as {comms_desktop.ModelUploadMessage.__name__} message!')
            return

        self.__client.publish(comms_desktop.topic_model_upload, message.pack())

    def __on_set_session_code(self, value: str) -> None:
        if len(value) == 0:
            return

        if self.__session is not None and self.__session.code != value:
            self.__write_session_result()

        self.__session = Session(value)
        self.__client_window.set_session(self.__session)

    def __get_directory_for_session(self) -> Path:
        if self.__output_path is None:
            raise Exception('Output path not set!')

        directory: Path = self.__output_path.joinpath(self.__session.code)
        directory.mkdir(parents=True, exist_ok=True)

        return directory

    def __write_session_result(self) -> None:
        if self.__session is None or not self.__session.has_sample:
            return

        results_path: Path = self.__get_directory_for_session().joinpath('session_result.json')

        stocking_results: dict = {}
        stocking_results['session_code'] = self.__session.code
        stocking_results['samples_used'] = [result.timestamp.strftime(file_timestamp_format) for result in self.__session.samples]
        stocking_results['corals_per_ml_target'] = self.__session.corals_per_ml_target
        stocking_results['fertilisation_tank_volume'] = self.__session.volume_source
        stocking_results['well_volume'] = self.__session.volume_imaging
        stocking_results['rearing_tank_volume'] = self.__session.volume_target
        stocking_results['total_counted'] = self.__session.total_counted
        stocking_results['total_damaged'] = self.__session.total_damaged
        stocking_results['damaged_ratio'] = self.__session.damaged_ratio
        stocking_results['total_eggs'] = self.__session.total_eggs
        stocking_results['egg_ratio'] = self.__session.egg_ratio
        stocking_results['total_fertilised'] = self.__session.total_fertilised
        stocking_results['fertilisation_ratio'] = self.__session.fertilisation_ratio
        stocking_results['corals_per_ml_measured'] = self.__session.corals_per_ml_measured
        stocking_results['corals_in_fertilisation_tank'] = round(self.__session.corals_per_ml_measured * self.__session.volume_source)
        stocking_results['required_fertilisation_tank_water_litres'] = self.__session.water_fertilisation_tank / 1000.0
        stocking_results['required_additional_water_litres'] = self.__session.water_additional / 1000.0
        stocking_results['modifications'] = self.__session.mods

        self.__logger.info(f'Writing session results to {results_path}...')
        results_path.write_text(json.dumps(stocking_results))

    def __on_capture_completed(self, capture_result: CaptureResult) -> None:
        if self.__session is None:
            self.__logger.warning('Capture received but we have no session!')            
            return

        self.__data_thread_queue.put(lambda: self.__session.add_sample(capture_result))

        directory: Path = self.__get_directory_for_session()
        filename_prefix: str = f'{capture_result.timestamp.strftime(file_timestamp_format)}_{self.__session.code}'

        self.__logger.info(f'Storing data to {directory}/{filename_prefix}_...')

        directory.joinpath(f'{filename_prefix}_clean.jpg').write_bytes(capture_result.image_clean)
        directory.joinpath(f'{filename_prefix}_rendered.jpg').write_bytes(capture_result.image_rendered)
        directory.joinpath(f'{filename_prefix}_boxes.json').write_text(encode_boxes_as_json(capture_result.boxes), encoding='utf-8')

        self.__write_session_result()

    def __connection_thread_loop(self) -> None:
        while self.__running:
            if not self.__broker_connected:
                self.__broker_connected = self.__connect_to_mqtt()
                continue

            self.__connection_event.wait()

        if self.__broker_connected:
            self.__logger.info('Disconnecting from MQTT broker...')
            self.__client.disconnect()
            self.__broker_connected = False


    def __data_thread_loop(self) -> None:
        while self.__running:
            job: Optional[Callable[[], None]] = None

            try:
                job = self.__data_thread_queue.get(1.0)
            except Empty:
                pass

            if job is not None:
                job()

    def __shutdown(self) -> None:
        self.__write_session_result()

        self.__client.publish(comms_desktop.topic_client_connected, comms.pack_bool_message(False), retain=True)

        self.__running = False

        self.__connection_event.set()
        self.__connection_thread.join()

        self.__data_thread_queue.put(lambda: self.__logger.info('Shutting down the data thread...'))
        self.__data_thread.join()
        
    def start(self) -> None:
        self.__data_thread.start()
        self.__connection_thread.start()


def main() -> None:
    logging.basicConfig()
    logger: Logger = logging.getLogger(SOFTWARE_NAME)
    logger.setLevel(logging.DEBUG)

    logger.info(f'Starting {SOFTWARE_TAG}')

    options: Options = Options()

    app = AppHandler(software_version, logger)

    client = CslicsDesktopClient(options, app.main_window, logger)
    client.start()
    
    app.start()


if __name__ == '__main__':
    main()
