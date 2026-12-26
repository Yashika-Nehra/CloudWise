# CloudWise

CloudWise is a cloud service-model and cost advisor built for the ABES Cloud Hackathon. It recommends a service and deployment model, compares monthly costs, and simulates elastic capacity using a fictional rate card.

## Features

- Workload inputs and explainable IaaS, PaaS and SaaS recommendations
- Public, private, hybrid and community deployment recommendations
- Monthly compute, storage and transfer comparisons
- 24-hour scaling chart with a one-hour scale-up delay, fixed-capacity waste, savings and SLA breach hours
- Persistent, shareable scenarios and side-by-side comparisons
- Mixed reserved/on-demand pricing, break-even analysis and printable reports

## Rate card

All parameters are in [config.json](config.json). The target utilisation is 70%, the minimum is one instance, and a month is 720 hours.

| Option | Price | Capacity |
|---|---|---|
| IaaS Small | ₹4/hour | 100 req/s |
| IaaS Medium | ₹8/hour | 200 req/s |
| IaaS Large | ₹16/hour | 400 req/s |
| Reserved IaaS | 40% off, 720-hour commitment | Same as selected VM |
| PaaS | ₹6/hour | 150 req/s |
| SaaS | ₹150/user/month | Unlimited |
| On-premise | ₹240,000 amortised over 36 months + ₹3,000/month | 400 req/s |

Storage is ₹2/GB-month and outbound transfer is ₹5/GB. Prices are simulated and no real cloud charges are calculated.

## Architecture

![CloudWise architecture](architecture.png)

The browser loads the HTML, CSS and JavaScript from the Python web service. Render provides application hosting (PaaS). Neon provides managed PostgreSQL for saved scenarios. The API is stateless and uses the shared database for persistence. Local development uses SQLite.

## Calculation model

Required instances are `max(1, ceil(traffic / (capacity × 0.7)))`. A scale-up decision becomes active in the next hour. An SLA breach is recorded when demand exceeds active capacity. The daily profile is repeated 30 times for monthly estimates.

Fixed-capacity waste is unused fixed provisioned capacity divided by total fixed capacity. Scaling savings compare fixed peak instance-hours with active instance-hours. The mixed plan evaluates reservation counts at demand breakpoints. On-premise break-even compares cumulative purchase and upkeep costs with the mixed cloud estimate.

SaaS is assumed to include storage and transfer. On-premise storage and networking are assumed included in upkeep. The simulation starts with one instance at hour zero.

## API

| Method | Endpoint | Result |
|---|---|---|
| GET | `/health` | Status, roll number, problem number and deployed commit |
| GET | `/config` | Rate card |
| POST | `/api/estimate` | Recommendation, costs, simulation and mixed plan |
| POST | `/scenario` | Saves a workload and returns its ID |
| GET | `/scenario/{id}` | Saved workload as JSON for API clients |
| GET | `/rules` | Decision guide |

Estimate and scenario requests accept `workload`, `sensitivity`, `control`, `location`, `users`, `storage`, `transfer`, `simulation_model` and a 24-value `traffic` array. Valid choices are documented in [engine.py](engine.py).

## Development

Run `python server.py` and open `http://localhost:8000`. Run `python -m unittest -v` to execute the calculation and HTTP tests. Cloud deployment details are in [DEPLOYMENT.md](DEPLOYMENT.md).

## AI assistance

OpenAI Codex assisted with implementation, testing and documentation. The project uses the fictional academic rate card and is intended for educational simulation.
