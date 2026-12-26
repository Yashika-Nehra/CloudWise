# CloudWise deployment

## Render and Neon

CloudWise runs as one Python web service on Render and stores scenarios in Neon PostgreSQL. The repository includes a Render blueprint in `render.yaml`.

1. Create a Neon Free project and copy its PostgreSQL connection string.
2. On Render, create a Free Web Service from this repository on the `main` branch.
3. Use `pip install -r requirements.txt` as the build command and `python server.py` as the start command.
4. Set `DATABASE_URL` to the Neon connection string and `ROLL_NO` to the student's actual roll number in Render's Environment settings.
5. Set the health check path to `/health` and deploy.

Keep the database connection string in Render's environment settings. Do not commit it. Use free plans only. If a platform requests a card or paid upgrade, stop and consult the coordinator.

Render supplies `RENDER_GIT_COMMIT` and `PORT`. The health endpoint reports the deployed SHA. The application requires a database URL on Render to avoid losing scenarios on an ephemeral filesystem.

## Local PostgreSQL

Install dependencies with `pip install -r requirements.txt` and set `DATABASE_URL` in the process environment. Set `ROLL_NO` for the health response. Without a database URL, local runs use SQLite. The application does not automatically load `.env` files.

## Verification

Open the service URL and calculate an estimate. Save a scenario, reload its shareable link, and compare two saved IDs. Check `/health` for the correct roll number, problem 2 and commit SHA. Verify the saved scenario survives a redeploy.

## Separate frontend

The Python service serves the frontend directly. If the coordinator requires a separately hosted frontend, deploy the static HTML, JavaScript and CSS to an approved free frontend platform and configure same-origin rewrites for `/config`, `/api/estimate`, `/scenario` and `/scenario/{id}` to the Render service. Route `/rules` to `index.html`. Update the architecture diagram to reflect the actual deployment.
