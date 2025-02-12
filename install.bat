python3 -m venv venv
.\venv\Scripts\python -m pip install --upgrade pip
.\venv\Scripts\python -m pip install -r cslics_desktop_mvp\client\requirements.txt
echo .\venv\Scripts\python -m cslics_desktop_mvp.client.main -b 192.168.1.20 > cslics_desktop.bat
