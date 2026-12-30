#!/bin/bash
# Installs the game on an emulator, plays a little, takes screenshots, fails on any crash
set -e
PKG=com.oussama.zipplop
mkdir -p shots
adb shell settings put secure immersive_mode_confirmations confirmed
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb logcat -c

check() {
  if ! adb shell pidof $PKG >/dev/null || adb logcat -d | grep -q "FATAL EXCEPTION"; then
    adb logcat -d | grep -A40 "FATAL EXCEPTION" | tee shots/crash.txt
    exit 1
  fi
}
shot() { sleep "$2"; adb exec-out screencap -p > "shots/$1.png"; check; }

read W H < <(adb shell wm size | tail -1 | grep -o '[0-9]*x[0-9]*' | tr x ' ')
launch() { adb shell am force-stop $PKG; adb shell am start -W -n $PKG/.MainActivity; sleep 12; }
# y coordinate (from the top) of a point given in game units from the bottom
up() { awk -v w=$W -v h=$H -v y=$1 'BEGIN{s=w/480; if (h/800<s) s=h/800; printf "%d", h-y*s}'; }

launch
shot 1-menu 1
adb shell input tap $((W/2)) $(up 150)
shot 2-shop 2
launch
adb shell input tap $((W/2)) $((H/2))
shot 3-playing 2
adb shell input swipe $((W/2)) $((H/2)) $((W/2)) $((H/2)) 2500 &
shot 4-charging 1
wait
shot 5-after-jump 3

# Play many random jumps (and retries) to catch crashes
for i in $(seq 1 60); do
  adb shell input swipe $((W/2)) $((H/2)) $((W/2)) $((H/2)) $((200 + RANDOM % 500))
  sleep 1
  check
  [ $((i % 12)) -eq 0 ] && shot "6-random-$i" 0
done
# Every world on several screen shapes: 16:9, 20:9, 22:9 and a 16:10 tablet
for size in 1080x1920 1080x2400 1080x2640 1600x2560; do
  adb shell wm size $size
  sleep 3
  read W H < <(echo $size | tr x ' ')
  for world in 0 1 2 3; do
    adb shell am force-stop $PKG
    adb shell am start -W -n $PKG/.MainActivity --ei world $world; sleep 10
    adb shell input tap $((W/2)) $((H/2))
    shot "7-$size-world-$world" 3
  done
  adb shell dumpsys meminfo $PKG | grep -E "TOTAL|Graphics|GL mtrack" > "shots/memory-$size.txt" || true
done

# Tour all worlds twice: cross-fades, loading and unloading
adb shell wm size reset
adb shell am force-stop $PKG
adb shell am start -W -n $PKG/.MainActivity --ei tour 5; sleep 3
read W H < <(adb shell wm size | tail -1 | grep -o '[0-9]*x[0-9]*' | tr x ' ')
adb shell input tap $((W/2)) $((H/2))
for i in $(seq -w 1 20); do shot "8-tour-$i" 1; done

# Every mascot state, rendered by the game itself over each world, then a short video of real play
for world in 0 1 2 3; do
  adb shell am force-stop $PKG
  adb shell am start -W -n $PKG/.MainActivity --ei world $world --ei showcase 1; sleep 10
  shot "9-mascot-$world-a" 1
  shot "9-mascot-$world-b" 1
done
adb shell am force-stop $PKG
adb shell am start -W -n $PKG/.MainActivity; sleep 10
read W H < <(adb shell wm size | tail -1 | grep -o '[0-9]*x[0-9]*' | tr x ' ')
adb shell input tap $((W/2)) $((H/2))
adb shell screenrecord --size 720x1560 --time-limit 25 /sdcard/play.mp4 &
for ms in 150 300 450 600 350 250 500 400; do
  sleep 1
  adb shell input swipe $((W/2)) $((H/2)) $((W/2)) $((H/2)) $ms
  adb shell input tap $((W/2)) $((H/2))
  check
done
wait
adb pull /sdcard/play.mp4 shots/play.mp4 || true

# A long jump session with the world fading in and out keeps running
adb shell wm size reset
adb shell am force-stop $PKG
adb shell am start -W -n $PKG/.MainActivity --ei world 3; sleep 10
read W H < <(adb shell wm size | tail -1 | grep -o '[0-9]*x[0-9]*' | tr x ' ')
for i in $(seq 1 15); do
  adb shell input swipe $((W/2)) $((H/2)) $((W/2)) $((H/2)) $((200 + RANDOM % 500))
  sleep 1
  check
done
true
