## CSLICS Desktop MVP

### Setup for the client

```
pip3 install -r cslics_desktop_mvp/client/requirements.txt
```

### Run the client

The following assumes you have a normal CSLICS Desktop unit which has been configured to have the static IP address `192.168.1.20` and an MQTT Broker port of `1883`.
Should this not be the case, more explanation for the arguments is provided using the `--help` argument.

```
python3 -m cslics_desktop_mvp.client.main -b 192.168.1.20
```
