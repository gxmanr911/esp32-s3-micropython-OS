"""Settings app for esp-OS.

Edits the OS settings files in the root folder:
  config.json  - brightness, rotation, touch invert flags
  options.json - WiFi on/off, SSID, password, Bluetooth on/off and name

Pages:
  DISPLAY - brightness, rotation, touch X/Y flip
  NETWORK - WiFi on/off, SSID, password, IP address, signal strength
  BLUETOOTH - Bluetooth on/off, name, status, connected devices

Controls:
  Tap a row      - change the value (left half lowers, right half raises)
  BOOT button    - switch page (DISPLAY / NETWORK)
  Hold BOOT      - exit back to the app list

Changes apply at once and are saved to disk.
"""

import json
import sys
import time

_here = __file__.replace("\\", "/")
_app_dir = _here[: _here.rfind("/")] if "/" in _here else "."
_root_dir = _app_dir + "/../.." if _app_dir else ".."

import hardware as hw  # noqa: E402

try:
    import settings as os_settings
except Exception:
    os_settings = getattr(hw, "config", None)

try:
    import display as os_display
except Exception:
    os_display = getattr(hw, "display", None)

CONFIG_PATH = _root_dir + "/config.json"
OPTIONS_PATH = _root_dir + "/options.json"


BG = (0, 0, 0)
TEXT = (51, 255, 102)
MUTED = (31, 170, 68)
ACCENT = (0, 255, 102)
LINE = (0, 70, 30)
WARN = (255, 80, 110)

KEY_ROWS = (
    ("q", "w", "e", "r", "t", "y", "u", "i"),
    ("o", "p", "a", "s", "d", "f", "g", "h"),
    ("j", "k", "l", "z", "x", "c", "v", "b"),
    ("n", "m", ".", "_", "-", "@", "#", "!"),
    ("CASE", "SPC", "DEL", "123", "DONE", "ESC"),
)

SYMBOL_ROWS = (
    ("1", "2", "3", "4", "5", "6", "7", "8"),
    ("9", "0", "-", "_", ".", "@", "#", "!"),
    ("$", "%", "^", "&", "*", "(", ")", "+"),
    ("=", "/", ":", ";", "'", '"', ",", "?"),
    ("ABC", "SPC", "DEL", "DONE", "ESC"),
)


ROW_TOP = 82
ROW_STEP = 46
ROW_H = 38


def _row_at(x, y):
    if not (64 <= x < 402 and ROW_TOP <= y < ROW_TOP + 5 * ROW_STEP):
        return -1
    row = (y - ROW_TOP) // ROW_STEP
    if row < 0 or row > 4:
        return -1
    top = ROW_TOP + row * ROW_STEP
    if y >= top + ROW_H:
        return -1
    return row


def _load_json(path, fallback):
    try:
        with open(path, "r") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception as e:
        print("[settings] load failed:", path, e)
    return fallback


def _save_json(path, data):
    try:
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f)
        try:
            import os
            os.rename(tmp, path)
        except Exception:
            with open(path, "w") as f:
                json.dump(data, f)
            try:
                os.remove(tmp)
            except Exception:
                pass
        return True
    except Exception as e:
        print("[settings] save failed:", path, e)
        return False


def _clip(screen, text, max_width):
    text = str(text)
    if screen.text_width(text, 2) <= max_width:
        return text
    if max_width <= screen.text_width("..", 2):
        return ".."
    cut = len(text)
    while cut > 1:
        cut -= 1
        test = text[:cut] + ".."
        if screen.text_width(test, 2) <= max_width:
            return test
    return ".."


def _draw_header(screen, page_name):
    screen.clear(BG)
    screen.center_text("SETTINGS", 34, ACCENT, 3)
    screen.center_text(page_name, 58, MUTED, 2)
    screen.fill_rect(78, 76, 310, 2, LINE)


def _draw_adjust_row(screen, index, label, value):
    y = ROW_TOP + index * ROW_STEP
    screen.rect(64, y, 338, ROW_H, LINE, 2)
    screen.text(label, 78, y + 12, MUTED, None, 2)
    screen.text("<", 210, y + 12, ACCENT, None, 2)
    screen.center_text(_clip(screen, value, 70), y + 12, TEXT, 2, cx=300)
    screen.text(">", 374, y + 12, ACCENT, None, 2)


def _draw_value_row(screen, index, label, value, value_color=TEXT):
    y = ROW_TOP + index * ROW_STEP
    screen.rect(64, y, 338, ROW_H, LINE, 2)
    screen.text(label, 78, y + 12, MUTED, None, 2)
    max_w = 390 - (78 + screen.text_width(label, 2) + 8)
    value = _clip(screen, value, max_w)
    screen.text_right(value, 390, y + 12, value_color, None, 2)


def _draw_footer(screen):
    screen.center_text("TAP/SWIPE: CHANGE", 372, MUTED, 2)
    screen.center_text("BOOT: PAGE   HOLD: EXIT", 394, MUTED, 2)


def draw_display(screen, brightness, rotation, touch_x, touch_y):
    _draw_header(screen, "DISPLAY")
    _draw_adjust_row(screen, 0, "BRIGHTNESS", "%d%%" % brightness)
    _draw_adjust_row(screen, 1, "ROTATION", "%d%s" % (rotation, chr(176)))
    _draw_value_row(screen, 2, "TOUCH X", "ON" if touch_x else "OFF",
                    ACCENT if touch_x else MUTED)
    _draw_value_row(screen, 3, "TOUCH Y", "ON" if touch_y else "OFF",
                    ACCENT if touch_y else MUTED)
    _draw_footer(screen)
    screen.show()


def draw_network(screen, wifi_on, ssid, connected, ip, rssi, password_set=False):
    _draw_header(screen, "NETWORK")
    _draw_value_row(screen, 0, "WIFI", "ON" if wifi_on else "OFF",
                    ACCENT if wifi_on else MUTED)
    _draw_value_row(screen, 1, "SSID", ssid if ssid else "NOT SET",
                    TEXT if ssid else MUTED)
    _draw_value_row(screen, 2, "PASSWORD", "SET" if password_set else "NOT SET",
                    TEXT if password_set else MUTED)
    if connected:
        ip_text = ip if ip else "--"
        sig_text = ("%d dBm" % rssi) if rssi else "--"
        sig_color = TEXT
    else:
        ip_text = "NO LINK" if wifi_on else "OFF"
        sig_text = "--"
        sig_color = MUTED
    _draw_value_row(screen, 3, "IP", ip_text, TEXT if connected else MUTED)
    _draw_value_row(screen, 4, "SIGNAL", sig_text, sig_color)
    screen.center_text("TAP SSID/PASSWORD TO EDIT", 320, MUTED, 2)
    _draw_footer(screen)
    screen.show()


def _tail_clip(screen, text, max_width):
    text = str(text) + "_"
    if screen.text_width(text, 2) <= max_width:
        return text
    for cut in range(len(text)):
        test = ".." + text[cut:]
        if screen.text_width(test, 2) <= max_width:
            return test
    return text[-1:]


def draw_keyboard(screen, title, text, mode, shift):
    screen.clear(BG)
    screen.center_text(title, 22, ACCENT, 2)
    screen.fill_rect(64, 42, 338, 36, (4, 18, 10))
    screen.rect(64, 42, 338, 36, LINE, 2)
    screen.text(_tail_clip(screen, text, 316), 74, 53, TEXT, None, 2)

    rows = SYMBOL_ROWS if mode == "symbols" else KEY_ROWS
    x0 = 53
    total_w = 360
    gap = 5
    kh = 46
    y = 92
    rects = []
    for row in rows:
        n = len(row)
        kw = (total_w - gap * (n - 1)) // n
        x = x0
        for label in row:
            shown = label
            if mode == "letters" and len(label) == 1 and "a" <= label <= "z":
                shown = label.upper() if shift else label
            if label == "DONE":
                fill = (0, 160, 70)
                fg = (0, 16, 8)
                edge = ACCENT
            elif label == "ESC":
                fill = (45, 12, 20)
                fg = WARN
                edge = (120, 30, 45)
            elif label == "CASE" and shift:
                fill = (0, 110, 50)
                fg = (0, 16, 8)
                edge = ACCENT
            elif len(label) > 1:
                fill = (0, 50, 25)
                fg = ACCENT
                edge = (0, 90, 45)
            else:
                fill = (0, 30, 16)
                fg = TEXT
                edge = (0, 70, 30)
            screen.fill_rect(x, y, kw, kh, fill)
            screen.rect(x, y, kw, kh, edge, 2)
            screen.center_text(shown, y + (kh - 14) // 2, fg, 2, cx=x + kw // 2)
            rects.append((x, y, kw, kh, label))
            x += kw + gap
        y += kh + gap
    screen.center_text("DONE: SAVE  ESC: CANCEL", 354, MUTED, 2)
    screen.show()
    return rects


def _key_at(rects, x, y):
    for rect in rects:
        if rect[0] <= x < rect[0] + rect[2] and rect[1] <= y < rect[1] + rect[3]:
            return rect[4]
    return None


def run_keyboard(screen, touch, boot, title, text, max_len=64):
    mode = "letters"
    shift = False
    dirty = True
    rects = []
    touch_down = None
    max_d2 = 0
    release_count = 0
    boot_down = None
    tap_slop2 = 45 * 45

    while True:
        now = time.ticks_ms()
        p = touch.read()
        if p is not None:
            release_count = 0
            if touch_down is None:
                touch_down = p
                max_d2 = 0
            else:
                dx = p[0] - touch_down[0]
                dy = p[1] - touch_down[1]
                d2 = dx * dx + dy * dy
                if d2 > max_d2:
                    max_d2 = d2
        elif touch_down is not None:
            release_count += 1
            if release_count >= 2:
                if max_d2 <= tap_slop2:
                    key = _key_at(rects, touch_down[0], touch_down[1])
                    if key is not None:
                        if key == "DONE":
                            return ("save", text)
                        if key == "ESC":
                            return ("cancel", text)
                        if key == "CASE":
                            shift = not shift
                            dirty = True
                        elif key == "123":
                            mode = "symbols"
                            shift = False
                            dirty = True
                        elif key == "ABC":
                            mode = "letters"
                            dirty = True
                        elif key == "SPC":
                            if len(text) < max_len:
                                text += " "
                                dirty = True
                        elif key == "DEL":
                            if text:
                                text = text[:-1]
                                dirty = True
                        else:
                            ch = key
                            if mode == "letters" and shift and "a" <= key <= "z":
                                ch = key.upper()
                            if len(text) < max_len:
                                text += ch
                                dirty = True
                touch_down = None
                release_count = 0
                max_d2 = 0

        if boot.pressed():
            if boot_down is None:
                boot_down = now
            elif time.ticks_diff(now, boot_down) >= 1200:
                return ("exit", text)
        else:
            boot_down = None

        if dirty:
            rects = draw_keyboard(screen, title, text, mode, shift)
            dirty = False
        time.sleep_ms(30)


def set_wifi_credentials(opts, ssid, password):
    try:
        if "wifi" not in opts or not isinstance(opts["wifi"], dict):
            opts["wifi"] = {}
        opts["wifi"]["ssid"] = str(ssid)
        opts["wifi"]["password"] = str(password)
    except Exception:
        pass
    _save_json(OPTIONS_PATH, opts)
    try:
        if hw.config is not None:
            hw.config.WIFI_SSID = str(ssid)
            hw.config.WIFI_PASSWORD = str(password)
    except Exception:
        pass


def draw_bluetooth(screen, bt_on, name, status, connections):
    _draw_header(screen, "BLUETOOTH")
    _draw_value_row(screen, 0, "BLUETOOTH", "ON" if bt_on else "OFF",
                    ACCENT if bt_on else MUTED)
    _draw_value_row(screen, 1, "NAME", name if name else "ESP-OS", TEXT)
    active = bt_on and status not in ("OFF", "UNAVAILABLE", "ERROR")
    _draw_value_row(screen, 2, "STATUS", status, TEXT if active else MUTED)
    _draw_value_row(screen, 3, "DEVICES", str(int(connections)), TEXT)
    screen.center_text("TAP NAME TO EDIT", 300, MUTED, 2)
    _draw_footer(screen)
    screen.show()


def bluetooth_status(bt_on, bt):
    if not bt_on or bt is None:
        return "OFF", 0
    try:
        if getattr(bt, "ble", None) is None:
            return "UNAVAILABLE", 0
        count = int(bt.connections()) if hasattr(bt, "connections") else 0
        if bt.is_connected():
            return "CONNECTED", count
        return "ADVERTISING", count
    except Exception:
        return "ERROR", 0


def set_brightness(screen, cfg, value):
    value = max(0, min(100, int(value)))
    try:
        cfg["display"]["brightness"] = value
    except Exception:
        pass
    _save_json(CONFIG_PATH, cfg)
    try:
        if screen is not None:
            screen.brightness(value)
    except Exception as e:
        print("[settings] brightness apply failed:", e)
    return value


def set_rotation(cfg, value):
    rot = int(value) % 360
    if rot not in (0, 90, 180, 270):
        rot = 0
    try:
        cfg["display"]["rotation"] = rot
    except Exception:
        pass
    _save_json(CONFIG_PATH, cfg)
    mode = "software"
    try:
        mode = str(cfg["display"].get("rotation_mode", "software")).lower()
    except Exception:
        pass
    try:
        if os_settings is not None:
            os_settings.ROTATION_MODE = mode
    except Exception:
        pass
    try:
        disp = os_display if os_display is not None else getattr(hw, "display", None)
        if disp is not None and hasattr(disp, "set_rotation"):
            disp.set_rotation(rot)
        else:
            wanted = rot in (90, 180, 270)
            soft = (mode == "software" and wanted)
            effective = rot if (soft or mode == "driver") else 0
            if disp is not None:
                disp._rot = rot
                disp._soft_rot = soft
            for c in (os_settings, getattr(hw, "config", None)):
                if c is not None:
                    c.DISPLAY_ROTATION = rot
                    c.EFFECTIVE_ROTATION = effective
    except Exception as e:
        print("[settings] rotation apply failed:", e)
    # Keep all config references in sync.
    try:
        eff = int(getattr(os_settings, "EFFECTIVE_ROTATION", rot))
        for c in (os_settings, getattr(hw, "config", None)):
            if c is not None:
                c.DISPLAY_ROTATION = rot
                c.EFFECTIVE_ROTATION = eff
    except Exception:
        pass
    return rot


def set_touch_flags(cfg, touch_x, touch_y):
    try:
        cfg["touch"]["invert_x"] = bool(touch_x)
        cfg["touch"]["invert_y"] = bool(touch_y)
    except Exception:
        pass
    _save_json(CONFIG_PATH, cfg)
    try:
        if hw.config is not None:
            hw.config.TOUCH_INVERT_X = bool(touch_x)
            hw.config.TOUCH_INVERT_Y = bool(touch_y)
    except Exception:
        pass


def set_wifi_enabled(opts, enabled):
    try:
        if "wifi" not in opts or not isinstance(opts["wifi"], dict):
            opts["wifi"] = {}
        opts["wifi"]["enabled"] = bool(enabled)
    except Exception:
        pass
    _save_json(OPTIONS_PATH, opts)
    try:
        if hw.config is not None:
            hw.config.WIFI_ENABLED = bool(enabled)
    except Exception:
        pass


def set_bluetooth_enabled(opts, enabled):
    try:
        if "bluetooth" not in opts or not isinstance(opts["bluetooth"], dict):
            opts["bluetooth"] = {}
        opts["bluetooth"]["enabled"] = bool(enabled)
    except Exception:
        pass
    _save_json(OPTIONS_PATH, opts)
    try:
        if hw.config is not None:
            hw.config.BLUETOOTH_ENABLED = bool(enabled)
    except Exception:
        pass


def set_bluetooth_name(opts, name):
    name = str(name).strip() if name else "ESP-OS"
    if not name:
        name = "ESP-OS"
    try:
        if "bluetooth" not in opts or not isinstance(opts["bluetooth"], dict):
            opts["bluetooth"] = {}
        opts["bluetooth"]["name"] = name
    except Exception:
        pass
    _save_json(OPTIONS_PATH, opts)
    try:
        if hw.config is not None:
            hw.config.BLUETOOTH_NAME = name
    except Exception:
        pass


def main():
    cfg = _load_json(CONFIG_PATH, {})
    opts = _load_json(OPTIONS_PATH, {})

    try:
        brightness = max(0, min(100, int(cfg["display"]["brightness"])))
    except Exception:
        brightness = 100
    try:
        rotation = int(cfg["display"]["rotation"]) % 360
        if rotation not in (0, 90, 180, 270):
            rotation = 0
    except Exception:
        rotation = 0
    try:
        touch_x = bool(cfg["touch"]["invert_x"])
    except Exception:
        touch_x = False
    try:
        touch_y = bool(cfg["touch"]["invert_y"])
    except Exception:
        touch_y = False
    wifi_on = False
    ssid = ""
    password = ""
    try:
        wifi_section = opts.get("wifi") or {}
        wifi_on = bool(wifi_section.get("enabled", False))
        ssid = str(wifi_section.get("ssid", ""))
        password = str(wifi_section.get("password", ""))
    except Exception:
        wifi_on = False
        ssid = ""
        password = ""
    bt_on = False
    bt_name = "ESP-OS"
    try:
        bt_section = opts.get("bluetooth") or {}
        bt_on = bool(bt_section.get("enabled", False))
        bt_name = str(bt_section.get("name", "ESP-OS")) or "ESP-OS"
    except Exception:
        bt_on = False
        bt_name = "ESP-OS"

    screen = hw.Screen(auto_refresh=False)
    touch = hw.TouchPad()
    boot = hw.Button()
    wifi = hw.WiFi() if wifi_on else None
    bt = None
    if bt_on:
        try:
            bt = hw.Bluetooth(bt_name)
        except Exception as e:
            print("[settings] bluetooth init failed:", e)
            bt = None

    page = 0
    dirty = True
    touch_down = None
    touch_last = None
    max_dx = 0
    max_dy = 0
    max_d2 = 0
    release_count = 0
    boot_down = None
    TAP_SLOP2 = 45 * 45
    SWIPE_DIST = 60

    while True:
        now = time.ticks_ms()

        # Read touch. Wait for two empty reads in a row so a short I2C
        # dropout does not split one gesture into two.
        p = touch.read()
        if p is not None:
            release_count = 0
            if touch_down is None:
                touch_down = p
                touch_last = p
                max_dx = 0
                max_dy = 0
                max_d2 = 0
            elif touch_down is not None:
                touch_last = p
                dx = p[0] - touch_down[0]
                dy = p[1] - touch_down[1]
                d2 = dx * dx + dy * dy
                if d2 > max_d2:
                    max_d2 = d2
                    max_dx = dx
                    max_dy = dy
        elif touch_down is not None:
            release_count += 1
            if release_count >= 2:
                tx = touch_down[0]
                ty = touch_down[1]
                row = _row_at(tx, ty)
                direction = 0
                is_tap = max_d2 <= TAP_SLOP2
                if row >= 0:
                    if is_tap:
                        if tx < 233:
                            direction = -1
                        else:
                            direction = 1
                    elif abs(max_dx) >= SWIPE_DIST and abs(max_dx) > abs(max_dy):
                        direction = 1 if max_dx > 0 else -1
                if row >= 0 and direction != 0:
                    if page == 0:
                        if row == 0:
                            brightness += 10 * direction
                            brightness = set_brightness(screen, cfg, brightness)
                            dirty = True
                        elif row == 1:
                            steps = (0, 90, 180, 270)
                            try:
                                idx = steps.index(rotation)
                            except ValueError:
                                idx = 0
                            idx = (idx + direction) % 4
                            rotation = set_rotation(cfg, steps[idx])
                            dirty = True
                        elif row == 2:
                            touch_x = not touch_x
                            set_touch_flags(cfg, touch_x, touch_y)
                            dirty = True
                        elif row == 3:
                            touch_y = not touch_y
                            set_touch_flags(cfg, touch_x, touch_y)
                            dirty = True
                    elif page == 1:
                        if row == 0:
                            wifi_on = not wifi_on
                            set_wifi_enabled(opts, wifi_on)
                            if wifi_on:
                                if wifi is None:
                                    wifi = hw.WiFi()
                                try:
                                    wifi.connect()
                                except Exception as e:
                                    print("[settings] wifi connect failed:", e)
                            else:
                                if wifi is not None:
                                    try:
                                        wifi.disconnect()
                                    except Exception:
                                        pass
                                    try:
                                        if wifi.sta is not None:
                                            wifi.sta.active(False)
                                    except Exception:
                                        pass
                                wifi = None
                            dirty = True
                        elif is_tap and row == 1:
                            result = run_keyboard(screen, touch, boot,
                                                  "EDIT SSID", ssid, 32)
                            if result[0] == "exit":
                                print("[settings] exiting to app list")
                                return
                            if result[0] == "save":
                                ssid = result[1]
                                set_wifi_credentials(opts, ssid, password)
                            dirty = True
                        elif is_tap and row == 2:
                            result = run_keyboard(screen, touch, boot,
                                                  "EDIT PASSWORD", password, 64)
                            if result[0] == "exit":
                                print("[settings] exiting to app list")
                                return
                            if result[0] == "save":
                                password = result[1]
                                set_wifi_credentials(opts, ssid, password)
                            dirty = True
                    else:
                        if row == 0:
                            bt_on = not bt_on
                            set_bluetooth_enabled(opts, bt_on)
                            if bt_on:
                                try:
                                    bt = hw.Bluetooth(bt_name)
                                except Exception as e:
                                    print("[settings] bluetooth start failed:", e)
                                    bt = None
                            else:
                                if bt is not None:
                                    try:
                                        bt.close()
                                    except Exception:
                                        pass
                                bt = None
                            dirty = True
                        elif is_tap and row == 1:
                            result = run_keyboard(screen, touch, boot,
                                                  "EDIT BT NAME", bt_name, 16)
                            if result[0] == "exit":
                                print("[settings] exiting to app list")
                                return
                            if result[0] == "save":
                                bt_name = result[1].strip() or "ESP-OS"
                                set_bluetooth_name(opts, bt_name)
                                if bt_on:
                                    if bt is not None:
                                        try:
                                            bt.close()
                                        except Exception:
                                            pass
                                    try:
                                        bt = hw.Bluetooth(bt_name)
                                    except Exception as e:
                                        print("[settings] bluetooth restart failed:", e)
                                        bt = None
                            dirty = True
                touch_down = None
                touch_last = None
                max_dx = 0
                max_dy = 0
                max_d2 = 0
                release_count = 0

        # BOOT: press switches page; hold exits to the app list.
        if boot.pressed():
            if boot_down is None:
                boot_down = now
            elif time.ticks_diff(now, boot_down) >= 1200:
                print("[settings] exiting to app list")
                return
        else:
            if boot_down is not None:
                held = time.ticks_diff(now, boot_down)
                boot_down = None
                if held >= 40:
                    page = (page + 1) % 3
                    dirty = True

        if dirty:
            if page == 0:
                draw_display(screen, brightness, rotation, touch_x, touch_y)
            elif page == 1:
                connected = False
                ip = ""
                rssi = 0
                if wifi_on and wifi is not None:
                    try:
                        connected = wifi.is_connected()
                        if connected:
                            ip = wifi.ip()
                            rssi = wifi.rssi()
                    except Exception:
                        connected = False
                draw_network(screen, wifi_on, ssid, connected, ip, rssi,
                             bool(password))
            else:
                status, count = bluetooth_status(bt_on, bt)
                draw_bluetooth(screen, bt_on, bt_name, status, count)
            dirty = False

        time.sleep_ms(30)


if __name__ == "__main__":
    main()
