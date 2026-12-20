# FOG MODE deployment guide (Render + Vercel)

This deploys the FastAPI backend on Render and the Next.js frontend on Vercel. It does **not** add AWS services.

## 1. Push this project to GitHub

Commit and push the contents of this folder to a GitHub repository. Do not commit `.env`, `.venv`, `node_modules`, `.next`, or local database files.

## 2. Deploy the backend on Render

1. Sign in to Render and choose **New → Blueprint**.
2. Connect the GitHub repository containing `render.yaml`.
3. Render should detect the `fog-mode-api` service.
4. For `FRONTEND_ORIGIN`, enter the Vercel site origin after creating the frontend (for example `https://your-app.vercel.app`, with no trailing slash). You can set it after the frontend is deployed.
5. Deploy. Copy the backend URL, e.g. `https://fog-mode-api.onrender.com`.
6. Check `https://YOUR-BACKEND-URL/health` and `https://YOUR-BACKEND-URL/docs`.

## 3. Deploy the frontend on Vercel

1. In Vercel choose **Add New → Project** and import the same GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Use the detected Next.js framework settings and `npm run build`.
4. Add environment variable `NEXT_PUBLIC_API_URL` with the backend URL, without a trailing slash. Example: `https://fog-mode-api.onrender.com`.
5. Deploy. Copy the Vercel origin.

## 4. Connect CORS

In Render, open the backend service's Environment settings and set `FRONTEND_ORIGIN` to the Vercel origin (for example `https://your-app.vercel.app`). Save and redeploy. If you use a Vercel preview domain, add each required origin as a comma-separated value.

## 5. Smoke test

- Open the Vercel site.
- Confirm the dashboard loads.
- Create a test journey and run analysis.
- Run one monitoring cycle.
- Confirm alerts/notifications appear as expected.
- Check the browser developer console for CORS or API errors.

## Important limitations

- Render's free web service uses an ephemeral filesystem. This configuration stores SQLite at `/tmp/fog_mode.db`; its data can be lost when the service restarts or redeploys. It is suitable for a temporary demo, not durable production storage.
- The local periodic worker is not automatically started by this web-service command. The `/monitor/run` endpoint runs a monitoring cycle when requested; do not claim scheduled monitoring is running in the cloud.
- Notifications are simulated/local outbox records, not real SMS, email, or SNS delivery. Train status and alternative train data are simulated, not live railway data.
- Free hosting may sleep when idle and the first request may take time to wake.
- This deployment uses Render and Vercel, not AWS. It does not satisfy a requirement for actual AWS service integration.
