from ev3dev2.sensor import INPUT_1
from ev3dev2.sensor.lego import ColorSensor
import time

sensor = ColorSensor(INPUT_1)
time.sleep(0.5)
samples = []
for i in range(12):
    samples.append(sensor.reflected_light_intensity)
    time.sleep(0.05)
print("CAL", ",".join([str(s) for s in samples]))
