# Vasool

[![Regression](https://github.com/PRIY4DH4RS4N-D/Vasool/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/PRIY4DH4RS4N-D/Vasool/actions/workflows/checks.yml)
**BrainBytes** · Build to Lead Challenge 2026–27 · Fintech & Digital Payments

Vasool helps small businesses spot a cash shortfall, decide which invoices to follow up on and see how each payment changes the forecast.

**[Open live demo](https://vasool-web.vercel.app/)** · [Demo walkthrough](docs/DEMO.md) · [Run locally](#run-locally) · [Technical docs](#technical-docs)

## Try the two-minute demo

Choose **Start Judge demo**. Kovai Electrical Supply owes ₹2,00,000 on 28 December. With ₹68,000 available and ₹80,000 expected, the business is **₹52,000 short**.

1. **Scan** the [sample invoice](round2_data/Vasool-OCR-KE-1042.pdf), check the figures and confirm Kurinji Pumps as the buyer.
2. **Compare** the predicted payment date with the bill deadline. Try an earlier collection in Digital Twin.
3. **Review** a reminder in English, Tamil or Hindi. Edit, approve and run it in the test inbox.
4. **Record** ₹32,000 and then ₹20,000 in the buyer simulator. Watch the shortage fall from **₹52,000 → ₹20,000 → ₹0**.

<details>
<summary>View the dashboard</summary>

![Vasool showing the funding breakdown, forecast and collection priorities](docs/dashboard.png)

</details>

> **Demo only.** Data and model benchmarks are synthetic. Payments and messages are simulated. The hosted demo uses a saved OCR extraction and temporary storage. Use fictional data only.

## Run locally

Use Python 3.11 in an activated virtual environment. Run these commands from the repository root for local PDF and image OCR.

```sh
python -m pip install -r requirements.txt -r requirements-ocr.txt
python -m waitress --call --listen=127.0.0.1:8220 --max-request-body-size=11000000 app:create_app
```

Open [localhost:8220](http://127.0.0.1:8220). The standard workspace also supports CSV imports, dated payables, partial receipts and early-payment discount comparisons.

<details>
<summary>Run the tests</summary>

```sh
python -m pip install playwright
python -m playwright install chromium
python -m unittest discover -s tests
python -m unittest discover -s tests -p browser.py
```

With the local server running, use `python -m tests.judge_browser` in another terminal to rehearse the owner and buyer workflow.

</details>

## Technical docs

Flask · SQLite · scikit-learn · RapidOCR · Apache ECharts

[Workspace guide](docs/WORKSPACE.md) · [Architecture](docs/SYSTEM_ARCHITECTURE.md) · [Forecast model](docs/MODEL.md) · [API](docs/API.md) · [Deployment](docs/DEPLOYMENT.md)
