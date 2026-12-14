# PharmaCare JSON Server Backend

REST API backend for PharmaCare powered by `json-server` and `db.json`.

## Endpoints

- `GET /health` — Server health & collection counts
- `GET /medicines`, `POST /medicines`, `PATCH /medicines/:id`, `DELETE /medicines/:id`
- `GET /users`, `POST /users`
- `GET /orders`, `POST /orders`, `PATCH /orders/:id`, `DELETE /orders/:id`
- All endpoints are also aliased under `/api/*`.

## Render Notes

- Runs with `npm install` and `npm start` (`node server.js`).
- On Render Free Tier, idle services sleep after ~15 minutes of inactivity and use an ephemeral filesystem. Point a free uptime monitor (such as UptimeRobot) at `/health` every 5–10 minutes to keep the backend warm and preserve active `db.json` updates.
