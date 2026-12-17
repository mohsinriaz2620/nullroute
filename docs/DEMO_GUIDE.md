# NullRoute: Demo Guide

## 1. What it is, in 30 seconds

> "NullRoute is a DNS firewall we built for homes and labs. Before any device opens a website, it must ask DNS for that site's address. NullRoute answers those questions. If the site is blocked, it gives a dead address, so the site never loads. The dashboard shows who asked for what, live, and can set different rules for each device. It also warns about suspicious traffic such as DNS tunnelling."

## 2. How it works

```text
Chrome  ->  macOS  ->  NullRoute (port 53)  ->  1.1.1.1 / 8.8.8.8
                            |
                 blocked? -> replies 0.0.0.0
                            |
                  SQLite log -> live dashboard
```

For each DNS query, NullRoute:

1. **Reads the packet** with our own RFC 1035 parser.
2. **Finds the device** from its source IP.
3. **Checks that device's rules:** internet off, allowed sites, exam mode, blocked sites and categories.
4. **Checks the rules for everyone:** allowlist, exact match, domain and subdomains, then regex.
5. **Checks the cache,** and replies at once if the answer is there.
6. **Asks the upstream DNS server** if it isn't.
7. **Checks the CNAME chain,** in case an innocent name points to a blocked tracker.
8. **Replies and logs** the decision, then runs threat detection.

### Three ways to run it

| Mode | Setup | What it controls |
|---|---|---|
| **Localhost** | Your Mac's DNS is `127.0.0.1` | Chrome and all apps on your Mac |
| **Lab / home DNS** | Devices or the router use your computer's IP as DNS | Every device that uses that DNS |
| **Gateway** | A Linux box sits between the LAN and the internet | All LAN traffic; devices can't just pick another DNS server |

## 3. How to run it

### First time only

You need Python 3.12 and Node.js.

```bash
cd ~/nullroute
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cd frontend && npm install && npm run build && cd ..
```

### Every time

```bash
make demo                  # Terminal 1: starts NullRoute, leave it running
./scripts/mac_dns.sh on    # Terminal 2: Chrome now uses NullRoute
```

Open <http://127.0.0.1:8080>. On the first visit, create the admin account.

**When you finish:**

```bash
./scripts/mac_dns.sh off   # do this BEFORE stopping NullRoute
```

Then press `Ctrl+C` in Terminal 1. If you stop NullRoute first, your Mac has no DNS and websites won't open until you run `off`.

### Chrome settings

- Go to `chrome://settings/security` and turn **Use secure DNS** off for the demo. A custom provider there would skip NullRoute.
- Turn off any VPN or iCloud Private Relay.
- If a site still opens after you block it, Chrome is reusing an old answer or connection. Click **Clear host cache** on `chrome://net-internals/#dns`, then **Flush socket pools** on `chrome://net-internals/#sockets`, or use a new Incognito window.

### Add a second device (lab or home)

1. Connect it to the same Wi-Fi.
2. Find your Mac's IP: `ipconfig getifaddr en0`.
3. Set that IP as the device's **only** DNS server.
   - Windows: Settings > Network & internet > your network > DNS server assignment > Edit > Manual.
4. Allow Python through the Mac firewall: System Settings > Network > Firewall > Options. Add `.venv/bin/python` (or click **Allow** if macOS asks). Without this, other devices time out.
5. Open a site on it. It appears under **Devices** within about 5 seconds.

Some campus Wi-Fi stops devices from talking to each other. Use your own router for the demo if so.

For a whole home, set your computer's IP as the DNS server in the router's **LAN/DHCP** settings. Reserve fixed IPs for devices, because names and rules follow the IP address.

### Gateway mode (Linux with two network interfaces)

```bash
./scripts/install.sh
sudo systemctl enable --now nullroute
cd /opt/nullroute
sudo ./scripts/setup_gateway.sh eth1 eth0    # LAN interface, then internet interface
```

Use [dnsmasq-dhcp.conf](../deploy/firewall/dnsmasq-dhcp.conf) to give devices IP addresses. The gateway then:

- sends all port 53 traffic to NullRoute, whichever DNS server a device chose
- blocks DNS-over-TLS and well-known public secure-DNS servers
- cuts all traffic, including open connections, for a device with internet off
- logs new connections: `journalctl -k -f | grep nullroute-conn`

Undo it with `sudo ./scripts/setup_gateway.sh --remove`.

> **Status:** the gateway script and firewall rules have not been run on a Linux machine yet. Test them before the day, or present this mode as a design. Don't claim it as tested.

## 4. Features

| Page | What it does |
|---|---|
| **Overview** | Totals, charts, top blocked sites, live query feed |
| **Telemetry** | Searchable log: time, device, site, result |
| **Controls** | One-click blocking for everyone: YouTube, social, TikTok, messaging, games, streaming, adult, AI tools, bypass tools |
| **Devices** | Name devices, per-device rules, schedules, exam mode, internet off, pause |
| **Threats** | Alerts for DNS tunnelling, malware-style domains, query floods and bypass attempts |
| **Policies** | Your own block, allow and regex rules |
| **Feeds** | Public blocklists (about 90,000 domains by default), refreshed daily |
| **Wire Lab** | Runs one DNS query and shows the packet, timings and decision |
| **System** | Block reply type, upstream servers, privacy, password |

**Device presets**

- **Kids:** blocks adult, social, TikTok and bypass sites; internet off from 22:00 to 07:00.
- **Lab class:** blocks entertainment, social and bypass sites.
- **Exam:** blocks everything except the sites you list.

Built-in categories cover the main domains of popular services, not every site of that type. For wider cover, add a public blocklist under Feeds.

## 5. Demo script (about 8 minutes)

**Before you start:** run `make demo`, turn DNS on, log in, check that Controls are all off, and put Chrome and the dashboard side by side. Delete any test device rules.

| # | Do this | Say this |
|---|---|---|
| 1 | Open **Overview**, then visit `wikipedia.org` | "Every website starts with a DNS question. Here it is, live." |
| 2 | Open `youtube.com`: it works. **Controls** > turn on YouTube. Open it in a new Incognito window: it fails | "One click blocked it. Chrome got 0.0.0.0, so it has nowhere to connect." |
| 3 | Run `dig @127.0.0.1 youtube.com` | "This is the real DNS reply: 0.0.0.0." |
| 4 | **Telemetry** > search `youtube` | "We see the device, time, and reason." |
| 5 | **Devices** > **Name and set rules** > name it "Lab PC 1" > **Exam** > allow `wikipedia.org` > Save. Open Wikipedia, then any other site | "Exam mode: only approved sites work, and only this device is affected." |
| 6 | Edit the device and show **Use a schedule** | "Parents can switch the internet off at night." |
| 7 | Delete the device rule, then run `.venv/bin/python scripts/simulate_threats.py` and open **Threats** | "This safely imitates malware. NullRoute spotted it from its behaviour, not from a list." |
| 8 | **Wire Lab** > query `doubleclick.net` | "We wrote the packet parser ourselves. These are the raw bytes." |
| 9 | Turn YouTube off in Controls and reopen it | "And it's back." |

Best addition: bring a second laptop and show a site blocked on one but open on the other.

**Backup plan:** record a video of this beforehand. If the venue's internet fails, steps 3, 4 and 8 still work, because blocked replies never leave your computer.

| Problem | Fix |
|---|---|
| No website opens | Is NullRoute running? If not, run `./scripts/mac_dns.sh off` |
| Blocked site still opens | Check Chrome secure DNS and VPN, then clear Chrome's caches |
| Allowed sites fail | The network may block 1.1.1.1. In System, set the upstream to your router, e.g. `udp://192.168.1.1:53` |
| Second device times out | Mac firewall, or Wi-Fi that isolates devices |
| "Address already in use" | Another program uses port 53: `sudo lsof -nP -i:53` |

## 6. Technology used

**Networking**

| Topic | Where we use it |
|---|---|
| DNS, RFC 1035 | Our own packet parser and builder, including name compression |
| UDP and TCP port 53 | Main DNS service; TCP for replies too large for UDP |
| DNS over TLS (853), DNS over HTTPS (443) | Encrypted DNS, for clients and upstream (off in the localhost demo) |
| EDNS(0) | Larger DNS messages |
| CNAME inspection | Finds trackers hidden behind another name |
| TTL and negative caching | Faster repeat answers |
| CIDR, longest-prefix match | Choosing the rule for an IP or range, as routers do |
| NAT, forwarding, nftables | Gateway mode |
| DHCP | Giving devices their IP and DNS server |
| Server-Sent Events over HTTP | Live dashboard feed |

**Software**

- **Backend:** Python 3.12, asyncio, FastAPI, Hypercorn, SQLite (WAL mode)
- **Frontend:** React, TypeScript, Tailwind CSS, Recharts, Vite
- **Security:** Argon2id password hashing, sessions, CSRF protection, login rate limit
- **Monitoring and deployment:** Prometheus, Grafana, Docker, systemd
- **Testing:** pytest, Hypothesis fuzzing, Vitest, Mininet topology

**Algorithms**

- **Subdomain match:** a hash set checked once per label, so speed doesn't depend on the list size.
- **Shannon entropy:** measures how random a name looks.
- **Sliding window:** counts suspicious events per device over 60 seconds.
- **LRU cache:** removes the least recently used answers first.

## 7. Questions you may be asked

**Is this a real firewall?**
By default it's a DNS firewall: it controls names, not packets. Gateway mode adds a packet firewall using Linux nftables.

**Can it see what I do on a website?**
No. It sees `youtube.com`, not the video or page, because HTTPS encrypts the rest.

**Can you block one page instead of a whole site?**
No. DNS only contains the domain name. Blocking a page means decrypting HTTPS, which is invasive.

**Why 0.0.0.0?**
It's not a usable destination, so the connection fails quickly. We also support NXDOMAIN, REFUSED, NODATA and a custom IP.

**Why does Chrome show an error and not a "Blocked" page?**
With HTTPS, we'd need a valid certificate for the blocked site. We don't have one, so Chrome would show a security warning.

**How can someone bypass it?**
By changing DNS, using a VPN, using secure DNS, or connecting straight to an IP. Gateway mode stops DNS changes and the well-known secure-DNS servers. The bypass category blocks popular VPN sites. No DNS filter stops everything.

**Why not just use Pi-hole?**
Pi-hole is mature and a good choice for production. We built ours to learn and implement the protocol ourselves, and added device schedules, exam mode and behaviour-based alerts in one dashboard.

**Why mostly UDP?**
One small question and one small answer need no handshake, so it's fast. TCP is used when the reply is too big.

**What is DNS tunnelling?**
Hiding data inside DNS names, such as `<secret-data>.evil.com`. We alert when one device sends 20 or more long, random subdomains of one domain within 60 seconds.

**What is a DGA?**
A domain generation algorithm. Malware tries many random domains to find its controller. We look for 10 or more random-looking domains that don't exist within 60 seconds.

**Can threat detection be wrong?**
Yes. It uses rules of thumb, so it only alerts and a person decides. Slow attacks can stay under the limits. We have not measured accuracy on a real dataset.

**Did you use machine learning?**
No. We used entropy and thresholds because they're fast and easy to explain. Machine learning is possible future work.

**What is CNAME cloaking?**
A tracker hides behind a normal-looking name that points to the tracker's domain. We check every name in that chain.

**How do you identify a device?**
By IP address. If DHCP changes the IP, the rule no longer follows the device, so we reserve IPs. Matching by MAC address is future work.

**What happens if NullRoute crashes?**
Devices using it lose DNS. systemd restarts it automatically on Linux. A real deployment would use two servers.

**Does it slow the internet down?**
It adds one local step, while cached answers skip the trip to the upstream server. *(Run `make bench` with the virtual environment active, and quote your own numbers.)*

**Is logging people's browsing legal and ethical?**
Use it only on networks you own or manage, and tell people. Logs are deleted after 7 days, and IPs can be anonymised.

**How is the dashboard secured?**
It's reachable only from the same computer by default. Passwords are hashed with Argon2id, with CSRF protection and a login limit of 5 tries per minute.

**What was the hardest part?**
*(Use your own experience. Good topics: safe parsing of DNS compression loops, or stopping cached answers from skipping a device's rules.)*

**What next?**
MAC-based identity, machine-learning detection, a backup server, and a mobile app.
