"""
Comparative simulation of iOS Jetsam vs Android LMK memory management.

Author: Traykiese Gillentine
Course: CST 5321 – Advanced Operating Systems
Instructor: Dr. Adeel Malik
"""

import random
import time
from dataclasses import dataclass, field
from typing import List, Dict, Tuple


# ==============================
# Data Model
# ==============================

@dataclass(order=True)
class Process:
    """
    Represents a simulated process in memory.
    - priority: for Jetsam (0=system, 1=foreground, 2=background)
    - score: for LMK (higher score = more likely to be killed)
    """
    sort_index: int = field(init=False, repr=False)
    pid: int
    name: str
    memory_mb: int
    priority: int
    score: int

    def __post_init__(self):
        # Default sort order (Jetsam): by priority, then by memory desc
        self.sort_index = (self.priority, -self.memory_mb)


# ==============================
# Process Generation
# ==============================

def generate_processes(count: int, pid_start: int = 1) -> List[Process]:
    """
    Generate a list of simulated processes with random memory and attributes.
    """
    processes: List[Process] = []
    for i in range(count):
        pid = pid_start + i

        # Each process uses between 50MB and 400MB
        mem = random.randint(50, 400)

        # Priority: 0=system, 1=foreground, 2=background (biased toward background)
        priority = random.choices(
            population=[0, 1, 2],
            weights=[1, 2, 5],  # most processes are background
            k=1
        )[0]

        # LMK "badness" score: higher means more likely to be killed
        score = random.randint(1, 100)

        processes.append(
            Process(
                pid=pid,
                name=f"proc_{pid}",
                memory_mb=mem,
                priority=priority,
                score=score,
            )
        )

    return processes


# ==============================
# Simulation Core
# ==============================

def simulate_strategy(
    strategy: str,
    processes: List[Process],
    total_memory_mb: int = 2048,
    jetsam_threshold_pct: float = 0.10,
    lmk_threshold_pct: float = 0.15,
    recovery_target_pct: float = 0.15,
) -> Dict[str, float]:
    """
    Simulate memory pressure and resolution for a given strategy.

    strategy: "jetsam" or "lmk"
    returns dict with:
        - terminations
        - recovered_memory
        - recovery_time_s
        - final_free_memory
    """
    assert strategy in ("jetsam", "lmk")

    # Copy the list so original is not mutated
    active: List[Process] = processes.copy()

    # Initial memory usage & free memory
    used = sum(p.memory_mb for p in active)
    free = max(total_memory_mb - used, 0)

    # Define thresholds
    if strategy == "jetsam":
        low_mem_threshold = total_memory_mb * jetsam_threshold_pct
    else:
        low_mem_threshold = total_memory_mb * lmk_threshold_pct

    recovery_target = total_memory_mb * recovery_target_pct

    terminations = 0
    recovered_memory = 0
    start_recovery_time = None
    end_recovery_time = None

    # If we are NOT under memory pressure, nothing happens
    if free >= low_mem_threshold:
        return {
            "terminations": 0,
            "recovered_memory": 0,
            "recovery_time_s": 0.0,
            "final_free_memory": free,
        }

    # We ARE under memory pressure: start timer
    start_recovery_time = time.time()

    # Sort processes based on strategy
    if strategy == "jetsam":
        # Jetsam: kill worst priority (2) first, larger memory first
        # (priority, -memory_mb) from __post_init__
        active.sort(key=lambda p: (p.priority, -p.memory_mb))
    else:
        # LMK: kill highest score first, then larger memory
        active.sort(key=lambda p: (-p.score, -p.memory_mb))

    killed: List[Process] = []

    # Keep killing until we reach recovery target
    for proc in active:
        if free >= recovery_target:
            break

        terminations += 1
        recovered_memory += proc.memory_mb
        free += proc.memory_mb
        killed.append(proc)

    end_recovery_time = time.time()

    # Remove killed processes from active list
    for k in killed:
        if k in active:
            active.remove(k)

    recovery_time_s = round(end_recovery_time - start_recovery_time, 6)

    return {
        "terminations": terminations,
        "recovered_memory": recovered_memory,
        "recovery_time_s": recovery_time_s,
        "final_free_memory": free,
    }


# ==============================
# Scenario Runner
# ==============================

def run_scenarios() -> List[Tuple[str, Dict[str, float], Dict[str, float]]]:
    """
    Run light, moderate, and heavy load scenarios for both Jetsam and LMK.
    Returns list of tuples: (scenario_label, jetsam_metrics, lmk_metrics)
    """
    random.seed(42)  # reproducible runs

    total_mem = 2048  # MB

    scenarios = [
        ("Light", 10),
        ("Moderate", 25),
        ("Heavy", 50),
    ]

    results = []
    pid_counter = 1

    for label, count in scenarios:
        # Generate a baseline set of processes
        base_processes = generate_processes(count, pid_start=pid_counter)
        pid_counter += count

        # Simulate Jetsam on this set
        jetsam_metrics = simulate_strategy(
            "jetsam", base_processes, total_memory_mb=total_mem
        )

        # Simulate LMK on the same process list (for fairness)
        # We reuse the exact same base_processes
        lmk_metrics = simulate_strategy(
            "lmk", base_processes, total_memory_mb=total_mem
        )

        results.append((label, jetsam_metrics, lmk_metrics))

    return results


# ==============================
# Pretty Printing
# ==============================

def print_results(results: List[Tuple[str, Dict[str, float], Dict[str, float]]]) -> None:
    """
    Print a formatted comparison table to the console.
    """
    print("=" * 80)
    print("Comparative Simulation: iOS Jetsam vs Android LMK")
    print("=" * 80)

    header = (
        f"{'Scenario':<10} | {'System':<8} | {'Terminations':<12} | "
        f"{'Recovered(MB)':<14} | {'Recovery(s)':<11} | {'FinalFree(MB)':<14}"
    )
    print(header)
    print("-" * len(header))

    for label, jetsam, lmk in results:
        print(
            f"{label:<10} | {'Jetsam':<8} | {jetsam['terminations']:<12} | "
            f"{jetsam['recovered_memory']:<14} | {jetsam['recovery_time_s']:<11} | "
            f"{int(jetsam['final_free_memory']):<14}"
        )
        print(
            f"{label:<10} | {'LMK':<8} | {lmk['terminations']:<12} | "
            f"{lmk['recovered_memory']:<14} | {lmk['recovery_time_s']:<11} | "
            f"{int(lmk['final_free_memory']):<14}"
        )
        print("-" * len(header))


# ==============================
# Main Entry Point
# ==============================

if __name__ == "__main__":
    results = run_scenarios()
    print_results(results)
