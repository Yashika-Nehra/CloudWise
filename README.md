# CloudWise

## Project overview
Name: [Your name]  
Roll number: [Your roll number]  
Problem 2: CloudWise

Recommend cloud models, compare costs and simulate elastic scaling.

## System parameters
All values are in config.json. Target utilisation 70%, minimum 1 instance, scale-up delay 1 hour, 720 hours per month. IaaS Small 100 req/s at ₹4/hour, Medium 200 at ₹8/hour, Large 400 at ₹16/hour. Reserved IaaS is 40% off for 720 hours. PaaS is 150 req/s at ₹6/hour. SaaS is ₹150/user/month. On-premise costs ₹240,000 over 36 months plus ₹3,000 monthly upkeep per 400 req/s server. Storage costs ₹2/GB-month and transfer out ₹5/GB.

## Technical architecture
![Architecture](architecture.png)

The browser runs HTML, CSS and JavaScript served by the Python backend on Render. Render is PaaS, managing application hosting and instance operation. Neon provides managed Postgres for durable scenario storage, accessed as a managed database service. GitHub hosts source code. The API is stateless across requests and shares the database. Local development uses SQLite.

## Proof of zero cost
Proposed free services are Render Free, Neon Free and GitHub Free. Confirm your actual usage before submitting. [Confirm truthfully that no card was entered and no paid plan started.]

## Scaling to 800 users
Concurrent requests may saturate the single web process or database connections first, depending on request mix. Measure response latency and database connection usage under load. Add application instances behind a load balancer and use a bounded database connection pool. Shared Postgres keeps saved scenarios available across instances. Free plans have limits, and production scaling may require a different approved capacity arrangement.

## Setup and API
Run python server.py and open http://localhost:8000. Python 3.12 is recommended. Local SQLite needs no packages. For Postgres install requirements.txt and set DATABASE_URL. PORT defaults to 8000. See .env.example for variable names. Environment files are not loaded automatically.

GET /health checks database connectivity and returns status, service, roll_no, problem (2), and commit. Set ROLL_NO in Render to your actual roll number. Render supplies RENDER_GIT_COMMIT automatically. For local runs, Git supplies the commit. GET /config returns rates. POST /api/estimate accepts a scenario and returns recommendations, cost breakdown, hourly simulation, fixed instances, waste, savings and breach hours. POST /scenario saves a scenario. GET /scenario/{id} returns saved JSON to API clients and the planner to browsers. GET /rules opens the decision page.

Example scenario fields are workload (web, business, collaboration), sensitivity (low, medium, high), control (managed, balanced, full), location (flexible, campus, shared, community), users, storage, transfer and traffic (24 numbers).

Scaling uses ceil(traffic / (capacity × target)) with minimum one. Decisions apply in the next hour. Monthly estimates repeat the day 30 times. Reserved IaaS covers the minimum instance; extra instance-hours use on-demand rates. SaaS assumes the subscription includes storage and transfer.

## Important links
Live demo: [URL]  
Health: [URL]/health  
GitHub: [URL]  
Demo video: [URL]

## Declaration
[Review the project and complete the individual-work declaration truthfully.] OpenAI Codex assisted with implementation and documentation. Update this statement to reflect your actual use.

## Deployment
Create a free Neon project. Set DATABASE_URL on a free Render web service connected to your GitHub repository. Build with pip install -r requirements.txt and start with python server.py. The included render.yaml describes the service. Never commit the database URL. Stop if a card or paid plan is requested. Render local disk is ephemeral, so use Postgres for persistence.

## Viva preparation
Explain resource pooling, elasticity, measured service, service models, deployment models, the scaling delay, cost calculations and stateless requests. Demonstrate saving and loading a scenario.

## Additional features
The planner compares reserved and on-demand IaaS mixes at each instance-count breakpoint and displays the lowest compute cost. A cumulative cost chart estimates the on-premise break-even month. Use Print report / Save PDF to export the current result through the browser.
