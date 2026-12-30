"""Run agents on the chosen tasks with NeMo Gym's own agent, tools and verifiers.

  uv run python run.py --set pilot --agents haiku-5.5 qwen

Start the gateway first. Rollouts go to ../data/rollouts/<set>/<env>__<agent>.jsonl, or to
../data/local for `local`, your own model. If some fail, run the same command again: finished
model calls come from the gateway's cache.

Gym normally starts each server as its own process through /bin/bash. Here they all run in
this process, each on its own local port, so the same script works on Windows.
"""

import gym_windows  # noqa: F401, I001

import argparse
import asyncio
import json
import os
import socket
import sys
from pathlib import Path

import aiohttp
import uvicorn
from nemo_gym.config_types import BaseServerConfig
from nemo_gym.global_config import NEMO_GYM_CONFIG_DICT_ENV_VAR_NAME, NEMO_GYM_CONFIG_PATH_ENV_VAR_NAME
from nemo_gym.server_utils import ServerClient, get_global_config_dict
from omegaconf import OmegaConf
from resources_servers.math_advanced_calculations.app import MultiVerseMathHardResourcesServer
from resources_servers.workplace_assistant.app import WorkbenchResourcesServer
from responses_api_agents.simple_agent.app import SimpleAgent
from responses_api_models.inference_provider.app import InferenceProvider

from final_state import final_state

HERE = Path(__file__).parent
ENVS = {"workplace_assistant": WorkbenchResourcesServer, "math_advanced_calculations": MultiVerseMathHardResourcesServer}
# Turns per run. Gym's own settings are 6 and unlimited: 6 cuts off tasks with several changes.
MAX_STEPS = {"workplace_assistant": 20, "math_advanced_calculations": 40}


def server_name(agent: str, env: str = "") -> str:
    return f"{env or 'model'}__{agent}".replace(".", "_").replace("-", "_")


def build_config(envs: list[str], agents: list[str], gateway: str, run: str, sample: int) -> tuple[dict, list]:
    """Gym's config, and the servers to start as (class, name)."""
    sockets = [socket.socket() for _ in range(len(envs) + len(agents) * (1 + len(envs)))]
    for s in sockets:
        s.bind(("127.0.0.1", 0))
    ports = [s.getsockname()[1] for s in sockets]
    for s in sockets:
        s.close()

    def entry(**extra):
        return {"entrypoint": "app.py", "host": "127.0.0.1", "port": ports.pop(), **extra}

    config, servers = {"head_server": {"host": "127.0.0.1", "port": 0}, "dry_run": False}, []
    for env in envs:
        config[env] = {"resources_servers": {env: entry(domain="agent")}}
        servers.append((ENVS[env], env))
    for agent in agents:
        config[server_name(agent)] = {"responses_api_models": {"inference_provider": entry(
            base_url=f"{gateway}/r/{run}/{sample}/v1", api_key="unused", model=agent)}}
        servers.append((InferenceProvider, server_name(agent)))
        for env in envs:
            config[server_name(agent, env)] = {"responses_api_agents": {"simple_agent": entry(
                max_steps=MAX_STEPS[env],
                resources_server={"type": "resources_servers", "name": env},
                model_server={"type": "responses_api_models", "name": server_name(agent)})}}
            servers.append((SimpleAgent, server_name(agent, env)))
    return config, servers


async def start(servers: list) -> list:
    """The parts of Gym's `run_webserver` that matter here, without a process per server."""
    config, running = get_global_config_dict(), []
    for cls, name in servers:
        os.environ[NEMO_GYM_CONFIG_PATH_ENV_VAR_NAME] = name
        client = ServerClient(head_server_config=BaseServerConfig(host="127.0.0.1", port=0), global_config_dict=config)
        server = cls(config=cls.load_config_from_global_config(), server_client=client)
        app = server.setup_webserver()
        server.setup_exception_middleware(app)
        web = uvicorn.Server(uvicorn.Config(app, host=server.config.host, port=server.config.port,
                                            log_level="error", timeout_keep_alive=30, timeout_graceful_shutdown=1))
        running.append((web, asyncio.create_task(web.serve())))
    while not all(web.started for web, _ in running):
        for _, task in running:
            if task.done():
                task.result()
                raise RuntimeError("a Gym server stopped while starting")
        await asyncio.sleep(0.05)
    return running


async def last_error(session, gateway: str, run: str, agent: str) -> str | None:
    """The real reason a model call failed. Gym only passes on "Internal Server Error"."""
    try:
        async with session.get(f"{gateway}/last_error/{run}/{agent}") as reply:
            return (await reply.json())["error"] if reply.status == 200 else None
    except (aiohttp.ClientError, ValueError):
        return None


def default_folder(agent: str) -> Path:
    """Somebody's own model stays out of the project's runs, or it would change every sample."""
    return HERE.parent / "data" / ("local" if agent == "local" else "rollouts")


async def gateway_is_up(gateway: str) -> bool:
    try:
        async with aiohttp.ClientSession() as session, session.get(f"{gateway}/health"):
            return True
    except aiohttp.ClientError:
        return False


async def collect(args) -> int:
    if not await gateway_is_up(args.gateway):
        print(f"The gateway is not running at {args.gateway}. Start it first, in another window:\n"
              "  uv run python -m gateway serve")
        return 2
    run = f"agents-{args.set}"
    with open(HERE / "tasks" / f"{args.set}.jsonl", encoding="utf-8") as f:
        tasks = [json.loads(line) for line in f][::args.every]
    envs = [e for e in ENVS if any(t["env"] == e for t in tasks)]
    config, servers = build_config(envs, args.agents, args.gateway, run, args.sample)
    os.environ[NEMO_GYM_CONFIG_DICT_ENV_VAR_NAME] = OmegaConf.to_yaml(OmegaConf.create(config))
    running = await start(servers)
    failed = 0
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None),
                                         cookie_jar=aiohttp.DummyCookieJar()) as session:

            async def one(agent: str, task: dict, slots: asyncio.Semaphore):
                env = task["env"]
                port = config[server_name(agent, env)]["responses_api_agents"]["simple_agent"]["port"]
                async with slots:
                    async with session.post(f"http://127.0.0.1:{port}/run",
                                            json={k: v for k, v in task.items() if k != "env"}) as reply:
                        if reply.status != 200:
                            return {"id": task["id"], "error": (await reply.text())[-600:]}
                        row = await reply.json()
                # Gym's workplace_assistant drops the task's id, and neither environment saves the final state.
                return {**row, "id": task["id"], "category": task.get("category"), "final_state": final_state(env, row)}

            async def agent_runs(agent: str, env: str) -> int:
                slots = asyncio.Semaphore(args.concurrency)
                rows = await asyncio.gather(*(one(agent, t, slots) for t in tasks if t["env"] == env))
                good, bad = [r for r in rows if "error" not in r], [r for r in rows if "error" in r]
                out = (args.out or default_folder(agent)) / args.set / f"{env}__{agent}.jsonl"
                if good:
                    out.parent.mkdir(parents=True, exist_ok=True)
                    with open(out, "w", encoding="utf-8", newline="\n") as f:
                        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in good)
                print(f"{agent} on {env}: {sum(r['reward'] >= 1 for r in good)} of {len(good)} passed", flush=True)
                if bad:
                    why = await last_error(session, args.gateway, run, agent) or bad[0]["error"]
                    print(f"  {len(bad)} did not finish. Problem: {why}", flush=True)
                return len(bad)

            for env in envs:  # one environment at a time keeps Claude's cached tool list warm
                failed += sum(await asyncio.gather(*(agent_runs(a, env) for a in args.agents)))
    finally:
        for web, _ in running:
            web.should_exit = True
        await asyncio.gather(*(task for _, task in running), return_exceptions=True)
    if failed:
        print("Run the same command again to fill the gaps. Finished model calls are free.")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", required=True, choices=sorted(p.stem for p in (HERE / "tasks").glob("*.jsonl")))
    parser.add_argument("--agents", nargs="+", required=True, help="short model names from config/models.yaml")
    parser.add_argument("--out", type=Path, help="default: data/rollouts, or data/local for the agent `local`")
    parser.add_argument("--gateway", default="http://127.0.0.1:8080")
    parser.add_argument("--sample", type=int, default=0, help="use a new number to repeat runs instead of reusing them")
    parser.add_argument("--concurrency", type=int, default=2, help="runs at once per agent")
    parser.add_argument("--every", type=int, default=1, help="only every Nth task, for a quick look (set --out too)")
    return asyncio.run(collect(parser.parse_args()))


if __name__ == "__main__":
    sys.exit(main())
