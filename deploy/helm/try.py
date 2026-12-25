"""Tries the chart in a cluster of its own: `python3 try.py`.

Simulated stations charge cars while everything is replaced by an upgrade, and then one gateway is
killed. In the end every session and every reading has to be what the stations know themselves.
Needs kind, helm, kubectl, Docker, uv, the images of the server and the website with the tag
`try`, and the ports 8490 to 8492. Afterwards the cluster is gone again.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from drill import API, EMAIL, PASSWORD, STATIONS, ask, organisation, wait_for

HERE = Path(__file__).parent
CLUSTER = "chargeweave-try"
IMAGES = [f"ghcr.io/abdullahrather/chargeweave-{name}:try" for name in ("server", "web")]
SECONDS = 100


def run(*command: str) -> str:
    done = subprocess.run(command, cwd=HERE, check=True, stdout=subprocess.PIPE, text=True)
    return done.stdout


def kubectl(*arguments: str) -> str:
    return run("kubectl", "--context", f"kind-{CLUSTER}", *arguments)


def helm(*settings: str) -> None:
    chosen = {
        "images.tag": "try",
        "domain": "localhost",
        "settings.SMTP_HOST": "mailpit",
        "api.service.type": "NodePort",
        "api.service.nodePort": "30490",
        "gateway.service.type": "NodePort",
        "gateway.service.nodePort": "30491",
    }
    each = [f"--set-string={name}={value}" for name, value in chosen.items()]
    command = ["helm", "upgrade", "--install", "cw", "chargeweave", "--wait", "--timeout", "4m"]
    run(*command, "--kube-context", f"kind-{CLUSTER}", *each, *settings)


def pods(component: str) -> set[str]:
    chosen = f"app.kubernetes.io/component={component}"
    found = json.loads(kubectl("get", "pods", "-l", chosen, "-o", "json"))["items"]
    return {pod["metadata"]["name"] for pod in found if "deletionTimestamp" not in pod["metadata"]}


def say(what: str) -> None:
    print(f"{time.strftime('%T')} {what}", flush=True)


def attempt() -> None:
    kubectl("apply", "-f", "around.yaml")
    kubectl("wait", "--for=condition=Ready", "pod/postgres", "pod/mailpit", "--timeout=2m")
    say("installing")
    helm()
    wait_for("the API", lambda: ask(API, "/healthz"))
    organisation_id = organisation()

    say("stations connect and cars charge")
    began = time.monotonic()
    city = subprocess.Popen(
        ["uv", "run", "chargeweave-simulator", "city", organisation_id, "--check"]
        + ["--seconds", str(SECONDS), "--api", f"http://{API}", "--gateway", f"ws://{STATIONS}"]
        + ["--meter", "5"],
        cwd=HERE.parents[1] / "simulator",
        env={**os.environ, "CHARGEWEAVE_EMAIL": EMAIL, "CHARGEWEAVE_PASSWORD": PASSWORD},
    )
    try:
        time.sleep(25)
        before = pods("gateway")
        say("everything is replaced")
        helm("--set-string=settings.AI_QUESTIONS_A_DAY=100")
        after = pods("gateway")
        assert not before & after, "The gateways weren't replaced"
        say(f"done, {time.monotonic() - began:.0f} seconds after the stations began")
        time.sleep(5)
        one = min(after)
        kubectl("delete", "pod", one, "--grace-period=0", "--force")
        say(f"{one} was killed")
        assert city.poll() is None, "The stations were done too early"
        if city.wait(timeout=SECONDS + 120):
            sys.exit("The server doesn't know what the stations know")
    finally:
        city.kill()
    assert len(pods("gateway")) == 2
    say("The server knows every session and reading that the stations know.")


def main() -> None:
    run("kind", "create", "cluster", "--name", CLUSTER, "--config", "cluster.yaml")
    try:
        run("kind", "load", "docker-image", "--name", CLUSTER, *IMAGES)
        attempt()
    except BaseException:
        print(kubectl("get", "pods", "-o", "wide"))
        print(kubectl("logs", "-l", "app.kubernetes.io/name=chargeweave", "--tail=15", "--prefix"))
        raise
    finally:
        run("kind", "delete", "cluster", "--name", CLUSTER)


if __name__ == "__main__":
    main()
