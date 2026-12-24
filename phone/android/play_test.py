"""Play one practice game in the installed app, by tapping what is on the screen. Needs a running phone or emulator."""
import re
import subprocess
import sys
import time


def adb(*a):
    return subprocess.run(["adb", *a], capture_output=True, timeout=60).stdout


def screen():
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
    return adb("shell", "cat", "/sdcard/ui.xml").decode("utf-8", "replace")


def shot(name):
    with open(name + ".png", "wb") as f:
        f.write(adb("exec-out", "screencap", "-p"))


def find(ui, text):
    for m in re.finditer(r"<node[^>]*>", ui):
        t = re.search(r' text="([^"]*)"', m.group()), re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', m.group())
        if t[0] and t[1] and t[0].group(1).strip() == text:
            x1, y1, x2, y2 = map(int, t[1].groups())
            if x2 > x1 and y2 > y1:
                return (x1 + x2) // 2, (y1 + y2) // 2


def left():
    """The app is no longer on the screen. A crash of the app is a failure; if Android itself closed or covered it, open it again."""
    crash = adb("logcat", "-d", "-b", "crash").decode("utf-8", "replace")
    why = adb("logcat", "-d", "-s", "ActivityManager", "ActivityTaskManager", "lowmemorykiller", "chromium").decode("utf-8", "replace")
    print("The app left the screen.", "\n".join([l for l in why.splitlines() if "aichess" in l or "ANR" in l][-12:]), flush=True)
    if "org.aichess.game" in crash:
        sys.exit("The app crashed:\n" + crash[-3000:])
    opened.append(1)
    if len(opened) > 3:
        sys.exit("The app left the screen three times")
    adb("shell", "am", "start", "-W", "-n", "org.aichess.game/.MainActivity")
    time.sleep(8)


opened = []


def tap(*texts, seconds=60):
    """Tap the first of these texts that shows up, and say which it was. Scrolls a little when it is not in view."""
    end, turn, away = time.time() + seconds, 0, 0
    while time.time() < end:
        ui = screen()
        busy = find(ui, "Wait")  # the emulated phone itself is slow, not the game
        if busy:
            adb("shell", "input", "tap", str(busy[0]), str(busy[1]))
            adb("shell", "cmd", "statusbar", "collapse")
            time.sleep(5)
            continue
        if "<node" in ui and "org.aichess.game" not in ui:
            away += 1
            if away > 2:
                left()
                away = 0
            continue
        away = 0
        bar = find(ui, "Moves")  # what lies under the bar at the bottom cannot be tapped
        for t in texts:
            p = find(ui, t)
            if p and not (bar and p[1] > bar[1] - 90) and p[1] < 2200:  # 2400 high, with Android's own buttons at the bottom
                if t not in ("You win!", "Stalemate"):
                    adb("shell", "input", "tap", str(p[0]), str(p[1]))
                print("tapped" if t not in ("You win!", "Stalemate") else "reached", t, flush=True)
                return t
        turn += 1
        if turn % 2 == 0 and "org.aichess.game" in ui:  # look further down first, then go back up
            adb("shell", "input", "swipe", "500", "1300", "500", "800" if turn % 16 < 9 else "1900", "200")
    shot("stuck")
    print(adb("logcat", "-d", "-s", "AIchess").decode("utf-8", "replace")[-3000:])
    sys.exit("Not found on the screen: " + ", ".join(texts))


# The slow emulator's own home screen may freeze and cover the game with a dialog. If the game itself freezes or crashes, the taps below still fail.
adb("shell", "settings", "put", "global", "hide_error_dialogs", "1")
adb("shell", "am", "start", "-W", "-n", "org.aichess.game/.MainActivity")
tap("Try it without AI", seconds=240)
time.sleep(2)
shot("start")
for _ in range(8):  # a tap can get lost while the page still scrolls: then tap again
    if tap("Simple rules I can read", "Try it without AI", "Start game") == "Simple rules I can read":
        break
    time.sleep(3)
else:
    shot("stuck")
    sys.exit("The game did not start")
shot("question")
tap("Send answer")
last = ""
for _ in range(60):
    # after choosing an option the answer must be sent: a tap can get lost while the page still moves
    answer = ["Send answer", "Simple rules I can read"] if last == "Simple rules I can read" else ["Simple rules I can read", "Send answer"]
    last = tap("You win!", "Stalemate", "Go for checkmate", "Run it", "Clear, go on", *answer)
    if last in ("You win!", "Stalemate"):
        time.sleep(1)
        shot("end")
        adb("shell", "input", "keyevent", "4")  # Android's own Back button leads to the page before the game
        tap("Continue last game")
        # Pyodide tries this harmless line to find out where it runs. That it is refused shows that the locked page works.
        log = "\n".join(l for l in adb("logcat", "-d", "-s", "AIchess").decode("utf-8", "replace").splitlines() if "load the script 'data:text/javascript,'" not in l)
        print(log[-1500:])
        sys.exit("The page reported an error" if " ERROR " in log else 0)
    time.sleep(1)
shot("stuck")
sys.exit("The game did not end")
