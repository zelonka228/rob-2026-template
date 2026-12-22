# Gears / ev3dev2. Variant 3-3-5. Same file for both configurations.
# Positive heading is clockwise from North; at A the chassis faces East.
from ev3dev2.motor import MoveTank, OUTPUT_A, OUTPUT_B
from ev3dev2.sensor.lego import GyroSensor, ColorSensor
from ev3dev2.sensor.virtual import GPSSensor
import time, math

drive = MoveTank(OUTPUT_A, OUTPUT_B)
gyro = GyroSensor('in1')
gps = GPSSensor('in2')
try:
    color = ColorSensor('in3')
except TypeError:
    color = None

# Schematic of passable corridors only, NOT a preloaded list of dangerous cells.
EDGES = [(0,1),(1,2),(0,3),(3,4),(4,5),(5,2),(3,6),(4,7),(5,8)]
A, B = 0, 2
def xy(n):
    return (-36+36*(n%3), -36+36*(n//3))
def shortest(start, excluded):
    q = [[start]]
    seen = [start]
    while q:
        p = q.pop(0)
        u = p[-1]
        if u == B:
            return p
        for e in EDGES:
            if u not in e:
                continue
            v = e[1] if e[0] == u else e[0]
            if v not in seen and v not in excluded:
                seen.append(v)
                q.append(p+[v])
    return []
def clip(x, a, b):
    return min(b, max(a, x))
def wrap(a):
    return (a + 180) % 360 - 180

def approach(node, sensing):
    tx,ty=xy(node)
    begin=time.time()
    while time.time()-begin < 30:
        px,py,alt=gps.position
        dx,dy=tx-px,ty-py
        dist=math.sqrt(dx*dx + dy*dy)
        if dist < 2:
            drive.off()
            return 'reached'
        err=wrap(math.atan2(dx,dy)*180/math.pi - (gyro.angle+90))
        if abs(err)>13:
            turn=clip(0.52*abs(err),7,28)
            if err<0: turn=-turn
            drive.on(turn,-turn)
        else:
            if sensing and color is not None:
                rr,gg,bb=color.rgb
                if rr>65 and rr>1.7*gg and rr>1.7*bb:
                    drive.off()
                    print('RED',node,'RGB',rr,gg,bb,'XY',round(px,2),round(py,2))
                    return 'red'
            power=clip(dist*1.65,10,42)
            corr=clip(err*.78,-16,16)
            drive.on(power+corr,power-corr)
        time.sleep(0.035)
    drive.off()
    return 'timeout'

def mission():
    started=time.time()
    time.sleep(.4)
    cur=A
    excluded=[]
    visited=[A]
    print('SENSOR', 'in3' if color is not None else 'absent')
    for attempt in range(16):
        if cur==B:
            print('DELIVERY_STOP','cells',visited,'blocked',excluded,'elapsed_s',round(time.time()-started,2))
            return
        route=shortest(cur,excluded)
        if len(route)<2:
            print('FAIL no safe route')
            return
        nxt=route[1]
        print('PLAN',route)
        status=approach(nxt,True)
        if status=='red':
            excluded.append(nxt)
            # Return to the known-safe cell centre before turning into a new passage.
            if approach(cur,False)!='reached':
                print('FAIL return')
                return
        elif status=='reached':
            cur=nxt
            visited.append(cur)
            print('CELL',cur)
        else:
            print('FAIL',status)
            return
    print('FAIL replan limit')

try:
    mission()
finally:
    drive.off()
