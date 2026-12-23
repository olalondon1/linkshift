# LinkShift | Network capacity lab

[Launch the dashboard](https://olalondon1.github.io/linkshift/) · [Download the testing kit](https://github.com/olalondon1/linkshift/archive/refs/heads/main.zip)

An offline tool for IT teams deciding whether lessons, calls, web apps and scheduled transfers fit on a shared path. Built for Olanrewaju Adeniran. No cloud account, third-party servers or Python packages are needed.

## Start in two minutes

Open **index.html** in a modern browser. It starts with clearly labeled sample data. Choose Campus, Office or Training lab. Set active sessions, application rates and your preferred spare capacity. Compare the current workload with the same workload after shifting backups. Print the page or export the scenario as CSV. Opening the HTML alone generates no test traffic.

**Example decision.** The simulated busy path delivers 104 Mbps down and 24 Mbps up. With 25% spare capacity the usable budget is 78/18 Mbps. Campus demand is 63.2/26.2 Mbps. The shortfall is 8.2 Mbps upstream. Pausing both backups leaves 63/14.2 Mbps. That fits three additional 2/1 Mbps calls within the budget. Before buying capacity, repeat the test during a comparable period with the backup jobs rescheduled. Check that backup deadlines still hold. This example is a hypothesis to verify, not an observation from your site.

## Run a real measurement

Use Python 3.9 or later on two authorized computers. Unzip the package and open Terminal in its folder on each computer. On Windows, use py instead of python3 if appropriate. The server and client need the same version. The commands below use an example IP. Substitute the server's actual private IPv4 address in both commands.

1. Choose a wired target near the resource users actually access. On that computer run

       python3 linkshift.py serve --bind 192.168.1.20

2. From a representative workstation during a quiet period run

       python3 linkshift.py test 192.168.1.20 --site "Lecture Hall A" --link wifi --period quiet

3. At an approved busy window, run from the same device and position

       python3 linkshift.py test 192.168.1.20 --site "Lecture Hall A" --link wifi --period busy

4. On the client open the newer HTML in reports/. Select **Compare JSON** and choose the earlier JSON. Load test JSON replaces the selected result and removes the previous comparison. Use the same workload assumptions for each comparison. Reports are timestamped and include the raw observations. Keep the JSON for later analysis.
5. Stop the server with Ctrl+C. Never expose the endpoint publicly. Run one client at a time.

For a functional check on one laptop, start the server without --bind and run the client against 127.0.0.1 in another terminal. Same-device results are marked LOOPBACK CHECK. They do not measure the LAN or the internet.

## Plan a controlled test

- The server listens only on the specified loopback or private IPv4 address, TCP 8765 by default. Use --port on both ends if needed. The HTTP service has no authentication or encryption. Use a temporary isolated test path restricted to the test clients. No personal data or production files are required. Stop the service after testing.
- The normal run transfers 3 × 4 MiB each way, 24 MiB plus overhead. The default server budget is 128 MiB total across clients until restart. The server reserves a complete block before accepting it. A failed transfer may consume its reservation. The cap is a payload quota, not a traffic shaper. Tests can temporarily occupy the link. Agree a stop condition and avoid exams, emergency services and other critical windows. Ctrl+C interrupts the test.
- Start with --size 1 --rounds 3 for a small 6 MiB pilot. Available sizes in MiB are 1, 4 and 16. Rounds are 3, 5 or 7. On a fast controlled segment, --size 16 --rounds 3 uses 96 MiB. If approved, start the server with --cap 512 for repeated runs. Each direction needs about a second or more under load for 20 probes. On very fast paths the tool may not capture enough samples. Do not treat N/A as zero delay.
- Private addresses only. A campus-local server measures the campus path. To include a WAN, choose an authorized endpoint across a private routed link or approved VPN. A VPN adds its own overhead. A local result cannot establish public internet speed, ISP compliance, total wireless cell capacity, packet loss, UDP jitter, or application quality.
- The endpoint sends synthetic bytes and discards uploads. No app analytics. Local reports contain your site label and timing records. Use generic location labels and review files before sharing. No automatic inventory, discovery or access to router configurations.

## Engineering method

| Decision | Control | Change | Check alongside the test |
| --- | --- | --- | --- |
| Is the issue local to wireless? | Same laptop and server, wired | Switch to Wi-Fi at the affected seat | Radio retries, channel utilization and access point uplink |
| Is the time of day important? | Same path, device and payload | Quiet to busy period | Interface counters and competing traffic during each run |
| Is a backup schedule involved? | Busy window with normal backup | Comparable window with backup shifted by the owner | Upstream consumption, queue drops and application response |
| Is the constraint beyond the campus? | Wired local target | Comparable remote private target | WAN interface utilization, VPN CPU and remote endpoint load |

For each condition collect at least three runs over different windows. Vary the order of comparisons where practical. Inspect the raw rates and the spread between runs. Keep the server placement, power state, software versions and workload documented. Correlate with actual lesson start times and user symptoms. Avoid assigning a cause based on a single pair. An active TCP test shares capacity with other traffic. Its throughput is neither an exact measure of unused bandwidth nor a guarantee of future service.

The client warms up separate TCP connections for payload and probes. It measures completed HTTP transfers with a monotonic timer, reports the median of per-transfer Mbps and issues small HTTP probes at roughly 50 ms after each previous response. A slow response may reduce sample count. A probe started under load is counted even if it finishes after the transfer. At least 20 valid observations and zero probe errors are required for each loaded p95. The latency difference shown compares a tail to an idle median. Examine the raw data for variability. No traffic prioritization is applied.

The model uses decimal Mbps and binary MiB. Enter **incremental** demand on a busy path. If modeling a whole site, start with a representative unloaded measurement and calibrate with observed application rates. A single client cannot recreate contention across many users. Reserve is a user choice. Multiplying link capacity by user count is not a valid sizing method. Estimates can be optimistic if the network is bursty or sessions overlap differently.

## Verify the package

    python3 -m unittest -v test_linkshift
    node test_model.mjs

The Python tests use local loopback only, including a deliberately delayed response to exercise the loaded-probe logic. Node.js 18+ is optional for testing the dashboard arithmetic against 2,400 independently checked scenarios. Browser checks to repeat on your devices include switching presets, importing two files, exporting CSV and printing the result.
