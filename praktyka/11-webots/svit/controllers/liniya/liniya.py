"""Робота 11. П-регулятор слідування за лінією для e-puck у Webots R2025a.

За замовчуванням запускається KP=0.005. Для відтворення серії змініть KP
і скиньте симуляцію. У пакетному режимі KP можна задати через змінну LAB11_KP,
а шлях до додаткового CSV з телеметрією — через LAB11_TRACE.
"""
import csv
import os
from controller import Robot

TIMESTEP = 32     # мс, крок світу
BAZA = 1.3        # рад/с — базова швидкість; максимум e-puck 6.28
KP = float(os.environ.get("LAB11_KP", "0.005"))  # рад/с на одиницю помилки
PORIH = 573       # (300 + 846) / 2; менше — під датчиком чорне
CHAS = 60         # с модельного часу на один прогін
MAX = 6.28        # рад/с — більше мотор e-puck не дасть
R = 0.0205        # м — радіус колеса e-puck

robot = Robot()

livyi = robot.getDevice("left wheel motor")
pravyi = robot.getDevice("right wheel motor")
for m in (livyi, pravyi):
    m.setPosition(float("inf"))   # режим швидкості, а не кута
    m.setVelocity(0.0)
enk = [robot.getDevice("left wheel sensor"), robot.getDevice("right wheel sensor")]
for e in enk:
    e.enable(TIMESTEP)            # енкодери коліс: на скільки радіан повернулось колесо

gs = []
for imya in ("gs0", "gs1", "gs2"):        # лівий, центральний, правий
    s = robot.getDevice(imya)
    s.enable(TIMESTEP)                     # без enable датчик мовчить
    gs.append(s)

print("BAZA = %.2f рад/с, KP = %.4f, PORIH = %d" % (BAZA, KP, PORIH))
krokiv = 0
bez_linii = 0
ostannya = 0.0

trace = None
if os.environ.get("LAB11_TRACE"):
    trace = open(os.environ["LAB11_TRACE"], "w", newline="", encoding="utf-8")
    out = csv.writer(trace)
    out.writerow(["step", "t_s", "gs0", "gs1", "gs2", "outside", "err", "v_l", "v_p", "enc_l", "enc_p"])

while robot.step(TIMESTEP) != -1:
    krokiv += 1
    livo, centr, pravo = [s.getValue() for s in gs]

    if krokiv % 16 == 0 and robot.getTime() <= 10:      # перші 10 с, кожні ≈0,5 с
        print("t = %4.1f с   gs0 %4.0f   gs1 %4.0f   gs2 %4.0f" % (robot.getTime(), livo, centr, pravo))

    if min(livo, centr, pravo) < PORIH:      # хоч один датчик бачить лінію
        pomylka = livo - pravo               # > 0 — лінія праворуч
        ostannya = pomylka
    else:                                    # лінію загублено:
        bez_linii += 1                       # крутимося туди, де бачили її востаннє
        pomylka = 600.0 if ostannya >= 0 else -600.0

    # Лінія праворуч: ліве колесо має обертатися швидше.
    v_l = BAZA + KP * pomylka
    v_p = BAZA - KP * pomylka

    v_l = max(-MAX, min(MAX, v_l))
    v_p = max(-MAX, min(MAX, v_p))
    livyi.setVelocity(v_l)
    pravyi.setVelocity(v_p)

    if trace:
        out.writerow([krokiv, round(robot.getTime(), 3), round(livo, 3), round(centr, 3),
                      round(pravo, 3), int(min(livo, centr, pravo) >= PORIH),
                      round(pomylka, 3), round(v_l, 5), round(v_p, 5),
                      round(enk[0].getValue(), 6), round(enk[1].getValue(), 6)])

    if robot.getTime() >= CHAS:
        livyi.setVelocity(0)
        pravyi.setVelocity(0)
        shlyakh = (enk[0].getValue() + enk[1].getValue()) / 2 * R    # s = кут · r
        print("ПІДСУМОК: KP = %.4f, BAZA = %.2f — без лінії %.1f %% кроків, шлях %.2f м"
              % (KP, BAZA, bez_linii * 100.0 / krokiv, shlyakh))
        break

if trace:
    trace.close()
