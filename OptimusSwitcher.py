discreteLookup = 'NVIDIA GeForce RTX 4060 Laptop GPU'
integratedLookup = 'Intel Corporation'

import sys
import os
import subprocess
from PySide6 import QtWidgets
from PySide6 import QtCore
from PySide6.QtWidgets import QLabel, QMenu, QPushButton, QSystemTrayIcon, QDialog
from PySide6.QtGui import QIcon
from nvitop import Device


def get_device():
    for device in Device.all():
        if discreteLookup not in device.name():
            continue
        return device

foundDevice: Device = get_device()


def in_use_at_all():
    in_use = False
    device = foundDevice
    if device.processes():
            in_use = True
    return in_use

def kwin_owned():
    device = foundDevice
    processes = device.processes()
    if processes:
        for pid, proc in processes.items():
            if "kwin" in proc.name() or "plasmashell" in proc.name():
                return True
    return False

gpuInUse = False
class MyWidget(QtWidgets.QWidget):
    nextGpuMode: str

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Optimus Switcher")

        self.btnDiscrete = QtWidgets.QPushButton("Switch mode to Discrete")
        self.btnIntegrated = QtWidgets.QPushButton("Switch mode to Integrated")

        self.text = QtWidgets.QLabel("Checking for your " + discreteLookup,
                                     alignment=QtCore.Qt.AlignCenter)

        self.layout = QtWidgets.QVBoxLayout(self)
        self.layout.addWidget(self.text)
        self.layout.addWidget(self.btnDiscrete)
        self.layout.addWidget(self.btnIntegrated)


        self.tray_icon = QSystemTrayIcon()
        fDir = __file__.split("/OptimusSwitcher.py")[0]
        self.tray_icon.setIcon(QIcon(f"{fDir}/main_integrated.png"))

        gpuInUse = in_use_at_all()
        self.nextGpuMode = 'unknown'
        if not gpuInUse:
            self.nextGpuMode = 'discrete'
        else:
            if kwin_owned():
                self.nextGpuMode = 'integrated'
        currentMode = "integrated" if self.nextGpuMode == "discrete" else "discrete"
        self.tray_icon.setIcon(QIcon(f"{fDir}/main_{currentMode}.png"))
        self.text.setText(f"Found {foundDevice.name()} on {foundDevice.bus_id()}\nCurrent Mode: {currentMode}\nNext Mode: {self.nextGpuMode}")
        self.btnIntegrated.clicked.connect(lambda: (showDialog(self.btnIntegrated, "integrated")))
        self.btnDiscrete.clicked.connect(lambda: (showDialog(self.btnDiscrete, "discrete")))

        self.tray_icon.setToolTip("Current Mode: " + currentMode)

        trayMenu = QMenu()
        trayMenu.addAction("Current Mode: " + currentMode)
        trayMenu.addAction("Open App", self.show)
        trayMenu.addAction("Switch to " + self.nextGpuMode, lambda:(showDialog(self.btnDiscrete, self.nextGpuMode)))
        trayMenu.addAction("Exit", lambda:(exit()))
        self.tray_icon.setContextMenu(trayMenu)
        self.tray_icon.show()

        

def addressForIntegrated():
    result = script('lspci | grep "VGA"')
    for res in result.splitlines():
        if integratedLookup in res:
            return res.split(" ")[0]

@QtCore.Slot()
def doSwitch(self: QPushButton, text: QLabel, nextMode:str):
    self.setDisabled(True)
    integD = addressForIntegrated()
    nvidiaAddr = foundDevice.bus_id().split("0:")[1]
    text.setText(f"Intel: {integD}\nNVIDIA: {nvidiaAddr}")
    cmdI = f"readlink -f /dev/dri/by-path/pci-0000:{integD}-card"
    cmdN = f"readlink -f /dev/dri/by-path/pci-0000:{nvidiaAddr}-card"
    whereIsIntel = script(cmdI).strip()
    whereIsNvidia = script(cmdN).strip()
    text.setText(f"Intel: {integD} : {whereIsIntel}\nNVIDIA: {nvidiaAddr} : {whereIsNvidia}")
    sessionId = script("loginctl show-session $(loginctl session-status | head -n 1 | awk '{print $1}') -p Seat").strip().split("=")[1]
    sessionTerminate = f"loginctl terminate-seat {sessionId}"
    wantedScript = ''
    scriptLoc = '~/.config/plasma-workspace/env/optimus-switcher.sh'
    if nextMode == "integrated" or nextMode == "fallback":
        wantedScript = f'export KWIN_DRM_DEVICES={whereIsIntel}:{whereIsNvidia}'
    elif nextMode == "discrete":
        wantedScript = f'export KWIN_DRM_DEVICES={whereIsNvidia}:{whereIsIntel}'
    with open(os.path.expanduser(scriptLoc), "w") as f:
        f.write(wantedScript)
    script(f"systemctl restart plasmalogin && {sessionTerminate}")

def script(cmd):
    result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True).stdout
    return result

def showDialog(q: MyWidget, to):
    button = QtWidgets.QPushButton("Confirm")
    text = QtWidgets.QLabel(f"To switch to {to}, you will be logged out.")
    d = QDialog(q)
    d.setWindowTitle("Switching to " + to+" mode")
    d.layout = QtWidgets.QVBoxLayout(d)
    d.layout.addWidget(text)
    d.layout.addWidget(button)
    button.clicked.connect(lambda: (doSwitch(button, text, to)))
    d.show()

if __name__ == "__main__":
    app = QtWidgets.QApplication([])
    # app.setQuitOnLastWindowClosed(False)
    widget = MyWidget()
    widget.resize(400, 200)

    sys.exit(app.exec())
