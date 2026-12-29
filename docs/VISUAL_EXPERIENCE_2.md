# Visual Experience 2
Flask, Jinja, local Inter variable and Lucide icons. Deep ink #080D16 and navy #101827 surfaces support tabular figures. Teal identifies expected balances and actions, amber the late scenario, blue the early path and red negative balances. CSS controls navigation, dialogs, form feedback and hover motion. Reduced motion disables transitions and ECharts animation.

The overview and Digital Twin use the visual.html component and static/visual.js. GET /twin?format=json&days=30 returns server-calculated daily paths, opening cash, forecast invoices and expenses. Steps preserve dated movements. The ribbon chart shows predicted receipts and obligations, the scatter plot shows eligible open invoices and potential gap coverage. The explanation panel uses those records directly. The customer dialog groups visible invoices by exact name.

Use Ctrl K for navigation. Arrow keys inspect dates. Use the chart legend to hide scenarios, Ctrl wheel to zoom and the slider to pan. On smaller screens panels stack and navigation wraps. Saved scenario inputs live in sessionStorage in the current tab. Use Save as new to duplicate. Compare paths refreshes the tabular report. Live edits update the chart before submission.

Photo on /product: CHUTTERSNAP, warehouse shelves, https://unsplash.com/photos/BNBA1h-NgdY under https://unsplash.com/license . Local file static/warehouse.jpg. Vendor licenses accompany the locally served libraries.

Verification: ten tests before and ten after, including expanded Chromium interactions at 1366 and 390 pixels. 820px smoke test covered reduced motion and the 90-day selector. See instance/overview-{width}.png and instance/twin-{width}.png after running tests/browser.py through unittest discovery.

Limits: the chart has a starting cash value and forecast paths only. No historical series or calibrated confidence band is available. Customer details reflect invoice data only. Explain forecast is deterministic. There is no conversational model. Dense flow labels may overlap. Saved scenarios do not sync across devices. Accessibility has not been independently audited.
