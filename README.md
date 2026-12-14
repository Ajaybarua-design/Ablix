# Ablix Consulting – Google Business Profile Auto-Post Scheduler

Ye system har roz aapke GBP Content Master File ke 30-day calendar se agla post banata hai, pehle aapse approval leta hai, aur approve hone par **11:00 AM IST** pe **Bangalore aur Raipur dono listings** pe post kar deta hai. Ye GitHub Actions pe free chalta hai.

## Roz kya hota hai

| Time (IST) | Kya hota hai |
|---|---|
| **9:00 AM** | Aaj ka draft banta hai: caption, branded image, button. Ye Telegram pe aata hai (aur GitHub pe ek *Issue* mein save hota hai). |
| Kabhi bhi | **Telegram pe image + caption aata hai. ✅ Approve button dabayein.** (`ok`/`skip` type karna, ya GitHub issue pe `approve` comment bhi chalta hai.) Caption badalna ho to ✏️ button se GitHub pe edit karein. |
| **11:00 AM** | Approved post dono locations pe publish ho jata hai, aur Telegram pe "posted ✅" aata hai. |
| 11 AM ke baad approve kiya | 20 minute ke andar post ho jata hai. |
| Approve nahi kiya | Agli subah 9 baje draft expire ho jata hai. Wo topic agle din fir aata hai, koi topic chhoot-ta nahi. |

**Commands** (Telegram buttons, Telegram pe type karke, ya GitHub issue comment):
- `approve` / `ok` / `yes` / `haan` → post karo
- `skip` / `no` → aaj nahi (topic agli baar aayega)
- `retry` → fail hua post dobara try karo
- `done` → aapne khud manually post kar diya (API approval se pehle kaam aata hai)

Har din post hota hai, Sunday bhi. Koi din chhodna ho to `config.json` → `skip_weekdays` mein likh dein, jaise `["Sunday"]`. Sirf repo owner (aur `approver_logins` mein diye log) hi approve kar sakte hain.

> GBP API approve hone tak bhi system chalta rahega: approve karne par wo aapko caption aur image dega taaki aap 1 minute mein manually post kar sakein, phir `done` likh dein.

---

## Setup (ek baar)

### Step 1: GitHub repo banayein
1. https://github.com/new pe jaakar repo banayein, jaise `ablix-gbp-scheduler`. **Public rakhein.** Google post ki image ek public URL se uthata hai, aur public repo mein Actions bhi unlimited free hain. Repo mein sirf wahi content hai jo waise bhi GBP pe public hoga. Saari keys GitHub *Secrets* mein rehti hain, jo kabhi dikhti nahi.
2. Is folder ki saari files repo mein upload karein (`.github` folder bhi).
3. Repo → **Settings → Actions → General → Workflow permissions** → *Read and write permissions* select karke Save karein.
4. Repo ke upar **Watch → All Activity** select karein taaki har draft ka email aaye.
5. Official logo `assets/ablix-logo.png` mein pehle se laga hai. Logo badalna ho to isi naam se nayi file upload kar dein.

Test: **Actions → Prepare daily GBP draft → Run workflow** (date blank chhodein). Ek issue ban jayega.

### Step 2: Telegram bot (draft + Approve button) — 5 minute
Roz ka draft Telegram pe image ke saath aayega, neeche **✅ Approve** aur **⏭️ Skip** buttons honge.

1. Phone mein Telegram kholkar **@BotFather** search karein (blue tick wala) aur `/newbot` bhejein.
2. Bot ka naam dein, jaise `Ablix GBP`, phir username dein jo `bot` pe khatam ho, jaise `ablix_gbp_bot`.
3. BotFather ek **token** dega (jaise `7412345678:AAH...`). Ise copy kar lein aur kisi ko na dein.
4. Apne naye bot ko kholkar **Start** dabayein aur `hi` bhej dein.
5. Browser mein ye kholein (TOKEN ki jagah apna token): `https://api.telegram.org/botTOKEN/getUpdates`
   Wahan `"chat":{"id":123456789` jaisa number dikhega. Yahi aapka **chat id** hai.
6. GitHub repo → **Settings → Secrets and variables → Actions → New repository secret**:
   - `TELEGRAM_BOT_TOKEN` = step 3 wala token
   - `TELEGRAM_CHAT_ID` = step 5 wala number

Bot sirf isi chat id ke button aur message maanta hai, koi aur approve nahi kar sakta.
Button dabane ke baad confirmation 20 minute ke andar aata hai (system har 20 minute check karta hai). 11 AM se pehle approve kiya to post 11 baje jayega.

**Email bhi chahiye (optional):** Gmail mein App Password banayein (Google Account → Security → 2-Step Verification → App passwords), phir secrets `SMTP_USER`, `SMTP_PASSWORD`, `NOTIFY_EMAIL` add karein.

### Step 3: Google Business Profile API access ke liye apply karein
Eligibility: profile **verified aur 60+ din active** hona chahiye, aur website business ko represent kare.

1. https://console.cloud.google.com pe naya project banayein (jaise "Ablix GBP"). Dashboard pe **Project number** note karein.
2. Form bharein: https://support.google.com/business/contact/api_default → **"Application for Basic API Access"** chunein, project number daalein. **Wahi email use karein jo dono Business Profiles ka owner/manager hai.**
3. Google ka email aane tak wait karein (aam taur pe kuch din se kuch hafte). Approval check karne ke liye Cloud Console → APIs → Quotas dekhein: 0 QPM ka matlab abhi pending hai, 300 QPM ka matlab approved.

### Step 4: Approval milne ke baad
1. Cloud Console → **APIs & Services → Library** mein ye enable karein:
   - My Business Account Management API
   - My Business Business Information API
   - Google My Business API (posts ke liye v4)
2. **OAuth consent screen**: External, app name "Ablix GBP Scheduler", apna email. Scope `.../auth/business.manage`. Phir **Publish app → In production** karein. *(Testing mode mein token 7 din mein expire ho jata hai.)*
3. **Credentials → Create credentials → OAuth client ID → Desktop app**. JSON download karke `client_secret.json` naam se save karein.
4. Apne computer pe (Python installed ho):
   ```
   pip install google-auth-oauthlib requests
   python scripts/get_refresh_token.py
   ```
   Browser khulega. Business Profile wale account se login karke Allow karein. Teen values print hongi.
5. GitHub Secrets mein add karein: `GBP_CLIENT_ID`, `GBP_CLIENT_SECRET`, `GBP_REFRESH_TOKEN`.
6. Location IDs nikalein:
   ```
   set GBP_CLIENT_ID=...   (Mac/Linux pe: export GBP_CLIENT_ID=...)
   set GBP_CLIENT_SECRET=...
   set GBP_REFRESH_TOKEN=...
   python scripts/gbp.py
   ```
   Output mein dono locations ke `account_id` aur `location_id` aayenge. Inhe `config.json` mein Bangalore aur Raipur ke saamne bhar dein.

Bas, ab posts automatic jaayengi.

---

## Customise

- **Caption / topics:** `content/calendar.json`. 30 din ke baad calendar fir Day 1 se shuru hota hai, isliye naya mahina shuru hone se pehle calendar update kar dein.
- **Apni image (AI ya real photo):** `images/custom/day-05.jpg` (day number ke hisaab se) upload karein. Ye branded image ki jagah use hogi. 1200×900 ya 1:1 size, 5 MB se kam.
- **Time badalna:** `config.json` → `publish_time`, **aur** `.github/workflows/publish.yml` mein cron (UTC mein hota hai: 11:00 IST = `30 5`). Draft time `draft.yml` mein hai (`30 3` = 9 AM IST).
- **Koi din skip karna hai:** `config.json` mein `"skip_weekdays": ["Sunday"]`.
- **Button:** har post mein `action` (`LEARN_MORE`, `BOOK`, `CALL`) aur `url`.

## Dhyan rakhein
- GitHub scheduled runs kabhi kabhi 5–20 minute late chalte hain, isliye post 11:00–11:20 ke beech jaayega.
- Caption mein phone number na daalein. Google aise posts reject kar sakta hai. Contact ke liye button hai.
- Day 21 (project experience) publish karne se pehle zaroor padh lein ki details public ke liye theek hain.
