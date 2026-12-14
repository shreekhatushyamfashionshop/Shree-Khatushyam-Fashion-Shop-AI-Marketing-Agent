SKF AI Marketing Agent — Updated Starter Project

इस ZIP में क्या है?
- frontend/: GitHub Pages पर रखी जा सकने वाली PWA website.
- backend/: Flask API, SQLite database, WhatsApp Cloud API integration, webhook.

हमारे तय 5 features:
1. Customer registration: Name + mobile + category.
2. Automatic Thank You + marketing permission request (approved WhatsApp template के जरिए).
3. Customer के OK reply पर consent status opted_in; STOP/UNSUBSCRIBE/BAND पर opted_out.
4. Category-wise customer database और CSV export.
5. Campaign में category चुनें, अपना text/image/video upload करें, eligible count देखें, approve करके category को भेजें.

महत्वपूर्ण सीमाएँ और जरूरी setup:
- यह ready-to-configure starter है, अभी live WhatsApp से connected नहीं है। केवल ZIP होने से messages नहीं जाएंगे।
- GitHub Pages सिर्फ frontend चलाता है। backend को अलग HTTPS hosting पर deploy करना होगा। Backend को persistent disk/database चाहिए; SQLite file को ephemeral hosting पर न रखें। Production में managed persistent disk या managed database configure करें.
- GitHub Pages URL को backend .env के CORS_ORIGINS में डालें.
- backend/.env.example को .env बनाकर secrets server environment में रखें। .env को GitHub पर upload न करें।
- Meta Business/WhatsApp Cloud API account, verified business/phone setup, billing, access token, webhook configuration और approved templates जरूरी हैं। Adult shop owner/parent को account, credentials और billing संभालनी चाहिए.
- OPTIN_TEMPLATE_NAME: approved Hindi template जिसमें धन्यवाद + marketing permission request हो और customer से OK reply माँगा जाए.
- TEXT_TEMPLATE_NAME: approved marketing template जिसमें BODY में एक {{1}} variable हो.
- IMAGE_TEMPLATE_NAME: approved marketing template जिसमें IMAGE header और BODY में एक {{1}} variable हो.
- VIDEO_TEMPLATE_NAME: approved marketing template जिसमें VIDEO header और BODY में एक {{1}} variable हो.
- Template names और language codes Meta में approved exact values से match होने चाहिए. Approval guaranteed नहीं है.
- Media header template type से match होना चाहिए. Image: JPG/PNG/WEBP; video: MP4, max 25 MB in this starter.
- First opt-in message एक approved template से जाता है; free-form message नहीं. OK reply webhook से track होगा.
- Promotional sending केवल opted-in customers को होती है. Opt-out के बाद customer future campaigns से exclude होगा.
- Campaign भेजने से पहले count + approval checkbox है. MAX_CAMPAIGN_RECIPIENTS default 250 है.
- API pricing/charges Meta की current pricing, message category, country, delivery rules और taxes पर निर्भर हैं. कोई fixed ₹1.02 rate इस code में hardcode नहीं है.
- Message sending sequential है. Rate delay कोई ban-evasion trick नहीं है और policy compliance की guarantee नहीं देता. Consent, quality, approved templates और Meta limits का पालन जरूरी है.
- Delivery status webhook से update होते हैं. Campaign summary शुरुआती send responses दिखाती है; delivery/read status webhook आने पर अपडेट होता है.
- Admin API token 8 घंटे में expire होता है. Use HTTPS only. Add stronger hosting/network controls before production.

LOCAL TEST:
1. Python 3.11+ install करें.
2. backend folder में: python -m venv .venv
3. Activate environment, फिर: pip install -r requirements.txt
4. .env.example की copy .env बनाएं और APP_SECRET_KEY, ADMIN_PASSWORD आदि भरें.
5. python app.py चलाएं.
6. frontend को GitHub Pages पर deploy करें या local static server से चलाएं.
7. Settings में backend URL और admin password भरकर connect करें.

DEPLOYMENT:
1. Existing GitHub repository में frontend/ folder की files को repository root में update करें (old index.html, app.js, style.css, manifest.webmanifest, sw.js, icon.svg replace करें).
2. backend/ को अलग private deployment/hosting में deploy करें.
3. Backend host पर persistent storage/database configure करें; environment variables set करें.
4. Meta webhook callback URL: https://YOUR-BACKEND-DOMAIN/webhook
5. Verify token वही रखें जो VERIFY_TOKEN में है; messages webhook field subscribe करें.
6. Templates approve होने और test number पर end-to-end test के बाद ही live campaigns enable करें.

SECURITY:
- Real customer data, Meta access token, OTP, app secret या passwords chat में share न करें.
- Customer data को सिर्फ आवश्यक उद्देश्य के लिए रखें; explicit opt-in का record रखें; opt-out तुरंत सम्मानित करें.
- यह starter code है, production security audit का विकल्प नहीं. Live deployment से पहले adult owner/developer से review कराएं.
