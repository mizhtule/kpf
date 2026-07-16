import os
import signal
import sys
import time

mode = os.environ.get("FAKE_KUBECTL_MODE", "listen")

if mode == "ignore-sigterm":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)

args_path = os.environ.get("FAKE_KUBECTL_ARGS_FILE")
if args_path:
    with open(args_path, "w") as f:
        f.write("\n".join(sys.argv[1:]))

if mode == "fail":
    sys.exit(1)

time.sleep(float(os.environ.get("FAKE_KUBECTL_STARTUP_DELAY", "0.15")))
print("Forwarding from 127.0.0.1:5432 -> 5432", flush=True)
while True:
    time.sleep(0.05)
