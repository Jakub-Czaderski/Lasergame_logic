#!/usr/bin/env python3
import sys
import time
import random
import os

IS_MICROPYTHON = (sys.implementation.name == "micropython")
IS_ESP32 = (sys.platform == "esp32")

def to_str(val):
    if isinstance(val, bytes):
        return val.decode("utf-8")
    return val

def shutdown_cleanly():
    if IS_ESP32:
        led[0] = (0, 0, 0)
        led.write()
        while off_button.value() == 0:
            time.sleep(0.05)
        time.sleep(0.2)

        time.sleep(0.05)
        esp32.wake_on_ext1(pins=(off_button,), level=esp32.WAKEUP_ALL_LOW)
        deepsleep()
    else:
        sys.exit()

COLOR_MAP = {
    "red": (50, 0, 0),
    "green": (0, 50, 0),
    "blue": (0, 0, 50),
    "orange": (55, 20, 0),
    "yellow": (50, 45, 0),
    "purple": (35, 0, 50),
    "firebrick": (45, 8, 8),
    "forest green": (8, 40, 8),
    "royal blue": (12, 22, 55),
    "tomato": (55, 16, 10),
    "gold": (55, 42, 0),
}

if IS_MICROPYTHON:
    import picoredis
    if IS_ESP32:
        import esp32
        from machine import Pin, deepsleep, PWM, UART
        import network
        from neopixel import NeoPixel

        WIFI_SSID = "Czaderski-Mesh"
        WIFI_PASS = "Ibanez570!"
        REDIS_HOST = "192.168.68.109"

        FREE_PINS = [4]
        buttons = [Pin(p, Pin.IN, Pin.PULL_UP) for p in FREE_PINS]
        off_button = Pin(6, Pin.IN, Pin.PULL_UP)
        wlan = network.WLAN(network.STA_IF)
        wlan.active(False)
        time.sleep(0.5)
        wlan.active(True)
        time.sleep(0.5)
        uart = UART(1, baudrate=9600, tx=Pin(16), rx=Pin(17))

        wlan.connect(WIFI_SSID, WIFI_PASS)
        while not wlan.isconnected():
            time.sleep(0.2)
        wlan.config(pm=wlan.PM_NONE)

        led = NeoPixel(Pin(8, Pin.OUT), 1)
        led[0] = (0, 0, 0)
        led.write()
    else:
        REDIS_HOST = "127.0.0.1"

    r = picoredis.Redis(host=REDIS_HOST, port=6379)
else:
    import redis
    r = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)

if not IS_ESP32:
    import tty
    import termios

while True:
    if IS_ESP32 and off_button.value() == 0:
        shutdown_cleanly()
    if to_str(r.get("data_in")) == "true":
        break
    else:
        time.sleep(1.0)

globals()["my_name"] = "1"
owner = to_str(r.get(str(globals().get('my_name')) + "_gun_owner"))
me = to_str(r.get(f"player_{owner}_artillery"))
wait = float(to_str(r.get(me + "_cooldown")))
activate = float(to_str(r.get(me + "_chance_to_miss")))
team_colour_name = to_str(r.get(f"player_{owner}_colour"))
team_rgb = COLOR_MAP.get(team_colour_name, (50, 50, 50))

if IS_ESP32:
    led[0] = team_rgb
    led.write()

while True:
    if IS_ESP32:
        if off_button.value() == 0:
            shutdown_cleanly()
    if to_str(r.get("game_active")) == "true":
        print("begin")
        break
    else:
        time.sleep(1.0)

while True:    
    if me != "Minigun" and IS_ESP32:
        while any(b.value() == 0 for b in buttons):
            time.sleep(0.01)

    if IS_ESP32:
        while not any(b.value() == 0 for b in buttons):
            if off_button.value() == 0:
                led[0] = (0, 0, 0)
                led.write()
                shutdown_cleanly()
            time.sleep(0.01)
    else:
        try:
            termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)
        except Exception:
            pass

        def get_fast_input(icon_number=1):
            fd = sys.stdin.fileno()
            old_settings = termios.tcgetattr(fd)
            result = ""
            try:
                tty.setraw(sys.stdin.fileno())

                while len(result) < icon_number:
                    char = sys.stdin.read(1)

                    if char == '\x03':
                        raise KeyboardInterrupt

                    result += char
                    print(char, end="", flush=True)

            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

            print()
            return result

        start = get_fast_input(1)

    if random.random() < activate:
        may_I = "no"
    else:
        may_I = "yes"

    if to_str(r.get("player_" + str(owner) + "_cheated")) == "true":
        if IS_ESP32:
            led[0] = (0, 0, 0)
            led.write()
        shutdown_cleanly()
    if to_str(r.get("game_active")) != "true":
        if not IS_ESP32:
            os.system("cvlc --play-and-exit ~/Muzyka/Game_over.mp3")
            if to_str(r.get("won")) == globals().get("my_name"):
                os.system("cvlc --play-and-exit ~/Muzyka/Victory.mp3")
        if IS_ESP32:
            led[0] = (0, 0, 0)
            led.write()
        shutdown_cleanly()

    packet = f"#{owner}#".encode("utf-8")
    if IS_ESP32:
        led[0] = (50, 50, 50)
        led.write()
        if may_I == "yes":
            for _ in range(6):
                uart.write(packet)
                time.sleep(0.005)
    elif not IS_ESP32:
        os.system("cvlc --play-and-exit ~/Muzyka/Lasersound.mp3 &")
        if may_I == "yes":
            for _ in range(6):
                print(packet)
                time.sleep(0.005)

#############################################

    if may_I == "yes":
        for _ in range(6):
            print(packet)
            time.sleep(0.005)

#############################################

    r.incrby(f"player_{owner}_shots", 1)
    if IS_ESP32:
        led[0] = team_rgb
        led.write()
    time.sleep(wait)
