#!/usr/bin/env bash
echo "spawning background sleeper"
sleep 30 &
wait
