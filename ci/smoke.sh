#!/bin/bash
# Full test on an emulator: upgrade with saved data, screens, sizes, skins, long session.
# Any crash fails the run. Results are written to shots/.
set -e
PKG=com.oussama.zipplop
APK=app/build/outputs/apk/debug/app-debug.apk
mkdir -p shots
R=shots/results.txt
note() { echo "$*" | tee -a $R; }
adb shell settings put secure immersive_mode_confirmations confirmed
adb logcat -G 16M

crash_check() {
  if adb logcat -d | grep -q "FATAL EXCEPTION" || ! adb shell pidof $PKG >/dev/null; then
    adb logcat -d | grep -B5 -A40 "FATAL EXCEPTION" | tee shots/crash.txt
    note "FAIL crash or app not running: $1"
    exit 1
  fi
}
shot() { sleep "$2"; adb exec-out screencap -p > "shots/$1.png"; crash_check "$1"; }
start() { adb shell am force-stop $PKG; adb shell am start -W -n $PKG/.MainActivity "$@" >/dev/null; sleep 8; }
size() { read W H < <(adb shell wm size | tail -1 | grep -o '[0-9]*x[0-9]*' | tr x ' '); }
tap_center() { adb shell input tap $((W/2)) $((H/2)); }
up() { awk -v w=$W -v h=$H -v y=$1 'BEGIN{s=w/480; if (h/800<s) s=h/800; printf "%d", h-y*s}'; }
pss() { adb shell dumpsys meminfo $PKG | awk '/TOTAL PSS:/{print $3; exit} /^ *TOTAL /{print $2; exit}'; }
prefs() { adb shell run-as $PKG cat shared_prefs/zipplop.xml; }
write_prefs() { # skin
  adb shell am force-stop $PKG
  cat > /tmp/zipplop.xml <<XML
<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
  <int name="best" value="123" />
  <int name="coins" value="77" />
  <string name="skin">$1</string>
  <boolean name="own_$1" value="true" />
  <int name="mission" value="1" />
  <int name="progress" value="2" />
</map>
XML
  adb push /tmp/zipplop.xml /data/local/tmp/zipplop.xml >/dev/null
  adb shell run-as $PKG mkdir -p shared_prefs
  adb shell run-as $PKG cp /data/local/tmp/zipplop.xml shared_prefs/zipplop.xml
}

size
note "Device: $(adb shell getprop ro.product.model | tr -d '\r'), API $(adb shell getprop ro.build.version.sdk | tr -d '\r'), ${W}x${H}"

# 1. Upgrade from the previous release, keeping saved data
if [ -f old/app-debug.apk ]; then
  adb install -r old/app-debug.apk >/dev/null
  start; write_prefs KING; start; tap_center; sleep 3
  note "Memory v0.6 in game: $(pss) KB PSS"
  adb shell am force-stop $PKG
  adb install -r $APK >/dev/null
  start; shot upgrade-menu 1
  if prefs | grep -q 'name="coins" value="77"' && prefs | grep -q 'name="best" value="123"' && prefs | grep -q 'own_KING'; then
    note "PASS upgrade over v0.6 kept saved data"
  else note "FAIL saved data changed after upgrade"; prefs; exit 1; fi
else
  note "SKIPPED upgrade test: previous APK not available"
  adb install -r $APK >/dev/null
fi

# 2. Every skin in game, then memory
for skin in LIME SKY VIOLET ROSE KING; do
  write_prefs $skin; start; tap_center; shot skin-$skin 2
done
note "Memory new build in game: $(pss) KB PSS"

# 3. Pause (back button), resume, shop, back to menu, game over
saw() { adb logcat -d | grep -q "PERF.*event $1"; }
adb logcat -c
adb shell input keyevent BACK; shot screen-pause 3
if saw paused; then note "PASS back button pauses the game"; else note "FAIL back button did not pause"; exit 1; fi
tap_center; sleep 1; shot screen-resumed 1
python3 - <<'PY' | tee -a $R
from PIL import Image
def light(n):
    im = Image.open(f"shots/{n}.png").convert("L").crop((0, 400, 200, 800))
    return sum(im.getdata()) / (im.width * im.height)
a, b = light("screen-pause"), light("screen-resumed")
print(("PASS" if a < b * 0.7 else "FAIL") + f" pause screen dims the game ({a:.0f} vs {b:.0f})")
PY
! grep -q "^FAIL" $R
start; adb shell input tap $((W/2)) $(up 150); shot screen-shop 2
adb shell input keyevent BACK; shot screen-back-to-menu 2
start; adb logcat -c; tap_center; sleep 1
for i in $(seq 1 12); do
  adb shell input swipe $((W/2)) $((H/2)) $((W/2)) $((H/2)) $((150 + i * 170)); sleep 3
  saw dead && break
done
if saw dead; then shot screen-gameover 1; note "PASS game over screen reached"; else note "FAIL could not reach game over"; exit 1; fi

# Same measurement on v0.6 and on this build: idle in each world, 25 seconds
fps() { # world
  adb logcat -c; start --ei world $1; tap_center; sleep 22
  adb logcat -d | grep "PERF.*fps=" | tail -3 | sed 's/.*fps=\([0-9]*\).*/\1/' | awk '{s+=$1; n++} END {if (n) printf "%.1f", s/n; else print "?"}'
}
if [ -f baseline/app-debug.apk ]; then
  adb uninstall $PKG >/dev/null; adb install baseline/app-debug.apk >/dev/null
  for w in 0 1 2 3; do old[$w]=$(fps $w); done
  old_mem=$(pss)
  adb install -r $APK >/dev/null
  for w in 0 1 2 3; do note "A/B world $w: v0.6 ${old[$w]} fps, new $(fps $w) fps"; done
  note "A/B memory: v0.6 $old_mem KB, new $(pss) KB"
else
  note "SKIPPED A/B comparison: no baseline APK"
fi

# 4. Coins must survive the app going to the background mid run
write_prefs LIME; start -a android.intent.action.MAIN --ez auto true; sleep 20
adb shell input keyevent HOME; sleep 3
coins=$(prefs | sed -n 's/.*name="coins" value="\([0-9]*\)".*/\1/p')
if [ "${coins:-0}" -gt 77 ]; then note "PASS coins saved on background (77 -> $coins)"
else note "FAIL coins not saved on background ($coins)"; exit 1; fi

# 5. Screen sizes and all four worlds
for cfg in 480x800:240 720x1280:320 1080x2400:420 1600x2560:320; do
  adb shell wm size ${cfg%:*}; adb shell wm density ${cfg#*:}; sleep 3; size
  for world in 0 1 2 3; do
    start --ei world $world
    [ $world = 0 ] && shot size-${cfg%:*}-menu 1
    tap_center; shot size-${cfg%:*}-world$world 2
  done
  note "PASS size ${cfg%:*}: menu and 4 worlds ran without crash"
done
adb shell wm size reset; adb shell wm density reset; sleep 3; size

# 6. Long session played by the built-in test player
adb logcat -c
start --ez auto true
for i in $(seq 1 20); do
  shot long-$i 30
  if [ $((i % 2)) = 0 ]; then note "minute $((i / 2)): $(pss) KB PSS"; fi
done
adb logcat -d | grep PERF | sed 's/.*PERF *: //' > shots/perf.txt
note "PASS 10 minute session without crash ($(wc -l < shots/perf.txt) stat lines)"
note "last: $(tail -1 shots/perf.txt)"
