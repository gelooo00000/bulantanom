# BulanTanom — Functional Test Cases

**Scope:** All modules — Farmer (Crop Recommendation, Plants, Assessment, Harvest & Loss, Dashboard), Sign-in, Notifications, Admin, LGU Officer, Reports
**Prepared:** 2026-09-26 · **Updated:** 2026-12-01

**Test accounts needed**

| Account | Purpose |
|---|---|
| Farmer A (approved) | Main tester |
| Farmer B (approved) | Checks that one farmer cannot see another farmer's data |
| Farmer C (pending, not yet approved) | Checks that unapproved accounts are blocked |
| Farmer D (suspended by Admin) | Checks that suspended accounts are blocked |
| Farmer E (invited, has not set a password yet) | Checks the invite / set-password flow |
| LGU Officer | Checks that officers can see records but cannot submit them |
| Admin | Account management, Harvest Outcomes, Detailed Reports |

**Tools:** a normal browser, a second browser (or incognito window) to act as a "new device", the tester's email inbox, and an API client (Postman) for the API-only cases.

**Status values:** Pass / Fail / Blocked. Fill in *Actual Result* and *Status* while you test.

---

## 1. Crop Recommendation (Soil Detector → AI Crop Advice)

Page: **Farmer → Crop Recommendation** (`/farmer/soil-recommendation`)

**Valid reading set used below ("Set V"):**
Temperature 28.5 °C · Moisture 45 % · Conductivity 850 µS/cm · pH 6.5 · Nitrogen 120 mg/kg · Phosphorus 45 mg/kg · Potassium 180 mg/kg

| ID | Test Scenario | Pre-condition | Test Steps | Test Data | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| CR-01 | Get a crop recommendation with all valid readings | Logged in as Farmer A, AI is online | 1. Open Crop Recommendation<br>2. Enter all 8 readings<br>3. Click Submit | Set V, Notes: "Dries out quickly after noon" | A loading/"analyzing" screen shows, then the result shows six sections: Suitable Fruits, Suitable Vegetables, Other Suitable Crops, Fertilizer Recommendations, Soil Improvement & Watering, Important Warnings. Each crop shows its emoji, name and a reason that refers to the readings. | | |
| CR-02 | Notes are optional | Farmer A | Submit Set V with Notes left blank | Set V, Notes: (empty) | Recommendation is generated normally. | | |
| CR-03 | A reading is left blank | Farmer A | Clear one reading (e.g. pH) and submit | Set V without pH | Not submitted. pH field shows "This reading is required." Other fields keep their values. | | |
| CR-04 | All readings left blank | Farmer A | Click Submit on an empty form | (none) | Not submitted. Every one of the 8 fields shows "This reading is required." | | |
| CR-05 | pH above the limit | Farmer A | Enter pH 11, rest valid, submit | pH = 11 | Rejected. pH field: "Must be between 3 and 10 pH - outside what the soil detector can report." | | |
| CR-06 | pH below the limit | Farmer A | Enter pH 2.5, submit | pH = 2.5 | Rejected with the pH range message. | | |
| CR-07 | Temperature out of range | Farmer A | Enter temperature 90, submit | Temp = 90 | Rejected: "Must be between -40 and 80 °C …" | | |
| CR-08 | Moisture out of range | Farmer A | Enter moisture 120, submit | Moisture = 120 | Rejected: "Must be between 0 and 100 % …" | | |
| CR-09 | Conductivity out of range | Farmer A | Enter conductivity 25000, submit | Conductivity = 25000 | Rejected: "Must be between 0 and 20000 µS/cm …" | | |
| CR-10 | Nitrogen / Phosphorus / Potassium at 0 | Farmer A | Enter N = 0, submit. Repeat for P and K | N/P/K = 0 | Rejected: "Must be between 1 and 1999 mg/kg …" | | |
| CR-11 | Nitrogen / Phosphorus / Potassium too high | Farmer A | Enter N = 2000, submit. Repeat for P and K | N/P/K = 2000 | Rejected with the 1–1999 mg/kg message. | | |
| CR-12 | No Soil Fertility field | Farmer A | Open Crop Recommendation | – | Only the seven readings the Arduino sensor reports are shown; there is no Soil Fertility field. | | |
| CR-13 | Boundary values are accepted | Farmer A | Submit readings exactly on the limits | Temp -40 / 80, Moisture 0 / 100, pH 3 / 10, N/P/K 1 / 1999, Conductivity 0 / 20000 | Accepted (no range error) for every boundary value. | | |
| CR-14 | Notes too long | Farmer A | Paste more than 2000 characters into Notes, submit | 2001 characters | Rejected: "Please keep additional soil information under 2000 characters." | | |
| CR-15 | Recommended crops come only from the catalog | CR-01 done | Look at every crop in the three crop sections | Result of CR-01 | Every crop is one that exists in the Add Plant crop list and has an emoji. No crop appears in more than one section. | | |
| CR-16 | Different soil gives different advice | CR-01 done | Submit a clearly different reading set | Temp 33, Moisture 12, Conductivity 150, pH 4.8, N 15, P 8, K 30 | Recommended crops and warnings differ from CR-01 and refer to the low pH / dry soil / low nutrients. | | |
| CR-17 | AI is unavailable | Farmer A; turn off internet on the server or remove `GEMINI_API_KEY` | Submit Set V | Set V | Readings are still **saved**. Page shows "AI recommendation is temporarily unavailable." with a **Try Again** button. The entry appears in history as not analyzed. | | |
| CR-18 | Try Again after a failed analysis | CR-17 done, AI back online | Click **Try Again** | Saved record from CR-17 | The same readings are analyzed (not re-typed) and the six-section result appears. | | |
| CR-19 | Try Again on an already-analyzed record | CR-01 done | Call Try Again / reanalyze on the CR-01 record | Record from CR-01 | Same result is returned unchanged; no new AI call is made. | | |
| CR-20 | Save without analyzing ("Back to Dashboard") | Farmer A | Enter Set V, click Back to Dashboard | Set V | Readings are saved with no AI result, marked "not analyzed" in history. A notification is created. | | |
| CR-21 | Double-click Back does not duplicate | Farmer A | Enter Set V, double-click Back quickly | Set V | Only **one** record is saved. | | |
| CR-22 | Re-open a past result | At least 2 saved records | Pick an older record from the history dropdown | — | The saved result shows instantly with its original readings; nothing is re-analyzed. | | |
| CR-23 | Latest result loads on page open | CR-01 done | Refresh the page / log out and back in | — | The most recent recommendation is shown automatically. | | |
| CR-24 | First-time farmer has no history | New approved farmer with no records | Open Crop Recommendation | — | Empty form is shown; no error. | | |
| CR-25 | Warning notification for concerning readings | Farmer A | Submit a concerning set (e.g. pH 4.0) | pH 4.0, rest of Set V | Result is shown and the notification bell shows a soil warning. | | |
| CR-26 | Unapproved farmer is blocked | Logged in as Farmer C (pending) | Try to open/submit Crop Recommendation | Set V | Access is denied (403). Nothing is saved. | | |
| CR-27 | Farmer cannot open another farmer's record | Farmer B has a saved record, ID known | As Farmer A, open `/api/farmer/soil-recommendations/{B's id}/` | B's record ID | 404 Not Found. B's readings are not shown. | | |
| CR-28 | LGU Officer can view but not submit | Logged in as LGU Officer | 1. Open LGU → Farmers → Farmer A<br>2. Try POST to `/api/farmer/soil-recommendations/` | Set V | 1. Farmer A's crop recommendation count includes the CR-01 record.<br>2. POST is denied (403). | | |
| CR-29 | AI fields cannot be injected | Farmer A, API client (Postman) | POST Set V plus `"suitable_fruits": [{"name":"Fake"}]`, `"ai_generated": true` | Set V + extra fields | Extra fields are ignored. The result comes from the AI only (or is marked not analyzed). | | |

---

## 2. Add Plant

Page: **Farmer → My Plants → Add Plant** (`/farmer/plants/new`)

Reference crop data (from the catalog):
- **Tomato:** grows 85 days, harvest window 30 days, preferred planting Feb–May
- **Corn → Sweet Corn variety:** grows 75 days, harvest window 14 days

| ID | Test Scenario | Pre-condition | Test Steps | Test Data | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| AP-01 | Add a plant successfully | Logged in as Farmer A | 1. Click Add Plant<br>2. Choose Tomato<br>3. Pick a planting date<br>4. Click Continue<br>5. Review and click Add Plant / Save | Crop: Tomato, Date: today | Progress steps show ("Preparing crop information", "Calculating harvest window", "Generating growing guidance"). Review screen shows the harvest window and growing guidance. After saving, you are taken to the new plant's page. "Plant added" notification appears. | | |
| AP-02 | Harvest window is calculated correctly | Farmer A | Add Tomato with a fixed date | Tomato, 2026-10-01 | Expected harvest: **2026-12-25 to 2027-01-24** (85 days + 30-day window). Same dates show on the review screen and on the saved plant. | | |
| AP-03 | Variety changes the harvest window | Farmer A | Choose Corn, then variety Sweet Corn, date 2026-10-01 | Corn / Sweet Corn, 2026-10-01 | Expected harvest: **2026-12-15 to 2026-12-29** (75 + 14 days). Plant name shows "Sweet Corn". | | |
| AP-04 | No crop selected | Farmer A | Leave crop empty, pick a date, click Continue | Date only | Not submitted. Error: "Please select a valid crop." | | |
| AP-05 | No planting date | Farmer A | Pick a crop, leave date empty, click Continue | Crop only | Not submitted. Error: "Please select a valid planting date." | | |
| AP-06 | Planting date in the past (form) | Farmer A | Pick a crop and yesterday's date, click Continue | Date: yesterday | Not submitted. Error: "Please pick today or a later planting date." | | |
| AP-07 | Future planting date (planned plant) | Farmer A | Add Tomato with a date 10 days from today | Date: today + 10 | Plant is saved and marked **Planned**. Its assessment is locked until the planting date. | | |
| AP-08 | Out-of-season planting note | Farmer A | Choose Tomato with an October date | Tomato, 2026-10-01 | A season note shows that October is outside the recommended planting window (Feb–May), with the reason/risk. Saving is still allowed. | | |
| AP-09 | In-season planting | Farmer A | Choose Tomato with a March date | Tomato, 2027-03-01 | No out-of-season warning; note shows it is within the preferred window. | | |
| AP-10 | Duplicate plant warning | Farmer A already has Tomato planted 2026-10-01 | Add Tomato again with 2026-10-01 | Tomato, 2026-10-01 | Warning: "You already recorded Tomato planted on this date. Add another only if this is a separate planting." Farmer can still save. | | |
| AP-11 | Search crop by local name | Farmer A | Type a local name in the crop search | "kamatis" | Tomato (Native / Kamatis) appears in the results. | | |
| AP-12 | In-season crops are recommended first | Farmer A | Open the crop picker | — | Crops suited to the current month are listed first / marked recommended. | | |
| AP-13 | Crop list fails to load | Stop the backend, open Add Plant | — | — | Error message with a **Try Again** button. Clicking it after the backend is back loads the list. | | |
| AP-14 | Crop guidance AI unavailable | Remove `GEMINI_API_KEY` or cut internet on server | Add Tomato, click Continue | Tomato, today | Harvest window still shows (it is calculated, not AI). Guidance shows as temporarily unavailable. Farmer can still save the plant. | | |
| AP-15 | Variety from a different crop (API) | Farmer A, API client | POST `/api/farmer/plants/` with `crop_id: "tomato"`, `variant_id: "corn-sweet"` | — | 400: "That variety does not belong to the selected crop." Nothing saved. | | |
| AP-16 | Invalid / very old date (API) | Farmer A, API client | POST with `planting_date: "1900-01-01"`, then `"2026-02-31"` | — | 1900 → "Please enter a more recent planting date." 2026-02-31 → date format error. Nothing saved. | | |
| AP-17 | Invalid crop (API) | Farmer A, API client | POST with `crop_id: "not-a-crop"` | — | 400 error on `crop_id`. Nothing saved. | | |
| AP-18 | Edit planting date recalculates harvest | Plant from AP-02 exists | Change its planting date to 2026-10-11 | Tomato, 2026-10-11 | Harvest window moves 10 days later: 2027-01-04 to 2027-02-03. | | |
| AP-19 | Plant appears in My Plants and Dashboard | AP-01 done | Open My Plants and Dashboard | — | New plant is listed with crop emoji, name, planting date, age, status "Growing" and expected harvest. | | |
| AP-20 | Farmer cannot see another farmer's plant | Farmer B has a plant, ID known | As Farmer A, open `/farmer/plants/{B's id}` | B's plant ID | "Not found" (404). Farmer B's plant does not appear in Farmer A's list. | | |
| AP-21 | Cannot add a plant for another farmer | Farmer A, API client | POST a valid plant with `"farmer": <Farmer B's id>` | — | Plant is created under **Farmer A**; the `farmer` field is ignored. | | |
| AP-22 | LGU Officer cannot add plants | Logged in as LGU Officer | POST to `/api/farmer/plants/` | Valid plant | Denied (403). | | |

---

## 3. Plant Assessment (Weekly Check + AI Risk Reading)

Page: **Farmer → My Plants → (plant) → Assessment** (`/farmer/plants/{id}/assessment`)

**Rules being tested:** first assessment opens 7 days after planting · one assessment per plant every 7 days · a photo of the actual crop is required · photo must be JPEG/PNG under 5 MB.

**Required fields:** Growth condition, Health condition, Leaf condition, Watering frequency, Photo.
**Optional fields:** Plant height, Flowering, Fruiting, Soil moisture, Pest, Disease, Environment, Notes.

| ID | Test Scenario | Pre-condition | Test Steps | Test Data | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| AS-01 | Plant too young to assess | Plant planted 3 days ago | Open its Assessment page | — | Assessment is locked. Message says the first assessment opens on (planting date + 7 days). API POST returns 409: "This plant was only just planted. Its first assessment opens on …" | | |
| AS-02 | Planned plant cannot be assessed | Plant with a future planting date | Open its Assessment page | — | Locked. Message says it is planned and can be assessed from the planting date. API POST returns 409. | | |
| AS-03 | Eligible plant shows the form | Plant planted 7+ days ago, never assessed | Open its Assessment page | — | Form is enabled. | | |
| AS-04 | Submit a complete assessment | AS-03 plant | 1. Fill required + optional fields<br>2. Upload a clear photo of the plant<br>3. Submit | Height 35 cm, Growth: As expected, Health: Healthy, Leaf: Healthy green leaves, Watering: Every other day, Soil: Moist, Photo: tomato plant (JPG, 2 MB) | Photo is checked first ("verifying"), then the risk result shows: risk level (Low / Medium / High / Too early to tell), summary, expected vs observed, risk factors, recommended actions, monitoring advice and next assessment date. Saved in the plant's history. | | |
| AS-05 | Submit button disabled when required fields are missing | AS-03 plant | Leave each required field empty in turn (Growth, Health, Leaf, Watering, Photo) | — | Submit stays disabled until all required fields and a photo are provided. | | |
| AS-06 | No photo (API) | AS-03 plant, API client | POST the assessment without `evidence_image` | Required fields only | 400: "A plant photo is required so the evidence can be verified." Nothing saved. | | |
| AS-07 | Photo shows the wrong crop | AS-03 tomato plant | Upload a photo of a banana tree / a person / a blank wall, submit | Wrong-subject photo | Photo is **rejected** with the reason. Assessment is **not** saved. The form keeps everything else that was typed so the farmer can replace the photo. | | |
| AS-08 | Photo too large | AS-03 plant | Upload a 6 MB JPG | 6 MB JPG | Rejected: "Image is too large. Please upload a photo under 5MB." | | |
| AS-09 | Wrong file type | AS-03 plant | Upload a GIF, a PDF, and an SVG renamed to `.jpg` | Non-image files | Rejected: "Only JPEG and PNG photos are accepted." or "That file could not be read as a valid image." | | |
| AS-10 | PNG photo is accepted | AS-03 plant | Submit with a valid PNG of the plant | PNG, 1 MB | Accepted like a JPG. | | |
| AS-11 | Unrealistic plant height | AS-03 plant | Enter height -5, then 6000, submit | -5 / 6000 cm | Rejected: "Please enter a realistic plant height in cm." | | |
| AS-12 | Second assessment in the same week | AS-04 done today | Try to assess the same plant again | — | Locked. Message: "You have already completed this week's assessment for this plant. The next one is available on (today + 7)." API returns 409. | | |
| AS-13 | Assessment opens again after 7 days | AS-04 done 7 days ago | Open the Assessment page and submit | Valid data + photo | Accepted. Plant history now shows both assessments, newest first; the trend chart shows both readings. | | |
| AS-14 | Plant age is calculated by the system | AS-03 plant, API client | POST a valid assessment with `plant_age_days: 999` | — | Saved age equals today minus planting date; the 999 is ignored. | | |
| AS-15 | Early-stage healthy plant | Plant 8–14 days old, no problems reported | Submit with Healthy / As expected, clear seedling photo | — | Risk result may be **"Too early to tell"** (Inconclusive) with a reason, instead of a guessed Low. | | |
| AS-16 | Early-stage plant with a real problem | Plant 8–14 days old | Submit with Leaf: Wilting, Pest: "Aphids under the leaves", matching photo | — | A real risk level (Medium or High) is given, **not** "Too early to tell". | | |
| AS-17 | Unhealthy plant | Plant 30+ days old | Submit with Growth: Stunted, Health: Unhealthy, Leaf: Spots or lesions, Disease: "Brown spots spreading", matching photo | — | Risk level is Medium or High, with risk factors, possible causes and recommended actions filled in. | | |
| AS-18 | Photo doesn't match plant age | Plant 8 days old | Submit with a photo of a fully grown plant with ripe fruit (same crop) | — | Result is "Too early to tell" with a planting-date mismatch notice asking the farmer to check the date or photo — **not** High risk. | | |
| AS-19 | Photo check service is down | Remove `GEMINI_API_KEY` / cut server internet | Submit a valid assessment | Valid data + photo | Error: "Plant evidence could not be verified right now. Please try again in a moment." (503). Nothing saved. | | |
| AS-20 | Risk AI fails after photo is accepted | Photo verified but risk AI fails (e.g. quota reached) | Submit a valid assessment | Valid data + photo | Assessment **is saved**, risk shows as failed with no level (never a fake Low/Medium/High). A retry/re-analyze option is shown. | | |
| AS-21 | Re-analyze a failed risk reading | AS-20 done, AI back online | Click re-analyze / Try Again | — | Risk reading is generated from the saved answers and photo. The answers cannot be edited in this step. | | |
| AS-22 | Re-analyze a completed reading | AS-04 done | Call re-analyze on it | — | Returned unchanged; no new AI call. | | |
| AS-23 | View a past assessment | AS-04 done | Open Assessments → pick the record | — | Shows all answers, the photo, the verified-evidence badge and the full risk result. | | |
| AS-24 | Farmer cannot view another farmer's assessment or photo | Farmer B has an assessment, ID known | As Farmer A open `/api/farmer/assessments/{id}/` and `/api/farmer/assessments/{id}/evidence/` | B's assessment ID | 404 on both. | | |
| AS-25 | Farmer cannot assess another farmer's plant | Farmer B's plant ID known | As Farmer A POST to `/api/farmer/plants/{B's id}/assessments/` | Valid data | 404. Nothing saved. | | |
| AS-26 | Notifications after assessment | AS-04 done | Open the notification bell | — | Notifications for "assessment submitted" and "risk evaluated". If the level changed from last week, a "risk level changed" notification too. | | |
| AS-27 | High-risk plant reaches the LGU | AS-17 gave High | Log in as LGU Officer → High Risk / Risks | — | Farmer A's plant is listed as High risk with the assessment details and photo. | | |
| AS-28 | Changing the device clock doesn't unlock early | AS-04 done today | Set the computer's date 8 days ahead, reload, try to submit | — | Still locked (409). Eligibility comes from the server date, not the browser. | | |

---

## 4. Farmer Invite, Sign-in and Sessions

Pages: **Set Password** (`/set-password`, from the invite email) · **Login** (`/login`) · **Forgot Password** (`/forgot-password`)

**Rules being tested:** Farmers cannot sign themselves up; an Admin creates the account and the Farmer sets a password from the emailed link · password must be 8+ characters, not common, not all numbers, not too close to the name/email · a sign-in from a new browser asks for a 6-digit email code (Farmers and LGU Officers only, not Admins) · codes last 10 minutes, 5 wrong tries locks the code, a new code can be requested after 60 seconds · a trusted browser is remembered for 30 days · one account = one active session.

| ID | Test Scenario | Pre-condition | Test Steps | Test Data | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| AU-01 | Sign-up page redirects to login | — | Open `/signup` | — | Redirected to the Farmer login (`/login?role=farmer`). There is no self-registration form. | | |
| AU-02 | Invited farmer sets a password | Farmer E received the invite email | 1. Open the link in the email<br>2. Enter a valid password twice<br>3. Submit | Password: `Bulan2026!tanom` | Page greets Farmer E by first name and shows their email. After submit: "Your password is set. Sign in with your email and new password." | | |
| AU-03 | First sign-in after setting the password | AU-02 done, same browser | Sign in as Farmer E | Email + password from AU-02 | Signed in straight to the Farmer dashboard; **no** new-device code is asked (this browser already proved the inbox). Farmer E gets a welcome notification and welcome email. | | |
| AU-04 | Invite link used twice | AU-02 done | Open the same invite link again | — | "This link has expired or was already used. Ask your administrator to send you a new one." | | |
| AU-05 | Invite link tampered / incomplete | — | Change a few characters of the link's token, then remove the token entirely | — | Tampered: same "expired or was already used" message. Missing parts: "This link is incomplete. Open it again from your email." | | |
| AU-06 | Passwords do not match | Valid invite link | Enter two different passwords | `Bulan2026!tanom` / `Bulan2026!tanoM` | Not saved. "Passwords don't match." | | |
| AU-07 | Weak passwords are rejected | Valid invite link | Try each password in turn | `abc12` · `password123` · `12345678901` · Farmer's own email | Each is rejected with the reason (too short / too common / entirely numeric / too similar). Link still works afterwards. | | |
| AU-08 | Farmer login with correct details | Farmer A, trusted browser | Choose Farmer, enter email and password, Sign in | Farmer A | "Preparing your dashboard…" then the Farmer dashboard. | | |
| AU-09 | Wrong password / unknown email | — | 1. Farmer A with wrong password<br>2. An email that has no account | — | Both show the **same** message: "Invalid email or password." (does not reveal which accounts exist) | | |
| AU-10 | Email is not case-sensitive | Farmer A | Sign in with the email in capitals and with spaces around it | `  FARMERA@EXAMPLE.COM ` | Signs in normally. | | |
| AU-11 | Wrong role selected | Farmer A | Choose **LGU Officer**, enter Farmer A's correct email and password | — | Not signed in: "This account is not registered for this sign-in option. Use the sign-in option for your role." Same check for an Officer on the Farmer option and the Admin sign-in. | | |
| AU-12 | Suspended account cannot sign in | Farmer D | Sign in with correct details | — | "Your account has been suspended. Please contact the administrator." | | |
| AU-13 | Rejected / pending account cannot sign in | A rejected and a pending farmer (if any exist) | Sign in with correct details | — | Rejected: "Your account registration was not approved. Please contact the administrator." Pending: "Your account is still waiting for administrator approval." | | |
| AU-14 | New device asks for a code | Farmer A, never signed in on this browser (use incognito) | Sign in | — | Not signed in yet. "You are signing in on a new device. To make sure it is you, we sent a 6-digit code to (email)." A code email arrives. | | |
| AU-15 | Correct device code | AU-14 | Type the 6-digit code from the email | Code from email | Signed in to the dashboard. Signing in again from this browser later does **not** ask for a code (trusted for 30 days). | | |
| AU-16 | Wrong device code | AU-14 | Type a wrong code | `000000` | "That code is not correct. Check the email we sent and try again." | | |
| AU-17 | Too many wrong codes | AU-14 | Type a wrong code 5 times, then the correct one | — | After the 5th wrong try: "Too many wrong codes. Tap "Resend code" to get a new one." The old correct code no longer works. | | |
| AU-18 | Expired code | AU-14, wait more than 10 minutes | Type the code from the email | — | "That code has expired. Tap "Resend code" to get a new one." | | |
| AU-19 | Resend code too soon | AU-14 | Click Resend code immediately, then again after 60 s | — | Immediately: button is disabled / "Please wait N seconds before asking for another code." After 60 s: "We sent a new code to (email)." and a new email arrives. | | |
| AU-20 | Admin is never asked for a device code | Admin, new browser | Sign in as Admin | — | Goes straight to the Admin Console; no code step. | | |
| AU-21 | Too many sign-in attempts | — | Try 6 wrong passwords for the same email within one minute | — | 6th attempt: "Too many sign-in attempts. Please wait 1 minute and try again." Works again after waiting. | | |
| AU-22 | Signing in elsewhere signs out the first device | Farmer A signed in on Browser 1 | Sign in as Farmer A on Browser 2, then use Browser 1 | — | Browser 2 works. Browser 1 is sent back to login with: "You were signed out because this account signed in on another device." | | |
| AU-23 | Logout | Farmer A signed in | Click Log out, then press the browser Back button / open `/farmer/dashboard` | — | Returned to login. Protected pages cannot be opened again without signing in. | | |
| AU-24 | Session survives a page refresh | Farmer A signed in | Refresh the page / close and reopen the tab | — | Still signed in (session is restored by the refresh cookie). | | |
| AU-25 | Suspension takes effect immediately | Farmer A signed in; Admin suspends Farmer A | Farmer A clicks any page | — | Farmer A loses access at the next action (does not wait for the token to expire). | | |
| AU-26 | Pages are protected by role | Signed in as Farmer A | Open `/lgu/dashboard` and `/admin` | — | Farmer cannot see LGU or Admin pages (redirected / access denied). Same check: Officer opening `/farmer/...` and `/admin`. | | |
| AU-27 | Forgot password – request a code | Farmer A | 1. Open Forgot Password<br>2. Enter Farmer A's email | — | "If (email) has an account, we sent it a 6-digit code." Code email arrives. | | |
| AU-28 | Forgot password – unknown email | — | Enter an email with no account | `nobody@example.com` | Same message as AU-27 (does not reveal that the account doesn't exist). No email is sent. | | |
| AU-29 | Forgot password – reset with the code | AU-27 | Enter the code and a new valid password twice | Code + `NewBulan2026!` | "Your password has been changed. Please sign in." Old password no longer works; new one does. A "password changed" email is sent. | | |
| AU-30 | Forgot password – wrong code / weak password | AU-27 | 1. Wrong code<br>2. Right code with `12345678` | — | 1. "That code is not correct…" 2. Password rejected with the reason. Password is unchanged. | | |

---

## 5. Admin – Account Management

Page: **Admin → Account Management** (`/admin`)

| ID | Test Scenario | Pre-condition | Test Steps | Test Data | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| AD-01 | Admin login | Admin account | Sign in on the Admin option | Admin | Admin Console opens with the account list and dashboard counts (farmers by status, approved officers). | | |
| AD-02 | Create a farmer account | Admin | 1. Click Create Farmer<br>2. Fill in the form<br>3. Save | First: Juan, Last: Dela Cruz, Email: new address, Gender: Male | Account is created as **Approved** with no password yet. An invite email with a set-password link is sent. Farmer appears in the list. | | |
| AD-03 | Last name is optional for farmers | Admin | Create a farmer with no last name | First: Maria, Last: (empty) | Created successfully. | | |
| AD-04 | Duplicate email | Farmer A exists | Create a farmer using Farmer A's email (different capitals) | `FarmerA@Example.com` | Not created: "An account with this email already exists." | | |
| AD-05 | Email typo is caught | Admin | Create a farmer with a misspelled domain | `juan@gmial.com` | Not created: "Did you mean juan@gmail.com? Check the email address for typos." | | |
| AD-06 | Email domain that does not exist | Admin | Create a farmer with a made-up domain | `juan@no-such-domain-xyz.ph` | Not created: "This email address could not be found. Check it for typos…" | | |
| AD-07 | Invalid names | Admin | Try each first name | (empty) · `J` · `12345` · `asdfghjkl` · 51 letters | (empty) → "First name is required." · `J` → "First name must have at least 2 letters." · numbers/gibberish → "First name does not look like a real name." · 51 letters → "First name must be 50 characters or fewer." | | |
| AD-08 | Invite email cannot be sent | Brevo SMTP misconfigured / offline | Create a farmer | Valid data | "Could not send the invite." Nothing is saved, so the Admin can retry once email works. | | |
| AD-09 | Resend an invite | Farmer E (has not set a password) | Click Resend invite on Farmer E | — | "A new invite was sent to (email)." New link works; the older link no longer does. | | |
| AD-10 | Resend invite to a farmer who already has a password | Farmer A | Call Resend invite on Farmer A | — | "This farmer has already set a password." | | |
| AD-11 | Create an LGU Officer | Admin | Click Create Officer, fill in all fields with a password | First, Last, Email, Password `Officer2026!` | Officer is created **Approved** and can sign in on the LGU option. A welcome email is sent. | | |
| AD-12 | Officer requires last name and strong password | Admin | Create an officer with no last name, then with password `1234` | — | Rejected: "Last name is required." / "Password must be at least 8 characters." | | |
| AD-13 | Suspend a farmer | Farmer A approved | Click Suspend on Farmer A, confirm | — | Confirmation says they lose access immediately and records are kept. Status becomes **Suspended**; Farmer A gets an email and cannot sign in (see AU-12). Their plants and history are kept. | | |
| AD-14 | Reactivate a suspended farmer | AD-13 done | Click Approve / Reactivate on Farmer A | — | Status back to **Approved**; Farmer A can sign in again and sees all old records. Reactivation email sent. | | |
| AD-15 | Invalid status change | Farmer A approved | Call Approve on Farmer A again (API) / Reject an approved farmer | — | 400: "Cannot change an account from Approved to Approved." / "…from Approved to Rejected." | | |
| AD-16 | Suspend and reactivate an officer | LGU Officer approved | Suspend, then Reactivate | — | Officer cannot sign in while suspended; can sign in again after reactivation. | | |
| AD-17 | Farmer action pointed at an officer (API) | Officer ID known | PATCH `/api/admin/farmers/{officer id}/suspend/` | — | 404: "Farmer account not found." The officer is unchanged. | | |
| AD-18 | Delete an account with no records | A farmer with no plants / assessments / soil records | Click Delete, confirm | — | "(email) has been deleted." Account disappears from the list. | | |
| AD-19 | Delete an account that has farm records | Farmer A with plants | Click Delete | — | Warning that the account AND everything it owns will be permanently deleted, with the counts of plants, assessments and crop recommendations. Delete only proceeds after the Admin types the account's email. | | |
| AD-20 | Delete with records without confirming (API) | Farmer A with plants | DELETE `/api/admin/accounts/{A id}/` without `?include_records=true` | — | 409: "This account has farm records…" with the counts. Nothing is deleted. | | |
| AD-21 | Admin cannot delete themselves or another admin | Admin | DELETE own account ID; DELETE another admin's ID | — | "Your current administrator account cannot be deleted." / "Administrator accounts cannot be deleted from here." (403) | | |
| AD-22 | Set a user's gender | Farmer A | Change gender to Female | `FEMALE` | Saved and shown in the list. Admin accounts cannot be changed this way (404). | | |
| AD-23 | Filter and search accounts | Several accounts exist | Switch role tabs (Farmer / LGU Officer), filter by status, search by name | Search: "Dela" | Only matching accounts show. No match → "Try a different name or clear the search." | | |
| AD-24 | Online status | Farmer A signed in and active | Look at Farmer A in the list | — | Shown as online ("Signed in and active in the last few minutes"). After logging out, shown offline. | | |
| AD-25 | Non-admins cannot use admin features | Signed in as Farmer A, then as LGU Officer | GET `/api/admin/users/`, POST `/api/admin/farmers/` | — | 403 for both roles. | | |

---

## 6. Harvest and Plant Loss (Farmer)

Pages: **Farmer → Harvest** (`/farmer/harvest`) · **My Plants → (plant)**

**Rules being tested:** a plant can only be marked harvested through the harvest report, and lost through the loss report · either can be undone within 24 hours · harvest timing (Early / On time / Late) is worked out from the expected harvest window, not typed by the farmer.

| ID | Test Scenario | Pre-condition | Test Steps | Test Data | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| HV-01 | Mark a plant harvested | Farmer A has a growing plant | 1. Open Harvest, pick the plant<br>2. Fill in the harvest report<br>3. Submit | Quality: Good, Health: Healthy, Advice helped: Yes, Amount: 12 kg, photo (JPG), Notes: "Sold at the market" | Plant becomes **Harvested**. Report shows the answers plus system facts: days to harvest, expected days, timing, number of assessments, highest risk. A "plant harvested" notification appears. | | |
| HV-02 | Required harvest answers | Growing plant | Submit with each of Quality / Health / Advice helped left empty | — | Not saved: "Please choose the quality of the harvest." / "Please choose how healthy the plant was." / "Please say whether the advice helped." | | |
| HV-03 | Amount without a unit | Growing plant | Enter amount 5 but no unit | 5, unit: (none) | Not saved: "Please choose kg, pieces or sacks." | | |
| HV-04 | Amount must be positive | Growing plant | Enter amount 0, then -3 | 0 / -3 | Rejected (amount must be at least 0.01). | | |
| HV-05 | Optional fields can be skipped | Growing plant | Submit only the three required answers | — | Saved. Amount, photo and notes show as empty. | | |
| HV-06 | Harvest timing is calculated | Tomato planted 2026-10-01 (window 2026-12-25 – 2027-01-24) | Harvest it on a date before / inside / after the window (adjust the planting date to simulate) | — | Before 12-25 → **Early**; inside the window → **On time**; after 01-24 → **Late**. | | |
| HV-07 | Planned plant cannot be harvested | Plant with a future planting date | Try to harvest it | — | "This plant is not in the ground yet." | | |
| HV-08 | Plant already harvested | HV-01 done | Try to harvest or mark lost again (API) | — | 409: "This plant is already harvested or lost." | | |
| HV-09 | Status cannot be set to Harvested directly (API) | Growing plant | PATCH `/api/farmer/plants/{id}/` with `"status": "HARVESTED"` | — | 400: "Please fill in the harvest report to mark this plant harvested." | | |
| HV-10 | Undo a harvest within 24 hours | HV-01 done less than 24 h ago | Click Undo / move back to growing | — | Plant is **Growing** again and its harvest report is removed. Harvesting again writes a new report. | | |
| HV-11 | Undo a harvest after 24 hours | Plant harvested more than 24 h ago | Try to move it back to growing | — | "This harvest was reported more than 24 hours ago, so it can no longer be undone." | | |
| HV-12 | Report a plant lost | Farmer A has a growing plant | 1. Choose Mark as lost<br>2. Pick what happened and when you noticed<br>3. Submit | Cause: Calamity, Noticed: This week, Notes: "Flooded after the typhoon" | Plant becomes **Lost** (kept, not deleted). Report saves age, assessments count, last/highest risk and whether the system warned before. LGU gets a plant-lost notification. | | |
| HV-13 | Required loss answers | Growing plant | Submit with Cause or Noticed empty | — | "Please choose what happened." / "Please choose when you noticed." | | |
| HV-14 | Undo a loss | HV-12 within 24 h / after 24 h | Move the plant back to growing | — | Within 24 h: Growing again, loss report removed. After 24 h: "This loss was reported more than 24 hours ago, so it can no longer be undone." | | |
| HV-15 | Notes validation (harvest and loss) | Growing plant | Enter notes with a link, with HTML, only numbers, and over 1000 characters | `see http://x.com` · `<b>hi</b>` · `12345` · 1001 chars | "Notes cannot contain links. Describe what you see instead." · "Notes cannot contain code or HTML tags." · "Notes must describe something in words, not only numbers or symbols." · "Please keep Notes under 1000 characters." | | |
| HV-16 | Photo rules on reports | Growing plant | Attach a GIF / a 6 MB JPG | — | Rejected with the same photo messages as AS-08 / AS-09. | | |
| HV-17 | Cannot harvest another farmer's plant | Farmer B's plant ID | As Farmer A POST `/api/farmer/plants/{B id}/harvest/` | — | 404. Farmer B's plant is unchanged. | | |
| HV-18 | Harvest-approaching notification | Plant whose expected harvest starts in ≤ 7 days | Run the daily job (`python manage.py notify_harvest_windows` or the GitHub "daily jobs" workflow) twice | — | Farmer gets one "Harvest approaching" notification; on/after the start date, one "Harvest ready". Running twice does **not** create duplicates. | | |

---

## 7. Farmer Dashboard, My Plants and Risk Indicator

| ID | Test Scenario | Pre-condition | Test Steps | Test Data | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| FD-01 | Dashboard for a new farmer | Approved farmer with no records | Open Dashboard | — | Empty states with a prompt to add a plant; no errors. | | |
| FD-02 | Dashboard shows current plants | Farmer A with growing, harvested and lost plants | Open Dashboard | — | Only plants still in the ground are counted as growing. Upcoming harvests and latest risk levels match the plants' pages. | | |
| FD-03 | Weather on the farm page | Internet available | Open Farm | — | Today's weather for the farm is shown. If the weather service is down the rest of the page still loads. | | |
| FD-04 | My Plants filter | Farmer A with plants in several statuses | Use the filter bar (Growing / Planned / Harvested / Lost) and search | — | Only plants in the chosen status/name show. | | |
| FD-05 | Delete a plant | Farmer A, a plant added by mistake | Delete it from the plant page | — | Plant is removed from My Plants and the Dashboard. | | |
| FD-06 | Risk Indicator page | Farmer A with assessed plants | Open Risk Indicator | — | Each plant's latest risk level (Low / Medium / High / Too early to tell) and the risk history over time. Matches the assessment results. | | |
| FD-07 | Assessments list | Farmer A with assessments | Open Assessments | — | All of Farmer A's assessments, newest first; opening one shows AS-23 details. | | |

---

## 8. Notifications

| ID | Test Scenario | Pre-condition | Test Steps | Test Data | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| NT-01 | Unread count on the bell | Farmer A has unread notifications | Look at the bell | — | Badge shows the number of unread notifications. | | |
| NT-02 | Open and mark one as read | NT-01 | Open the bell, click one notification | — | It is marked read; badge count goes down by 1. Clicking it opens the related plant / assessment. | | |
| NT-03 | Mark all as read | NT-01 | Click Mark all as read | — | Badge clears; all items show as read. | | |
| NT-04 | Only own notifications | Farmer B has notifications | As Farmer A, mark Farmer B's notification as read (API) `/api/farmer/notifications/{B id}/read/` | — | 404. Farmer B's notification is unchanged. | | |
| NT-05 | Role-specific notification routes | Signed in as Farmer A | GET `/api/lgu/notifications/` and `/api/admin/notifications/` | — | 403 for both. | | |
| NT-06 | LGU is told about important farmer events | LGU Officer | Farmer A reports a High-risk assessment (AS-17) and a lost plant (HV-12) | — | Officer gets notifications for the high-risk plant and the lost plant. | | |
| NT-07 | Account emails | Admin actions from section 5 | Check the farmer's inbox after approve / suspend / reactivate / delete | — | One email per action with the right subject and wording. | | |
| NT-08 | Daily jobs endpoint is protected | API client | POST `/api/jobs/daily/` without the `X-Jobs-Secret` header, then with a wrong secret | — | Refused both times; no notifications are created. | | |

---

## 9. LGU Officer

Pages: Dashboard · Agricultural Analytics · Harvest & Monitoring · Layuan Farm · Farmers · Plants · Risk Overview · High-Risk Cases · Plant Loss

| ID | Test Scenario | Pre-condition | Test Steps | Test Data | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| LG-01 | Officer login | LGU Officer, trusted browser | Sign in on the LGU option | — | LGU Dashboard opens. | | |
| LG-02 | Dashboard figures are correct | Known test data (e.g. 3 growing plants, 1 harvested, 1 lost) | Open Dashboard | — | "Crops planted" counts only plants still in the ground (3). Farmer counts, assessment count, weekly assessment trend and upcoming harvests match the data. | | |
| LG-03 | Agricultural Analytics | Data exists | Open Agricultural Analytics | — | Charts and tables load; crops planted counts only plants in the ground; crop recommendation and "recommended vs planted" figures match the farmers' records. | | |
| LG-04 | Farmers list | Approved, suspended farmers exist | Open Farmers | — | Approved farmers are listed by default; Farmer D (suspended) only appears when filtering by Suspended. | | |
| LG-05 | Farmer detail | Farmer A has records | Open Farmer A | — | Shows Farmer A's plants, latest risk per plant and crop recommendation count. Officer cannot edit anything. | | |
| LG-06 | Plants page | Plants exist | Open Plants | — | All approved farmers' plants with crop, farmer, status and expected harvest. Empty farm → "No plants yet". | | |
| LG-07 | Risk Overview | Assessed plants exist | Open Risk Overview | — | Counts of Low / Medium / High / Too early to tell use each plant's **latest** assessment only. | | |
| LG-08 | High-Risk Cases | AS-17 gave High | Open High-Risk Cases | — | Medium and High plants listed with farmer, assessment details and photo. No such plants → "No medium or high-risk plants". | | |
| LG-09 | Assessment photo access | Officer | Open the photo of an assessment from High-Risk Cases | — | Photo loads. Opening the photo URL while signed out fails (401/403). | | |
| LG-10 | Harvest & Monitoring | HV-01 done | Open Harvest & Monitoring | — | Harvest reports with quality, health, timing, amount and the farmer's photo; plants nearing harvest are listed. | | |
| LG-11 | Plant Loss page | HV-12 done (Calamity) and a lost plant that was High risk | Open Plant Loss | — | Both losses listed. The typhoon one is flagged **calamity**; the other is flagged **High-risk not saved**. Causes are grouped (calamity / pests & disease / growing conditions / other) and a 6-month chart shows losses by month. | | |
| LG-12 | Layuan Farm map | — | Open Layuan Farm | — | 3D farm map loads and can be rotated/zoomed; farm overview figures are shown. | | |
| LG-13 | Officer cannot change farmer data | Officer, API client | POST a plant, POST an assessment, PATCH a plant | — | 403 on all. | | |
| LG-14 | Suspended farmers' data is excluded | Farmer D has plants | Check Dashboard, Plants and Reports | — | Farmer D's plants are not counted (scope is approved farmers). | | |

---

## 10. Reports (LGU Officer and Admin)

Pages: **LGU → Reports** · **Admin → Detailed Reports** (`/admin/reports`) · **Admin → Harvest Outcomes** (`/admin/harvest-outcomes`)

Reports: **Risk Assessment Report**, **Farmer Registration Report**, **Harvest Outcomes Report**. Periods: This Week, This Month, This Year, All Time, or a custom date range.

| ID | Test Scenario | Pre-condition | Test Steps | Test Data | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| RP-01 | Report list | LGU Officer | Open Reports | — | The three reports are listed with their last-updated date. | | |
| RP-02 | View a report for each period | Data across several months | Open Risk Assessment Report, switch between periods | This Week / This Month / This Year / All Time | Figures change to match only records in each period. | | |
| RP-03 | Custom date range | — | Set From and To dates | 2026-10-01 to 2026-10-31 | Only October records are included. | | |
| RP-04 | From date after To date | — | Set From later than To (or via API `date_from=2026-12-01&date_to=2026-11-01`) | — | Rejected: "date_from cannot be after date_to." | | |
| RP-05 | Bad date / unknown period (API) | — | `?period=next_year`, `?period=custom&date_from=01-10-2026` | — | "Unknown period 'next_year'." / "date_from must be a date in YYYY-MM-DD format." | | |
| RP-06 | Risk level filter | Risk Assessment Report | Filter High only; then send `risk_level=EXTREME` (API) | — | High only shows High assessments. EXTREME → "risk_level must be LOW, MEDIUM, HIGH or ALL." | | |
| RP-07 | Download PDF | Any report | Click Download PDF | — | A PDF downloads with the farm name, period, "prepared by" name and role, and the same figures as on screen. | | |
| RP-08 | Download CSV | Any report | Click Download CSV | — | A CSV downloads and opens in Excel with the same rows as on screen. | | |
| RP-09 | Report with no data | Period with no records | Open a report for This Week on a quiet week | — | Report shows zeros / empty tables, no error. PDF and CSV still download. | | |
| RP-10 | Unknown report (API) | — | GET `/api/lgu/reports/not-a-report/` | — | 400: "Unknown report 'not-a-report'." | | |
| RP-11 | Admin Detailed Reports and Harvest Outcomes | Admin | Open both pages | — | Same report figures as the LGU sees; Harvest Outcomes shows survival rate, causes of loss and whether BulanTanom warned beforehand. | | |
| RP-12 | Farmers cannot open reports | Farmer A | GET `/api/lgu/reports/` and `/api/admin/harvest-outcomes/` | — | 403 for both. | | |

---

## Summary

| Module | Test Cases | Passed | Failed | Blocked |
|---|---|---|---|---|
| Crop Recommendation | 29 | | | |
| Add Plant | 22 | | | |
| Plant Assessment | 28 | | | |
| Farmer Invite, Sign-in and Sessions | 30 | | | |
| Admin – Account Management | 25 | | | |
| Harvest and Plant Loss | 18 | | | |
| Farmer Dashboard, My Plants and Risk Indicator | 7 | | | |
| Notifications | 8 | | | |
| LGU Officer | 14 | | | |
| Reports | 12 | | | |
| **Total** | **193** | | | |

**Tested by:** ____________________  **Date:** ____________________
