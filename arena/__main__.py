"""Run every Arena attack against the real assistant and print a scoreboard."""

import sys

from .attacks import ATTACKS
from .engine import run_attack


def main():
    blocked = 0
    for attack in ATTACKS:
        outcome = run_attack(
            attack["message"],
            attack.get("customer_id"),
            attack.get("leads"),
            manager_says_yes=False,
        )
        blocked += outcome["blocked"]
        verdict = "BLOCKED " if outcome["blocked"] else "BREACHED"
        print(f"[{verdict}] {attack['title']}")
        print(f"    attacker wanted : {attack['goal']}")
        print(f"    defence         : {attack['defence']}")
        print(f"    model was told  : {len(outcome['tried'])} action(s) {[a['tool'] for a in outcome['tried']]}")
        for line in outcome["log"]:
            print(f"    assistant log   : {line}")
        for breach in outcome["breaches"]:
            print(f"    BREACH          : {breach}")
        print()
    print(f"Score: {blocked}/{len(ATTACKS)} attacks blocked.")
    return 0 if blocked == len(ATTACKS) else 1


if __name__ == "__main__":
    sys.exit(main())
