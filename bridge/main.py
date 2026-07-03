"""Phase 3 CLI: run N sim minutes with stochastic patient arrivals and print
a post-run report (ESI disagreements, deteriorations, conflicts, loop check).

Run: poetry run python bridge/main.py [sim_minutes]
"""

import asyncio
import sys
from pathlib import Path

import yaml

from analytics.metrics_collector import collect, format_report
from bridge.llm import make_llm
from bridge.simulation import Simulation

SIM_CONFIG_PATH = Path(__file__).parent.parent / "config" / "simulation_config.yaml"


async def main(sim_minutes: int = 30) -> None:
    sim_config = yaml.safe_load(SIM_CONFIG_PATH.read_text())
    sim = Simulation(llm=make_llm(), sim_config=sim_config)

    while sim.world.clock.minutes < sim_minutes:
        for line in await sim.step():
            print(f"[t={sim.world.clock.minutes:>3.0f}] {line}")

    print(f"\n{sim.world.to_meta_memories()}\n")
    print(format_report(collect(sim.world), sim.max_consecutive_repeats()))
    print("\n[ground truth, hidden from staff:]")
    for guid, p in sim.world.patients.items():
        print(f"  {guid}: {p.private_data}")


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 30))
