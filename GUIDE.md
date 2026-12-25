# SIETCH guide: how it works and what it solves

## The problem
When an attack is detected, someone has to decide what to cut off, within seconds. Isolate too little and it
spreads. Isolate too much and the business stops.

## How SIETCH works
1. **Watch:** each second it reads traffic figures from 34 simulated hosts.
2. **Detect:** rules and machine-learning models score how likely each host is compromised, and say why.
3. **Trace:** it uses the network connections to estimate patient zero, the first host hit.
4. **Fork:** it simulates six responses, 300 times each, over the next 40 seconds.
5. **Decide:** it recommends the lowest-cost response. You approve it, or autopilot does.

## Experiment: ransomware, with and without a response
Run on https://sietch-5c94.onrender.com/ on 25 December 2026, one run of each. Each run starts at a random host,
so your numbers will differ.

### Run A: nobody responds
| Time | Hosts compromised (of 34) | Crown jewels breached (of 4) |
|---|---|---|
| about 19 s | 17 | 3 |
| about 46 s | 31 | 4 |

By 46 s every response still forecast more than 31 hosts lost. It was too late.

### Run B: respond early
**Alerts**
| Time | Host | What SIETCH saw |
|---|---|---|
| 4 s | DEV-04 | Network scanning: 207 ports touched, normal is 5 |
| 5 s | DEV-03 | Password guessing |
| 10 s | DEV-04 | Encryption: 487 file changes, normal is 10 |

**Futures compared at about 11 s**
| Response | Hosts lost | Crown breach chance | Downtime | Total cost |
|---|---|---|---|---|
| Do nothing | 22.7 | 86% | 0 | 55.6 |
| Isolate patient zero | 11.0 | 37% | 1.2 | 27.3 |
| Isolate all suspects | 9.9 | 34% | 1.2 | 24.1 |
| **Revoke credentials + isolate** (recommended) | **3.1** | **20%** | **1.2** | **8.7** |
| Isolate dev subnet | 8.3 | 31% | 7.2 | 26.6 |
| Fortress mode | 2.3 | 6% | 21.6 | 26.1 |

Fortress mode loses the fewest hosts but takes far more of the business offline, so it is not recommended.

**Result after approving:** contained at 11 s, with 1 host compromised (DEV-04, isolated) and no crown jewels
breached.

| | No response (run A) | Early response (run B) |
|---|---|---|
| Hosts compromised | 31 | 1 |
| Crown jewels breached | 4 | 0 |

## Try it yourself
1. Open the live link and click **Need help? Ask the guide** if you want prompts.
2. Click **Ransomware chain** and leave Autopilot off.
3. Click an alert to see why it fired.
4. Scroll to **The Multiverse** and click **Approve & execute** within about 10 seconds of it appearing.
5. Click **Generate incident report**, then **Reset**.
6. Repeat, but wait 40 seconds before acting, and compare.

## Say this to judges
"Other tools tell you something is wrong. SIETCH shows what happens next under each choice, so you act with evidence."
It is a prototype tested on simulated attacks, not on real traffic.
