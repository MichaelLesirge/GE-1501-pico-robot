"""ALL PINS"""

# ---------- HM-10 Bluetooth (UART0) ----------
BLE_UART_ID = 0
BLE_TX_PIN = 0
BLE_RX_PIN = 1
BLE_BAUDRATE = 9600

# ---------- drivetrain (H-bridge) ----------
LEFT_FORWARD_PIN = 18
LEFT_REVERSE_PIN = 17
LEFT_PWM_PIN = 16
RIGHT_FORWARD_PIN = 13
RIGHT_REVERSE_PIN = 14
RIGHT_PWM_PIN = 15
RIGHT_INVERTED = True

# ---------- turret radar: an ultrasonic on a servo ----------
TURRET_SERVO_PIN = 12  # power on VBUS
TURRET_TRIGGER_PIN = 3  # ultrasonics powered from VSYS
TURRET_ECHO_PIN = 2

# ---------- front radar: a fixed ultrasonic facing forward ----------
FRONT_TRIGGER_PIN = 5
FRONT_ECHO_PIN = 4

# ---------- other ----------
LED_PIN = 19
LED_COUNT = 12
BUZZER_PIN = 6
BUTTON_PIN = 11
