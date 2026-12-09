"""Mininet lab topology: clients -> OVS switch -> NullRoute -> impaired uplink."""

from __future__ import annotations

from mininet.cli import CLI
from mininet.link import TCLink
from mininet.log import setLogLevel
from mininet.net import Mininet
from mininet.node import OVSSwitch, RemoteController
from mininet.topo import Topo


class NullRouteLabTopo(Topo):
    def build(self) -> None:
        s1 = self.addSwitch("s1", cls=OVSSwitch, protocols="OpenFlow13")
        c1 = self.addHost("c1", ip="10.0.0.11/24")
        c2 = self.addHost("c2", ip="10.0.0.12/24")
        nullroute = self.addHost("nullroute", ip="10.0.0.2/24")
        upstream = self.addHost("upstream", ip="10.0.0.254/24")

        self.addLink(c1, s1, cls=TCLink, bw=100, delay="2ms")
        self.addLink(c2, s1, cls=TCLink, bw=100, delay="2ms")
        self.addLink(nullroute, s1, cls=TCLink, bw=100, delay="1ms")
        # Impaired uplink between OVS switch and upstream resolver
        self.addLink(upstream, s1, cls=TCLink, bw=50, delay="50ms", loss=1)


def run() -> None:
    setLogLevel("info")
    net = Mininet(
        topo=NullRouteLabTopo(),
        controller=lambda name: RemoteController(name, ip="127.0.0.1", port=6653),
        switch=OVSSwitch,
        link=TCLink,
        autoSetMacs=True,
    )
    net.start()
    print("NullRoute lab ready: c1=10.0.0.11, c2=10.0.0.12, nullroute=10.0.0.2, upstream=10.0.0.254")
    CLI(net)
    net.stop()


if __name__ == "__main__":
    run()
