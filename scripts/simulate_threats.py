"""Send harmless fake attack traffic to NullRoute so the Threats page has something to show.

All names use .test, which is reserved and can never be a real site.
Usage: python scripts/simulate_threats.py [--server 127.0.0.1] [--port 53]
"""

from __future__ import annotations

import argparse
import random
import socket
import time

from nullroute.dnswire import Header, Message, Question

CONSONANTS = "bcdfghjklmnpqrstvwxz"
BASE32 = "abcdefghijklmnopqrstuvwxyz234567"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=53)
    args = parser.parse_args()

    tunnel = ["".join(random.choices(BASE32, k=45)) + ".tunnel-demo.test" for _ in range(30)]
    dga = ["".join(random.choices(CONSONANTS, k=14)) + ".test" for _ in range(20)]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        for label, names in (("DNS tunnelling", tunnel), ("malware-style domains", dga)):
            print(f"Sending {len(names)} queries: {label}")
            for name in names:
                query = Message(
                    header=Header.build(id=random.getrandbits(16), rd=1, qdcount=1),
                    questions=[Question(qname=name, qtype=1)],
                )
                sock.sendto(query.pack(), (args.server, args.port))
                time.sleep(0.03)
    print("Done. Alerts appear on the Threats page within about 5 seconds.")


if __name__ == "__main__":
    main()
