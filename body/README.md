# Fennec body (revision B1)

The physical creature from the app art, built around the real parts: an
ivory head with a screen face behind a smoked visor, a lilac rim, two
fennec ears, a light lilac body with an ivory chest panel and status light,
static arms, boots, and a cable tail. Six joints, five MG90S servos on a
PCA9685, the ST B-L475E-IOT01A in the head.

Size: 168 W x 67 D x 228 H mm with the ears (head top at 200 mm), about
555 g with ballast. The dev board sets this size; the custom board in the
plan's phase 5 is what brings it down to 15 cm.

Nothing is printed yet. Every number carries a status in the source:
published (datasheet or manual), estimated (read off a drawing, measure
it), assumed (typical part, check the one you buy), nominal (design choice).

## Files

| file | what it is |
| :- | :- |
| `fennec_body.py` | the design: every dimension and part, writes `out/fennec_body.json` |
| `cad.py` | solid engine (CadQuery): shapes, links, joint poses |
| `check.py` | collisions over the motion range, tipping, servo torque, print bed fit |
| `export.py` | STEP files (whole body and one per moving link) and rendered views |
| `fusion/FennecBody/` | Fusion script: builds the design with joints you can drag |
| `out/` | generated, not in git: JSON, `step/`, renders, `check_report.json` |

Run, from the project folder:

```bash
~/.local/bin/uv venv -p 3.12 body/.venv
~/.local/bin/uv pip install -p body/.venv/bin/python cadquery vtk
body/.venv/bin/python body/fennec_body.py
body/.venv/bin/python body/check.py
body/.venv/bin/python body/export.py
```

Fusion: UTILITIES > ADD-INS > Scripts and Add-Ins > + > `body/fusion/FennecBody`
> Run. It opens a new design, imports each link from `out/step`, colours it,
grounds the body and adds six revolute joints with the limits below. Pan and
both ears show the opposite sign in Fusion (their axes point the other way).

## Layout and why

- **Board in the head, portrait, top side facing forward.** It is 90 x 62 mm,
  the only place it fits. Facing forward puts the VL53L0X behind the face,
  so the distance sensor looks wherever the head looks, and it turns the
  two microphones (21 mm apart along the board's short edge) into a
  horizontal pair: `sound_dir` becomes true left and right of the face.
  Lying flat with the USB at the back, as on the desk today, that pair sits
  front to back.
- **Board centred.** Shifted sideways to put the ToF on the centre line, its
  corners hit the head's rounded corners. Centred, the ToF window sits 26.5 mm
  off centre under the visor, and a matching vent dot on the other side keeps
  the face symmetric. Both dots get a dark lilac rim.
- **Screen face.** A 3.5 inch 480x320 SPI TFT behind a 2 mm smoked acrylic
  visor. The firmware draws the eyes, smile and cheeks the app shows. The
  ToF window needs a clear 15 mm opening and a stepped tunnel that stays
  outside its 25 degree cone; a cover over it would read as a target.
- **Head chassis.** The back shell carries a 2 mm plate: the board on four
  standoffs in front, the two ear servos, the tilt servo and the PCA9685
  behind it. The front shell, bezel, visor and display screw to it.
- **Neck.** The pan servo hangs under the torso top. A yoke on its horn rises
  as two posts into the head; the tilt servo lives in the head, its horn
  screwed to the left post, an M3 idler pin in the right one.
- **Ears.** Servo inside each upper rear corner, shaft outward, a printed
  6 mm axle through the side wall into a lilac hub, the fin on the hub. The
  ear pitches forward (perk) and back (droop), as the firmware expects. The
  viewer's left ear is taller, as in the art.
- **Body.** Pan servo at the top, tail servo on the back wall, USB-C 5 V in at
  the back, a power board on the floor, room for the ear chip (XIAO ESP32S3),
  a 20 x 15 mm speaker behind the side grille and a 2S pack.
- **Feet.** A 20 x 6 mm steel disc in each sole keeps the centre of mass low.

## Joints

| joint | channel | range here | firmware today | note |
| :- | :- | :- | :- | :- |
| ear_l (viewer's left) | 0 | -45 to +60 | -45 to +60 | positive perks forward |
| ear_r | 1 | -45 to +60 | -45 to +60 | |
| pan | 2 | -60 to +60 | -60 to +60 | positive turns the face to the viewer's left, as the app draws it |
| tilt | 3 | -20 to +15 | -30 to +30 | clamp in `src/body.cpp` before the servos go in |
| tail | 4 | -40 to +40 | -40 to +40 | |
| chest light R, G, B | 5, 6, 7 | | cheek colour | the cheeks are on the screen now; these channels light the chest |

`bridge/calibrate.py` sets each servo's centre and direction, so a reversed
horn is fixed in software.

## Check results (`body/check.py`)

- Collisions: none at rest, at every joint limit, at the four pan and tilt
  corners, with the ears at both limits on a tilted head, and with the tail
  swinging on a turned head (23 poses, real solids, 0.5 mm3 tolerance).
- Tipping: the centre of mass stays 13 to 18 mm inside the feet; it tips at
  7 degrees with the head tilted up, 10 at rest.
- Tilt servo: the head (330 g) needs up to 0.081 N m, 46 percent of an
  MG90S stall at 4.8 V. It holds, but runs warm if it holds all day. Ears
  and tail use about 1 percent. The pan servo carries 340 g on its bearing.
- Print: 37 parts, about 330 g of filament, all fit the 256 mm Bambu bed.

## Parts to buy

| part | count | note |
| :- | :- | :- |
| 3.5 inch SPI TFT 480x320, ST7796S (LCDwiki MSP3520 class) | 1 | module 98 x 56 mm assumed; measure it, the bezel and carrier bars follow it |
| MG90S micro servo | 5 | plus one spare for the plan's sixth joint |
| PCA9685 16 channel servo driver (Adafruit 815 size) | 1 | solder the servo leads to the pads, no header pins |
| Arduino Uno proto shield | 1 | cut to 50 x 58 mm, the face shield |
| micro USB panel mount extension, 10 to 20 cm | 1 | ST-LINK port to the side of the head |
| USB-C 5 V 3 A input breakout | 1 | |
| RGB LED 5 mm, diffused, with resistors | 1 | chest light |
| 2 mm smoked grey acrylic, 100 x 60 mm | 1 | the visor (laser or hand cut) |
| steel disc 20 x 6 mm, or stacked washers | 2 | ballast |
| M2, M2.5 and M3 screws, an M3 shoulder screw, rubber feet | | |

## Wiring proposal (check against `src/` before soldering)

| signal | header pin | MCU pin |
| :- | :- | :- |
| display SCK | D13 | PA5 (also the green LED LD1, it will flicker) |
| display MOSI | D11 | PA7 |
| display CS | D10 | PA2 |
| display DC | D9 | PA15 |
| display RESET | D8 | PB2 |
| display backlight (PWM) | D6 | PB1 |
| PCA9685 SDA, SCL | D14, D15 | PB9, PB8 (as `src/body.cpp` already uses) |
| piezo | D5 | PB4 (unchanged) |
| ear chip UART | D0, D1 | reserved |

## Measure before printing the front shell

These come from the drawing and photo in UM2153 and decide where holes go:

1. ToF centre, both microphone centres and the HTS221, from the board's
   bottom left corner (USB edge up).
2. The two buttons and the ST-LINK micro USB connector.
3. The Arduino header columns (where the face shield's pins go).
4. The display module: PCB, glass, active area and its offset, mounting holes,
   where the pin header is.
5. One MG90S: case, tab height and spacing, boss and shaft position.

Change the numbers at the top of `fennec_body.py`, then run the three
scripts again: the checks tell you what moved into what.

## Print first

1. One ear (fin, hub, drive) with its servo: the look and the axle fit.
2. The yoke and the head back shell: the neck and the tilt servo seat.
3. The front shell last, after the measurements above.
