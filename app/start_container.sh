#!/bin/bash
# Start (or start afresh) Qualcomm's IMSDK 2.1 Python container for this project. On the board: app/start_container.sh
# Plug the USB camera in first: a camera plugged in later needs a new start.
set -eu
NAME=qimsdk-train; IMAGE=${IMAGE:-artifacts.codelinaro.org/iot-solutions-microservices/qimsdk-python@sha256:92fe270aeda45040d20d500a299d0b24114beadd824bd4873cd7bb724a799f4e}; HERE=$(cd "$(dirname "$0")/.." && pwd); CAMS=()
for d in /sys/class/video4linux/video*; do                      # USB cameras only: not the camera stack's own nodes, nor the codecs (Qualcomm's device file passes those)
  case "$(cat "$d/name" 2>/dev/null)" in cam-req-mgr|cam_sync|"") continue ;; esac
  n=/dev/$(basename "$d"); case "$n" in /dev/video32|/dev/video33) continue ;; esac
  echo "camera node: $n ($(cat "$d/name"))"; CAMS+=(--device "$n")
done
docker rm -f $NAME >/dev/null 2>&1 || true
docker run -d -t --net host -e PYTHONDONTWRITEBYTECODE=1 --env-file /etc/docker/env/qimsdk.env -v "$HERE":/home/qimsdk/train -w /home/qimsdk/train --device qualcomm.com/device=qimsdk ${CAMS[@]+"${CAMS[@]}"} -h $NAME --name $NAME $IMAGE >/dev/null
echo "started $NAME"
