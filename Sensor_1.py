#!/usr/bin/env python3

import sys
import time
import os

IS_MICROPYTHON = (sys.implementation.name == "micropython")
IS_ESP32 = (sys.platform == "esp32")

def to_str(val):
    if isinstance(val, bytes):
        return val.decode("utf-8")
    return val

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
        import network
        import esp32
        from machine import Pin, PWM, deepsleep, UART
        from neopixel import NeoPixel

        WIFI_SSID = "Czaderski-Mesh"
        WIFI_PASS = "Ibanez570!"
        REDIS_HOST = "192.168.68.109"

        uart = UART(1, baudrate=9600, rx=Pin(17), tx=Pin(16))
        off_button = Pin(6, Pin.IN, Pin.PULL_UP)
        wlan = network.WLAN(network.STA_IF)
        wlan.active(False)
        time.sleep(0.5)
        wlan.active(True)
        time.sleep(0.5)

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

def add_float(key, amount):
    current = float(to_str(r.get(key)) or 0)
    r.set(key, str(current + float(amount)))

globals()["my_identity"] = 3

def shutdown_cleanly():
    if to_str(r.get("game_active")) == "true":
        if globals().get("my_number") != None and globals().get("died") == "no":
            r.set(f"player_{globals().get('my_number')}_cheated", "true")
            r.set("someone_cheated", "true")
        elif globals().get("my_number") != None and globals().get("died") == "yes":
            add_float(player_personal_counter, -float(globals().get("death_penalty") or 0))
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

while True:
    if IS_ESP32 and off_button.value() == 0:
        shutdown_cleanly()
    if to_str(r.get("data_in")) == "true":
        break
    else:
        time.sleep(1.0)

globals()["my_number"] = to_str(r.get(str(globals().get('my_identity')) + "_owner"))
globals()["life_model"] = to_str(r.get("life_model"))
globals()["died"] = "no"
globals()["death_penalty"] = to_str(r.get("death_penalty"))

pass_error = "False"
FF_value = float(to_str(r.get("ff_penalty")))
Hit_value = float(to_str(r.get("hit_points")))
getting_hit_value = float(to_str(r.get("hit_penalty")))
invincibility_frames_1 = float(to_str(r.get("invincibility_frames_1")))
invincibility_frames_2 = float(to_str(r.get("invincibility_frames_2")))
invincibility_frames_3 = float(to_str(r.get("invincibility_frames_3")))
Playercount = int(to_str(r.get("Playercount")))
Game_mode = to_str(r.get("game_mode"))

player_personal_counter = to_str(r.hget(f"player_{globals().get('my_number')}", f"player_{globals().get('my_number')}_counter"))
player_team_counter = to_str(r.hget(f"player_{globals().get('my_number')}", f"player_{globals().get('my_number')}_team_counter"))

team_colour_name = to_str(r.get(f"player_{globals().get('my_number')}_colour"))
team_rgb = COLOR_MAP.get(team_colour_name, (50, 50, 50))

while True:
    if IS_ESP32 and off_button.value() == 0:
        shutdown_cleanly()
    if to_str(r.get("game_active")) == "true":
        break
    else:
        time.sleep(1.0)
print("Begin!")

if IS_ESP32:
    led[0] = team_rgb
    led.write()

CORE_SYSTEM_STATE = set(globals().keys())

while True:
    if Game_mode == "1":
        if float(to_str(r.get(f"Lifes_{globals()['my_number']}"))) <= 0:
            globals()["died"] = "yes"
            shutdown_cleanly()

    if IS_ESP32:
        while uart.any():
            uart.read()
        rx_buffer = ""
        packets = []
        last_status_check = time.ticks_ms()
        last_byte_time = 0

        while True:
            now = time.ticks_ms()

            if off_button.value() == 0:
                shutdown_cleanly()

            if time.ticks_diff(now, last_status_check) > 500:
                last_status_check = now
                if to_str(r.get("game_active")) != "true":
                    shutdown_cleanly()

            if uart.any():
                data = uart.read()
                if data:
                    try:
                        rx_buffer += data.decode("utf-8")
                        last_byte_time = now
                    except UnicodeError:
                        pass

            while rx_buffer.count("#") >= 2:
                start = rx_buffer.index("#")
                end = rx_buffer.index("#", start + 1)
                token = rx_buffer[start + 1 : end]
                if token.isdigit():
                    packets.append(int(token))
                rx_buffer = rx_buffer[end:]

            if len(packets) >= 3 or (len(packets) > 0 and time.ticks_diff(now, last_byte_time) > 30):
                spd = str(max(set(packets), key=packets.count))
                while uart.any():
                    uart.read()
                break

            time.sleep(0.002)

    else:
        try:
            termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)
        except Exception:
            pass 
        def get_fast_input(icon_number):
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

        spd = get_fast_input(20)

    for i in range(1, Playercount + 2):
        if i == Playercount + 1:
            pass_error = "True"
            break
        elif spd == str(i):
            universal_hset = "player_" + f"{i}"
            spd_team_counter = to_str(r.hget(universal_hset, "player_" + f"{i}" + "_team_counter"))
            spd_personal_counter = to_str(r.hget(universal_hset, "player_" + f"{i}" + "_counter"))
            spd_gun = to_str(r.get("player_" + f"{i}" + "_artillery"))
            spd_damage = float(to_str(r.get(spd_gun + "_damage")))
            break

    if i == int(globals().get('my_number')):
        print("Invalid input")
    elif pass_error == "False":
        if IS_ESP32:
            led[0] = (150, 0, 0)
            led.write()

        if spd_team_counter == player_team_counter:
            add_float(spd_team_counter, FF_value)
            add_float(spd_personal_counter, FF_value)
            add_float(f"player_{globals().get('my_number')}_ffires", 1)
        else:
            add_float(spd_team_counter, Hit_value)
            add_float(spd_personal_counter, Hit_value)
        if Game_mode == "2":
            add_float("Kills_" + f"{i}", 1)
        add_float(player_team_counter, getting_hit_value)
        add_float(player_personal_counter, getting_hit_value)
        if Game_mode == "1":
            add_float(f"Lifes_{globals()['my_number']}", -spd_damage)
            if float(to_str(r.get(f"Lifes_{globals()['my_number']}"))) <= 0:
                add_float("Kills_" + f"{i}", 1)
                globals()["died"] = "yes"
                shutdown_cleanly()
        add_float(f"player_{i}_gothits", 1)
    pass_error = "False"

    current_state = set(globals().keys())
    protected = {
        'CORE_SYSTEM_STATE', 'clutter_variables', 'var'}
   
    
    clutter_variables = current_state - CORE_SYSTEM_STATE - protected
    for var in clutter_variables:
        del globals()[var]
    if Game_mode == "2":
        time.sleep(float(invincibility_frames_2))
    elif Game_mode == "1" and globals().get("life_model") == "1":
        time.sleep(float(invincibility_frames_1))
    elif Game_mode == "1" and globals().get("life_model") == "2":
        time.sleep(float(invincibility_frames_3))

    if IS_ESP32:
        led[0] = team_rgb
        led.write()
