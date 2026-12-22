from ev3dev2.motor import MoveTank, OUTPUT_A, OUTPUT_B, SpeedPercent
from ev3dev2.sensor import INPUT_1, INPUT_4
from ev3dev2.sensor.lego import ColorSensor
from ev3dev2.sensor.virtual import GPSSensor
from math import sqrt
import time

KP = 1.5
BAZA = 20.0
PORIH = 50.5
FINISH_Y = 85.0
LIMIT = 120.0

def bound(v):
    return max(-100, min(100, v))

tank = MoveTank(OUTPUT_A, OUTPUT_B)
sensor = ColorSensor(INPUT_1)
gps = GPSSensor(INPUT_4)
time.sleep(0.5)
t0 = time.time()
x0, y0, _ = gps.position
path_cm = 0.0
samples = 0
clipped = 0
sum_abs_error = 0.0
switches = 0
last_side = 0
last_log = -2.0
print("TRACE,t_s,x_cm,y_cm,light,left_pct,right_pct,path_cm")
while True:
    # GPS потрібен для фіксації фінішу та статистики, не для поворотів.
    x, y, _ = gps.position
    path_cm += sqrt((x - x0)**2 + (y - y0)**2)
    x0, y0 = x, y
    elapsed = time.time() - t0
    if y >= FINISH_Y or elapsed >= LIMIT:
        break
    value = sensor.reflected_light_intensity
    error = PORIH - value
    left = BAZA - KP * error
    right = BAZA + KP * error
    if left < -100 or left > 100 or right < -100 or right > 100:
        clipped += 1
    left, right = bound(left), bound(right)
    tank.on(SpeedPercent(left), SpeedPercent(right))
    samples += 1
    sum_abs_error += abs(error)
    if abs(error) >= 12:
        side = 1 if error > 0 else -1
        if last_side and side != last_side:
            switches += 1
        last_side = side
    if elapsed - last_log >= 2.0:
        print("TRACE,%.2f,%.2f,%.2f,%d,%.2f,%.2f,%.2f" % (elapsed, x, y, value, left, right, path_cm))
        last_log = elapsed
tank.off()
result = "finish" if y >= FINISH_Y else "timeout"
print("RESULT,kp,status,time_s,final_x_cm,final_y_cm,gps_path_cm,samples,clipped_pct,mean_abs_error,side_switches")
print("RESULT,%.2f,%s,%.3f,%.2f,%.2f,%.2f,%d,%.2f,%.2f,%d" % (KP, result, elapsed, x, y, path_cm, samples, 100.0*clipped/max(1,samples), sum_abs_error/max(1,samples), switches))
