# Free public hosting on Vercel

This puts the app online in **public mode**: visitors bring their own Gemini API key, and nothing they
upload is saved on the server.

## What it costs you

Nothing. Gemini usage is billed to (or free for) each visitor's own key. Vercel's free Hobby plan has monthly
limits; if they are used up, the site pauses instead of sending you a bill. No Google Cloud project is used.

Vercel's Hobby plan is meant for personal projects. Check their terms before using it for a business.

## Deploy

1. Sign in at https://vercel.com with GitHub.
2. **Add New → Project**, and import this repository.
3. Leave the Root Directory as it is. `vercel.json` describes both parts (`frontend/` and `backend/`).
4. Add **no** environment variables. In particular, never add your own `GOOGLE_API_KEY`.
5. Press **Deploy**. Every later push to `main` updates the site.

## Where data goes

| Data | Where it is kept | Who else sees it |
|---|---|---|
| Gemini key | The visitor's browser (this tab, or this device if they tick "Remember") | Passes through the server in a header for each request; not saved or logged |
| PDFs | Not kept | Read by the server for one request |
| Text chunks and vectors | The visitor's browser (IndexedDB) | Sent to Gemini to be embedded; the closest chunks are sent with a question |
| Questions and purchase requests | The open page only | Sent to Gemini |
| Currency codes in an audit | Not kept | Sent to api.frankfurter.dev for the exchange rate |
| Server logs | Vercel, for a short time | Sizes, timings and error types only: no text, no keys |

With a free (unpaid) Gemini key, Google may use the submitted text to improve its products, and human reviewers may
read it. In the EEA, the UK and Switzerland, Google's terms allow public apps to use only paid (billing-enabled) keys.
The key dialog tells visitors both things. See the
[Gemini API terms](https://ai.google.dev/gemini-api/terms).

## Limits

- 4 MB per PDF (Vercel refuses larger requests), and 5 minutes per audit.
- An audit makes many Gemini calls. A free key can run out of its per-minute quota; wait a minute and retry.
