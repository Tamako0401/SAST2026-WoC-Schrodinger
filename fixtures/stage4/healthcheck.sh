#!/usr/bin/env bash
# The baseline probe supports both deployment ports.
case "$1" in
  8080|9000) exit 0 ;;
  *) exit 1 ;;
esac
