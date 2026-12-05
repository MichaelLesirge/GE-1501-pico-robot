# Raspberry-Pi Pico Microcontroller Robot

Robot project for Cornerstone of Engineering 1 (GE 1501) at Northeastern University.

This project consists of two programs that talk over Bluetooth (an HM-10 on the robot, BLE on the laptop).

## Features


## Folders

| Folder     | Runs on                    | What it is                                                        |
| ---------- | -------------------------- | ----------------------------------------------------------------- |
| `robot/`   | the Pico, MicroPython  | everything copied onto the board
| `station/` | the laptop, CPython    | the pygame GUI and controls                                        |
| `robot/shared/` | both                 | protocol, kinematics, constants. Inside robot code, and the laptop just imports it |

## Setup

### Setup
```sh
python -m venv .venv
.venv\Scripts\activate
pip install -e .          # pygame-ce, bleak, mpremote, and makes robot/shared importable
```

Open **`pico.code-workspace`** in VS Code to use the correct interpreter for both folders at once.

### Run

```sh
python deploy.py          # copy robot/ to the Pico and restart it
python -m station         # start the control station
```

