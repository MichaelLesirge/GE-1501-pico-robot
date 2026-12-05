# Raspberry-Pi Pico Robot

Robot project for Cornerstone of Engineering 1 (GE 1501) at Northeastern University using Raspberry-Pi Pico microcontroller.

<img height="300" alt="Photo of robot" src="https://github.com/user-attachments/assets/b3de8f20-ac90-4500-8847-6d59bb26021a" />

<img height="290" alt="Screenshot of laptop, robot control station" src="https://github.com/user-attachments/assets/7aac0b17-6640-4083-b13d-29ace49c3f61" />


This project consists of two programs that talk over Bluetooth (an HM-10 on the robot, BLE on the laptop). 

The robot consisted of
- A servo mounted ultrasonic sensor "radar" system to map the world in front of it.
- Front mounted ultrasonic sensor
- Simple two-motor drive using H-bridge motor driver allowing for control with PWM over GPIO pins
- LED strip and buzzer

## Folders

| Folder     | Runs on                    | What it is                                                        |
| ---------- | -------------------------- | ----------------------------------------------------------------- |
| `robot/`   | the Pico, MicroPython  | everything here is copied onto the board
| `station/` | the laptop, CPython    | the pygame GUI and keyboard/xbox controls                                        |
| `robot/shared/` | both                 | protocol & constants. Lives with robot code, the laptop just imports it |

## Video demo


https://github.com/user-attachments/assets/4252dd0d-7afe-4540-974f-6591ba6f51d0

<img width="644" height="406" alt="image" src="https://github.com/user-attachments/assets/990b66ca-ebc6-4d22-856f-96aa52f41fba" />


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

