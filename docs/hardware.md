# Door controller wiring

[Project overview](../README.md) · [Lock control](../backend/routers/door_router.py) · [Doorbell listener](../backend/doorbell.py)

The Raspberry Pi 4 uses **BCM numbering**. For example, GPIO 18 is physical pin 12. The camera connects over CSI and the 12 V supply powers the solenoid.

![GPIO 18 through a 1 kΩ resistor to a TIP122 with a diode across the solenoid. GPIO 23 reads a button and GPIO 24 drives the buzzer.](assets/wiring.svg)

## Lock driver

The Pi sends a 3.3 V control signal. The TIP122 switches the return path of the 12 V coil. When the driver turns off, the 1N4007 gives the coil current a path to decay.

| Connection | Wiring on the prototype |
| --- | --- |
| Control | GPIO 18 (pin 12) → 1 kΩ resistor → TIP122 base (pin 1) |
| Switched return | Solenoid negative → TIP122 collector (pin 2) and diode anode |
| Supply | Solenoid positive → +12 V and diode cathode (banded end) |
| Common ground | Pi GND (pin 9), TIP122 emitter (pin 3) and supply negative |

The API sets GPIO 18 HIGH to release the bolt. A background task sets it LOW after seven seconds if the stored state is still unlocked. The dashboard displays the commanded state. There is no separate sensor confirming bolt position.

## Doorbell

| Signal | Header pins | Behavior |
| --- | --- | --- |
| Push button | GPIO 23 (pin 16) and GND (pin 14) | Internal pull-up. Pressing the button pulls the input LOW. |
| Active buzzer | GPIO 24 (pin 18) and GND (pin 20) | The output stays HIGH while the button is held. |

A press starts a photo alert if the 15-second cooldown has elapsed. The buzzer follows the button even during that cooldown.

This diagram records the prototype wiring. Check the [Pi GPIO specifications](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#gpio) and the actual load ratings before building. Keep 12 V off the GPIO pins and use a separate driver for any buzzer that exceeds their output rating.
