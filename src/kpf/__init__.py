import sys

from kpf.cli import run
from kpf.kubectl_launcher import KubectlLauncher


def main() -> None:
    sys.exit(run(sys.argv[1:], launcher=KubectlLauncher()))
