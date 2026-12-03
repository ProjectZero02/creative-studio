# Audit fixes plan (December 2026)

This plan covers the two audit PDFs from 2 December 2026: "Creative Studio Improvements" and "Bug Catches and Features". There are 46 items with stable IDs (C1, M2, …). The review checklist in `docs/AUDIT_FIXES_CHECKLIST.pdf` uses the same IDs, so each fix can be ticked off by hand afterwards.

Every item lists where the code is and what is most likely wrong. Those findings come from reading the code, not from running it: confirm each one before changing it. All paths are under `src/` unless they start with `test/`, `docs/` or `deploy/`.

## How to run this (for Matheo's Claude)

Start from the latest `main` of `ProjectZero02/creative-studio`, then paste this into Claude Code from the repo root:

> Read `AGENTS.md` and `docs/AUDIT_FIXES_PLAN.md`. Work through the plan one PR at a time, in the order given. Each PR gets its own branch off `main`. For each item: confirm the cause in the code, fix it, add or update a test where the item says so, and check it in a real browser on localhost in mock mode. Run `ruff` only on the files you changed. Run the tests for the files you touched, then the full suite once before opening the PR. Tick the item's ID in the PR description. Never deploy, and never run real generations: use the mock launch configs. Stop and ask only for the open decisions at the end of this plan.

Rules that apply to every PR (from `AGENTS.md`; repeated here because they get missed):

- **Mock mode only while testing:** `GENMEDIA_MOCK_GENERATION=true`, `STORY_STUDIO_MOCK=true`, `LIVE_AGENT_OFFLINE=true`, `AUTH_MODE=session`, `USER_STORE=file`. The `.claude/launch.json` mock configs already set these. A live check, if one is ever needed, runs at 360p.
- **UI rules:**
  - Secondary buttons and fields use the quiet tonal fill (`--gm-tonal*`, `--gm-field-*` in `assets/ui/studio.src.css`), never a bright 1px outline.
  - Sibling controls in a row share one height.
  - Labels are short and plain, with no explanatory sentences.
  - Check light and dark, and Arabic (RTL), for every UI change.
- **Copy:** never write "Vertex AI". Use "Gemini Enterprise Agent Platform"; API and package names keep their old names.
- **Tests:** about 9 tests need live GCP credentials and fail locally, plus two stale VTO test files. That is expected. Anything else red blocks the PR.
- **Git:**
  - No AI co-author lines and no "Generated with" lines in commits or PRs.
  - Prefer changes in shared places (theme, scaffold, nav) so upstream merges stay easy.
  - Core version bump rules are in `AGENTS.md` (docs-only PRs don't bump).
- **Hosting:** don't deploy. The owner deploys from `main` after merge, then we test the live URL.

PR order: 1 → 2 → 3 → 4 → 5 → 6 → 7. PRs 1 and 6 touch different files and can run in parallel; PR 7 (sharing) is the largest and goes last.

---

## PR 1: Home chat, composer, sidebar

Main files:

- `components/home_chat/home_chat.js` ("HC" below): one Lit component with its CSS inline from about line 1860.
- `components/home_chat/detect_kind.js`
- `components/chat_nav/chat_nav.js`
- `components/user_menu/user_menu.js`
- `components/notify/`

**C1. Auto mode also picks settings, not just the media type**

- **Problem:** typing "2k", "16:9", "1:8", "8s" or a model name ("nano banana pro", "lite", "omni", "veo") should switch the matching chip. Today only image/video/music/voice/film is detected.
- **Where:**
  - `detect_kind.js` `detectKind()` (≈97-139) only scores the media words.
  - HC `_detect()` (≈1343-1368) only sets `this._auto`.
  - Chip values live in `this._settings[kind]` (`_setField` ≈364, `_fields` ≈328, `_settingsRow` ≈1051).
  - The options come from `services/studio_options.py` (`_image_fields`, `_video_fields`, … each field has `by_model` options).
- **Fix:**
  - Add `detectSettings(text, fields)` next to `detectKind`. It maps model nicknames first (the aspect and size lists depend on the model), then aspect regexes, `512|1k|2k|4k`, durations and track counts, and only to values the chosen model actually offers.
  - Apply the result in `_detect()` as a per-message override: shown in the pills, not saved to localStorage. Clear it where `_auto` is reset in `_make` (≈568).
  - Add cases to `test/js/detect_kind.test.mjs`.
- **Done when:** typing "a 2k 16:9 image with nano banana pro" switches Quality to 2K, Shape to 16:9 and Model to Nano Banana Pro before sending.

**C2. "Animate" on a generated image makes a video from it**

- **Problem:** Animate fails with "Video editing requires a base video to edit".
- **Where:**
  - HC `_animate(j)` (≈1285-1290), used by the chat card (≈1577) and the Jobs panel (≈1701). It only attaches the picture and prefills "Make a video: ". It never locks video mode or sets the mode.
  - A saved `mode=edit` from localStorage is sent instead. `services/studio_chat.py` `_resolve_inputs` (≈326) and `services/live_jobs.py` `_video_mode()` (≈443) then keep `edit`.
- **Fix:**
  - In `_animate`: call `_setLock('video')`, set `mode='i2v'` as a per-message override, give the attachment `slot:'first_frame'`, then call `_detect()`.
  - Backend safety net: in `_video_mode()`, force `i2v` when a source image is present and the mode needs a base video.
  - Add a unit test for `_video_mode`.
- **Done when:** Animate on any image (chat card or Jobs panel) produces a video, even after the person used "Edit video" earlier.

**C3. Move the Auto chip to the right of the "+" button**

- **Where:**
  - `.mode-wrap` inside `_settingsRow()` (≈1065-1073), drawn below the box.
  - The `.plus` button is in `_box()` `.row` (≈1490).
- **Fix:**
  - Move the markup into the row right after `.plus`.
  - Keep `data-menu="mode"`: the outside-click logic (≈261) depends on it.
  - Adjust the `.under` CSS (≈2035, ≈2284).
- **Done when:** Auto sits inline right of "+", and the settings row below shows only the chips.

**C4. "+" menu: drop the Ctrl+U hint and the stray line**

- **Where:**
  - `_plusMenu()`: `hint: 'Ctrl+U'` (≈1084).
  - The unconditional `items.push({ sep: true })` (≈1094) leaves a trailing separator under "Add files".
- **Fix:**
  - Remove the hint, and the Ctrl+U handler in `_onKey` (≈1379), which only works while the textarea has focus.
  - Push the separator only when an item follows it.
- **Done when:** the menu shows "Add files or photos" with no shortcut and no line under it, on Home and on every studio page.

**C5. No sparkle icons on assistant messages**

- **Where:**
  - The avatar in HC `_thread()` (≈1749, ≈1751; CSS ≈1974-1978, ≈2281).
  - The spark icon in `_think()` (≈1651).
- **Fix:**
  - Remove both.
  - Then fix `.bot-body > .job { margin-inline-start:-44px; width:calc(100% + 44px) }` (≈1895), which assumed the avatar was there.
- **Done when:** assistant replies show text and the result card aligned to the thread, with no star icons.

**C6. Remove the floating "New chat" button above the composer**

- **Where:** HC `render()` `.dock-top` / `.ghost.newchat` (≈1829; CSS ≈1942, ≈2290, ≈2356).
- **Fix:**
  - Remove the button. New chat already lives in the sidebar.
  - Keep the inline Jobs pill if it is still needed, or drop `.dock-top` entirely.
- **Done when:** there is no New chat button above the composer in a chat.

**C7. Result card shadow no longer cut off behind the composer**

- **Where:**
  - In chat mode, `.wrap.chat .dock` is sticky with a short 26px gradient (≈1896).
  - The box shadow is at ≈1903.
  - The last `.job` card (≈1986) scrolls under that strip.
- **Fix:**
  - Give `.thread` (≈1966) enough bottom padding to clear the dock.
  - Use a taller, softer fade, and reduce the box shadow in chat mode.
- **Done when:** after an image is made, its card's shadow looks whole in light and dark, at the bottom of the thread and while scrolling.

**C8. Jobs panel matches the left sidebar**

- **Where:**
  - HC `_jobsPanel()` (≈1724) and `.jobs` CSS (≈2311-2316): a floating card with `top/bottom:12px`, a 24px radius and a shadow.
  - The sidebar is `components/side_nav.py` (≈163-173) plus `studio.src.css` ≈395-402.
- **Fix:**
  - Use `top:0; bottom:0; inset-inline-end:0; border-radius:0; box-shadow:none`, with the same `--gm-panel` background and border as the sidebar. Update the `:host([panel])` padding (≈2310).
  - Put the scrollbar on the panel's inner (left) edge: `direction:rtl` on `.jobs-list` (≈2323) with `direction:ltr` on its children, flipped for Arabic.
- **Done when:** the panel runs full height, top to bottom, in the same colour as the sidebar, with its scrollbar on the left edge (on the right in Arabic).

**C9. The sidebar chat "…" menu is never clipped**

- **Where:**
  - `chat_nav.js` `_openMenu()` (≈307-314) positions the menu absolutely.
  - `.menu` CSS (≈513) sits inside the scrolling nav, so near the bottom the menu is cut off.
- **Fix:**
  - Use `position:fixed` with viewport coordinates.
  - Flip the menu upward (or open it to the right) when `box.bottom + menuHeight > innerHeight`.
  - Close it on scroll and resize.
- **Done when:** opening "…" on the last chat in a long list shows the whole menu, above or beside the row.

**C10. "Move to project" is a hover submenu**

- **Where:** `chat_nav.js` `_menuView()` (≈370-372) renders an inline label plus a flat list of projects.
- **Fix:**
  - Make one "Move to project ›" item that opens a submenu on hover, focus and click (for touch), listing the projects.
  - Arrow keys and Escape work in it.
  - It opens to the left in Arabic.
- **Done when:** the main menu stays short (Rename, Pin, Move to project ›, Delete), and hovering shows the projects.

**C11. Delete is one click**

- **Where:**
  - `chat_nav.js` `_delete()` (≈269-271) with `_confirm` state, and the label "Click again to delete" (≈373).
  - The project version is at ≈362.
- **Fix:**
  - Remove the `_confirm` gate for chats.
  - Show a short "Chat deleted · Undo" snackbar for a few seconds if undo is cheap. Otherwise delete straight away, as asked.
  - Keep a real confirmation for deleting a project that still has chats in it.
- **Done when:** one click on Delete removes the chat.

**C12. "Notify me when done" fires for chat jobs**

- **Where:**
  - The toggle is `components/notify/notify_toggle.js` (localStorage `gm-notify`); it is fine.
  - `<gm-notify>` only fires when the server bumps `NotifyState.seq` from `components/generation_progress/generation_progress.py`. Home chat jobs finish client-side in HC `_poll()` (≈705-726) and never notify.
- **Fix:**
  - Move the notification code into a small shared helper (`components/notify/notify_util.js`).
  - In `_poll()`, when a job turns done or failed while `document.hidden`, `gm-notify==='on'` and permission is granted, show a Notification. Clicking it focuses the tab.
  - Do the same for Story Studio film jobs.
- **Done when:** with the toggle on, starting a generation and switching tabs shows a browser notice when it finishes.

**C13. The avatar (user) menu shows above Library tiles**

- **Where:**
  - `user_menu.js` `.panel` (≈182-194, fixed in the rail at ≈298) lives inside `me.sidenav` (`side_nav.py` ≈171, `z_index=20`), so it can't rise above that layer.
  - Library tiles are `components/media_tile/media_tile.js` (z-index 2).
- **Fix:**
  - Render the panel in the top layer (the `popover` attribute), or add `mat-sidenav:has(user-menu[data-open]) { z-index: 1001 }`.
  - Check it on Library, Home and a studio page.
- **Done when:** the avatar menu opens fully on top of the Library grid.

---

## PR 2: Models and model pickers

Main files:

- `config/gemini_image_models.py`, `config/video_studio_models.py`, `config/omni_models.py`, `config/veo_models.py`, `config/lyria_models.py`, `config/voice.py`, `config/gemini_tts.py`
- `services/studio_options.py`
- `config/default.py`

When changing the Omni default, follow the "Adding or Changing an Omni Model" checklist in `AGENTS.md`.

**The owner's rule for models (applies to M1-M3)**

- The app keeps itself on the newest Gemini models without anyone editing code.
- **Default = the newest cost-effective model** in each mode. "Best" does not mean most expensive: the default is the newest model that gives good results for the price.
- A newer model that is better but costs more is **offered, not made the default**. It shows **NEW** plus a cost warning relative to the default, for example "2× cost".

**M1. Each mode defaults to the newest cost-effective model**

- **Problem:**
  - Image defaults to "Nano Banana 2.1" because it is hard-coded (`config/default.py` ≈127, `GEMINI_IMAGE_GEN_MODEL`).
  - The dropdown order is just the registry's list order (Pro, 2, 2 Lite, 2.1).
- **Fix:**
  - Give every registry entry (image, video/Omni/Veo, Lyria, TTS) three fields: `released` (date), `tier` (`budget` / `standard` / `premium`) and `family` (e.g. `nano-banana`, `omni`, `lyria`).
  - Price every entry with `config/pricing.py` for one standard unit per mode, for example one 1K image, 8s of 720p video, one 30s track or 1,000 characters of speech. Call this the unit cost.
  - **The default for a mode** is the newest `standard`-tier model with a known price, worked out in code, not hard-coded. An env var can still pin a model if the owner wants that.
  - **Dropdown order:**
    1. The default first, labelled "Recommended".
    2. The other models from strongest to lightest (premium, then standard, then budget), newest first within a tier.
  - Each non-default entry shows its cost against the default, for example "2× cost" or "½ cost", rounded to a simple figure.
  - The badge rules live in one helper in `services/studio_options.py`. It is used by `_image_fields`, `_video_fields`, `_music_fields`, `_voice_fields` and `_film_fields`, and by the Mesop selects on the studio pages.
  - Update `docs/environment_variables.md` and the docs site in step. A change to the Omni default follows the `AGENTS.md` Omni checklist.
- **Tests:**
  - The default is the newest standard-tier model.
  - A newer premium model is not the default.
  - The cost ratio is computed from `pricing.py`.
  - A model with no price is never the default.
- **Done when:**
  - Every mode opens on its newest cost-effective model, marked "Recommended".
  - Pricier models show a cost warning, for example "Nano Banana Pro · 2× cost".

**M2. The model list updates itself daily: new models in, retired models out**

- **Where:** nothing does this today.
- **Fix:**
  - New `services/model_catalog.py`. It runs once a day, on the first request after 24 hours, so no infrastructure changes are needed. It calls `client.models.list()` for the project and region, and stores the available IDs and each ID's `first_seen` date in `app_settings` / Firestore.
  - **Retired models:** any model the API no longer lists is hidden from every picker. If it was the default, the next model by M1's rule takes over. Saved settings that point to it fall back to the default.
  - **New models:**
    - A new model in a family we already support, such as a newer Nano Banana, Omni, Veo, Lyria or Gemini TTS, is added automatically. It inherits its family's settings (shapes, sizes, durations) from the closest existing entry, and gets its price and `released` date as described below.
    - A model whose family we don't recognise is not offered to users. It appears on Admin > System details for one-click "Add".
  - **Looking up the facts (the research step):**
    - For each new model, the daily job asks Gemini, with Google Search grounding and a JSON `response_schema`, for the release date, its tier compared with its family, its main limits, and Google's list price from the official pricing and model pages.
    - The price is checked against the Cloud Billing catalog lookup in `config/pricing.py` (≈689).
    - If a model has no confirmed price, it is not shown to users, because the Usage page must stay accurate (U3).
    - The result is saved with the model, together with its sources, so admins can see why the app chose it.
  - **The default re-evaluates after every refresh** using M1's rule. A newer cost-effective model becomes the default on its own. Admin > System details shows a short history: date, old default and new default.
  - If the cache is stale or the API returns an error, fall back to the static registry. Never empty a picker.
  - Grounded lookups are cheap, but they still cost money. Run at most one lookup per new model, never per user.
- **Tests:** mock `models.list` and the grounded lookup to cover:
  - a model added in a known family
  - a model added in an unknown family
  - a model retired, including when it was the default
  - a model with no price found
  - API errors
- **Done when:**
  - In mocks, a new standard-tier model in a known family becomes the default within a day.
  - A new premium model appears with NEW and a cost warning, but is not the default.
  - A retired model disappears.

**M3. "NEW" badge and cost warning**

- **Fix:**
  - A **NEW** badge shows next to a model for 14 days after its `first_seen` (from M2), or until this user first generates with it, whichever comes first.
  - Store each user's used models in localStorage and in user prefs.
  - If the new model costs more than the default, the badge carries the warning: "NEW · 2× cost". Choosing it shows a one-line notice: "This model costs about 2× the recommended one." There is no dialog and no extra click.
  - A new model that is cheaper or the same price shows just NEW.
  - Render the badge in HC `_pill()` / `_popover()` (≈1023) and in the Mesop selects through the M1 helper. Translate it to Arabic.
- **Done when:**
  - A model first seen today shows NEW, plus "2× cost" when it is pricier.
  - Choosing it shows the cost notice.
  - The badge disappears after one generation with it.

**M4. Only offer image shapes that actually work**

- **Problem:** 1:8 fails with "The model returned no image", while 4:5 works.
- **Where:**
  - `config/gemini_image_models.py` lists 1:8, 8:1, 1:4 and 4:1 for 3.1 Flash, Flash-Lite and 2.1. 2.1's list was "copied from the sibling" (comment ≈170).
  - The error is raised in `services/live_jobs.py` `_real_image()` (≈682). The model's text and `finish_reason` are thrown away (`models/gemini.py` ≈266-270).
- **Fix:**
  - Run `scripts/spikes/` probes, one 360p/1K call per model per extreme ratio, and remove every ratio that fails from that model's list.
  - Pass the model's text and `finish_reason` into the error so the person sees why.
  - Also try search grounding off for extreme ratios.
- **Done when:** every shape in the picker generates for every model, and a failure shows the model's reason.

**M5. Voice list shows a one- or two-word description**

- **Where:**
  - `config/gemini_tts.py` `GEMINI_TTS_VOICES` (≈84-90) holds names only.
  - It is used by `pages/voice.py` `_voice_chips` (≈224-249) and the Home composer voice field (`studio_options.py` `_voice_fields`).
- **Fix:**
  - Add `GEMINI_TTS_VOICE_STYLES` with Google's published style for each of the 30 voices (e.g. Achernar "Soft", Achird "Friendly", Algenib "Gravelly", Aoede "Breezy", Kore "Firm", Puck "Upbeat").
  - Pass `(value, label, hint)` tuples; `components/composer/chip_menu.py` `chip_options` (≈42) already supports hints.
  - Translate the styles to Arabic.
- **Done when:** the voice dropdown reads "Aoede · Breezy" (or name plus grey hint) everywhere voices are picked.

---

## PR 3: Usage page revamp

Main files: `pages/usage.py`, `common/usage.py`, `config/pricing.py`, `assets/ui/extras.css` (usage CSS), `assets/ui/rtl.css`.

The page has to be accurate. Treat any unpriced call as a bug.

**U1. Time range: 7 days · 30 days · All time · Custom**

- **Where:**
  - `UsageState.days` (≈63-71) and `on_days` (≈144) only know 7 and 30.
  - `common/usage.py` `load(owner, days)` (≈367) and `summarize(events, days)` (≈387) assume "N days ending today".
- **Fix:**
  - Switch to `start` / `end` (None = all time) throughout. Add an `at <= end` bound.
  - `summarize` buckets by day up to about 90 days, then by week or month.
  - Add an "All time" toggle to the right of "Last 30 days", and a "Custom" toggle that opens Mesop's `date_range_picker`.
- **Done when:** All time and a custom range both change every number and the chart.

**U2. Filter by Me · Everyone · specific people (admins)**

- **Fix:**
  - Change `owner` to a list.
  - Admins get a multi-select of users from `common/user_store.get_user_store().list_users()`.
  - Filter in Python, or use Firestore `in` with a composite owner+`at` index for 30 users or fewer.
  - Non-admins only ever see their own data, enforced server-side.
- **Done when:** an admin can pick two named users and see only their totals, and a non-admin cannot see other people's data.

**U3. No more "No price for …" and "Unpriced"**

- **Root cause:** every flagged ID is already in `config/pricing.py`. Cost is computed once at write time (`usage.event()` ≈182) and old events keep `cost: None`. `summarize` (≈418) never re-prices.
- **Fix:**
  - In `summarize`, re-price any event with no stored cost from its stored `billing_units` via `pricing.estimate_details(..., fetch=False)`.
  - Optionally add a one-off backfill script.
  - Add a test that every model ID in every registry (image, video, Omni, Veo, Lyria, TTS, VTO, text) gets a price from `pricing.model_key()`, so a new model can't slip through unpriced.
  - Keep the banner, but only for real gaps, and name the feature it came from.
- **Done when:** the Unpriced count is 0 on current data and the banner is gone, and the registry pricing test passes.

**U4. Four stat cards in one row**

- **Where:** `extras.css` ≈8 `.gm-usage-stats { grid-template-columns: repeat(3, …) }`.
- **Fix:** `repeat(auto-fit, minmax(160px, 1fr))` so Estimated cost, Generations, Failed and Unpriced sit side by side. Use 2 columns on mobile.
- **Done when:** at 1440px all four cards are on one row.

**U5. Per product table lines up**

- **Where:**
  - `pages/usage.py` ≈255 uses `gm-usage-table-3` for a 4-column table.
  - "Story" is shown because `FEATURE_LABELS` (≈48-54) has no entry for it.
- **Fix:**
  - Add a `gm-usage-table-4` grid (plus its RTL and mobile rules: `rtl.css` ≈168, `extras.css` ≈35).
  - Label every feature key ("Film", "Home chat", …).
- **Done when:** the Product, Calls, Failed and Est. cost columns line up and every product has a proper name.

**U6. Overall layout**

- **Fix:** the page reads top to bottom as:
  1. Filters: range, then people.
  2. The four stat cards.
  3. The cost-per-day chart, with hover values.
  4. Per product.
  5. Per model.
  6. Per person (admins only).
  7. The pricing footnote, kept short.
- **Done when:** this layout holds in light, dark and Arabic, and at 1440 and 390px.

---

## PR 4: Admin, accounts, settings pages

**A1. An admin cannot change, disable or reset another admin**

- **Where:**
  - `pages/admin_users.py` `on_role_change` (≈217-243) only blocks changing your own role.
  - `toggle_active` (≈246) and `open_reset` / `submit_reset` (≈272-321) have the same gap.
  - The UI disables the select only for `is_self` (`_row` ≈398-410).
- **Fix:**
  - Server-side: in each handler, refuse when the target's role is admin and the target is not the caller.
  - UI: disable the role select and the disable and reset actions on other admins' rows.
  - Whether a "super admin" or owner is exempt is an open decision.
- **Tests:** all three handlers.
- **Done when:** on another admin's row the controls are disabled, and the handlers refuse even if called directly.

**A2. Real email check and verification**

- **Where:**
  - `common/user_store.py` `UserStore.create` (≈105-123) only checks for "@", so `cvsvss@a` is accepted, and sets `active: True` at once.
  - Users are created by admins in `pages/admin_users.py` `submit_add` (≈183). There is no self-signup and no email sending anywhere.
- **Fix:**
  - Validate addresses properly (the `email-validator` package or a strict regex: a domain with a dot and a TLD).
  - New users start as `pending`. A new `common/mailer.py` sends a one-time verification link, a signed token with a 24h expiry, served at `/verify` in `routers/auth_router.py`.
  - `auth_router._authenticate` refuses unverified users with a clear message.
  - Admins can resend the link.
  - The Users table shows "Pending" vs "Active".
  - The mail provider is an open decision. Prefer free: Google Workspace SMTP relay or the Gmail API with the company account.
- **Done when:** a bad address is refused on the form, and a new user can't sign in until they click the link.

**A3. Industry demos: admin-only, off by default, saved per admin**

- **Where:**
  - `common/app_settings.py` has a single global `show_demos` (`DEFAULTS` ≈37).
  - The toggle is in `pages/settings.py` `_admin()` (≈260-277, text says "for everyone"), with `on_show_demos` (≈293).
  - The nav filter in `components/side_nav.py` (≈137-151, `DEMO_GROUP` ≈37) shows the demos to everyone when the flag is on.
- **Fix:**
  - Copy the `test_mode_users` pattern: a `demo_users` list of admin emails.
  - The nav shows the group only if the viewer is an admin and is in that list.
  - The demo routes (`/fashion`, `/shop_the_look`, `/object-rotation`, `/interior-design`, `/starter-pack`) refuse non-admins server-side.
  - New description: "Show Fashion, Product 360, Interiors and Brand kit in your side menu."
- **Done when:**
  - A user never sees the demos and gets refused on the URLs.
  - An admin starts with them off.
  - Turning them on survives sign-out and back in.
  - Other admins are unaffected.

**A4. About page is current and translated**

- **Where:**
  - `config/about_content.json` (plus `.godemos` and `.dev-internal` variants), loaded by `config/default.py` `load_about_page_config()` (≈536), rendered by `pages/about.py`.
  - It lists old Imagen 3/4 models and pages that no longer exist ("Retro Games", "Motion Portraits", "Chirp3 HD"…).
  - Arabic only translates exact short strings, so long markdown is never translated.
- **Fix:**
  - Rewrite the sections to match `config/navigation.json` and today's models (Nano Banana, Gemini Omni / Veo, Lyria, Gemini TTS, Film, plus the demos for admins).
  - Add `title_ar` / `description_ar` fields and pick them by `AppState.lang`.
  - Use "Gemini Enterprise Agent Platform" in copy.
- **Done when:** About lists only real pages and current models, and reads fully in Arabic.

**A5. Prompt templates**

- **Finding:** the Admin > Configuration > Prompt Templates table (`pages/config.py` ≈183, ≈306; `common/prompt_template_service.py`) feeds only `pages/banana_studio.py` at `/banana-studio`. That page isn't in the nav, so the templates are effectively unused.
- **Fix (recommended):** hide the tab and leave the data. Or wire the image templates into the Image composer as a "Templates" menu (see Open decisions).
- **Done when:** no admin screen shows settings that do nothing.

**A6. Test Mode: keep it, make it obvious**

- **Answer to the audit question:** yes, keep it. It lets an admin demo the whole studio with mock results and no generation cost (`common/test_mode.py`, `components/test_mode_pill.py`).
- **Fix:**
  - The failure message ("Test Mode is on, so nothing new is generated") currently shows as a red failed job. Show a neutral "Test Mode: sample result" card with a sample image instead.
  - Keep the header pill.
- **Done when:** with Test Mode on, a generation shows a sample result instead of a red error.

**A7. Info button on Product 360**

- **Where:** `pages/object_rotation.py` ≈226-256 shows a raw "About Object Rotation" dialog with "Current Settings: gemini-nano-banana-2.1…".
- **Fix:**
  - Remove the info button (Fashion and Brand kit don't have one), or restyle it as the shared info dialog titled "Product 360" without model IDs.
  - Do the same check on Interiors (`pages/interior_design_v2.py` ≈152).
- **Done when:** no demo page shows raw model IDs or old feature names.

---

## PR 5: Brands

Main files: `pages/brand.py` (shown in Settings > My brand via `pages/settings.py`), `common/brand_kit.py`, `assets/ui/extras.css` (≈142-163), `assets/ui/studio.src.css` (≈1366).

**B1. Brands works like the Library**

- **Fix:**
  - Add a `view` state (`list` / `edit`).
  - The list view is an empty state with "Add brand", or a grid of brand cards (logo, name, colour dots).
  - Clicking a card or "Add brand" opens the editor on its own, full width, with Save and Cancel at the bottom. Cancel discards changes and goes back.
  - This removes the left "+ New brand" column that squeezes the editor.
- **Done when:**
  - With no brands, you see an empty state and one button.
  - With brands, you see a grid.
  - The editor is full width, and both Save and Cancel return to the grid.

**B2. "Add colour" opens a colour picker**

- **Where:** `on_add_color` (≈174-182) appends the next colour from a fixed palette.
- **Fix:**
  - Clicking opens a small popover with a saturation/hue picker, a hex field and an eyedropper where the browser supports `EyeDropper`.
  - Optionally show swatches pulled from the uploaded logo.
  - The colour is added only on confirm.
  - A small Lit component is simplest, following how Figma, Canva Brand Kit and Adobe Express do it (picker plus hex plus "colours from logo").
  - Max 5 colours stays.
- **Done when:** Add colour opens a picker, nothing is added until confirmed, and a typed hex works.

**B3. Remove colour is a plain X**

- **Where:** `me.button("Remove", …)` (≈391-393).
- **Fix:** an icon button with `close` and an aria-label "Remove colour", and no background until hover.
- **Done when:** each colour chip has a small X and no "Remove" text.

**B4. Brand from a website**

- **Fix:**
  - "From website" input on the Add brand screen.
  - Server-side, fetch the page with SSRF guards: http(s) only, no private or loopback IPs, a 5 MB cap and a timeout.
  - Pick the logo from `<link rel=icon|apple-touch-icon>`, `og:image` or an `<img>` containing "logo", and convert it to PNG. Store it with `common/storage.store_to_gcs`.
  - Ask Gemini, with the `url_context` tool and a JSON `response_schema`, for `{name, colours[≤5], tone}`. Clean the output with `brand_kit.clean_color` / `clean`, and track the call with `track_model_call`.
  - Pre-fill the editor. The person reviews and saves; nothing saves automatically.
  - Code goes in a new `models/brand_from_url.py`.
- **Tests:** a mocked fetch, the SSRF refusals, and the schema parsing.
- **Done when:** pasting a company URL fills name, logo, colours and tone in a few seconds, and a private-IP URL is refused.

**B5. Brand applies to every asset type**

- **Where:**
  - Today the brand reaches Film (`components/story_studio/setup_view.py` ≈214-287, `services/story_models.py` `_brand_line`) and images.
  - Images get only the default brand: `pages/gemini_image_generation.py` ≈824, `services/live_jobs.py` `_brand_prompt` ≈636.
- **Fix:**
  - A shared brand picker ("None / Brand A / …", defaulting to the default brand) on Image, Video, Film, Fashion, Product 360 and the Home composer settings row.
  - One helper, `brand_kit.apply(prompt, brand)`, called in every generation path.
  - An optional logo overlay on video via the existing `logo_overlay_png`.
  - Update the Brands page description (`pages/brand.py` ≈303).
- **Done when:** picking a brand on each of those pages changes the result (colours and tone in the prompt; logo on video when chosen).

---

## PR 6: Studio pages and Film

**S1. Films always appear in the Library**

- **Where:**
  - `services/story_service.py` `save_to_library` (≈2901), called from `services/story_jobs.py` `_save_film_item` (≈323), only on render or export when `makes_film`.
  - Save errors are swallowed by `_run_task` (≈365).
  - In mock mode `MockStoryBackend.save_to_library` (≈1427) writes nothing.
- **Fix:**
  - Save on every finished film.
  - Surface a failed save as an error on the film, with a "Save to Library" retry.
  - Make the mock backend write a mock Library item, so this can be tested locally.
  - Add a "Films" filter to the Library (`pages/library_v2.py` ≈436), keyed on `mode="story_studio"`.
- **Done when:** a finished film shows under Library > Videos and Library > Films, and a failed save shows an error.

**S2. Library "Raw" data is complete for Omni videos**

- **Where:** the three Omni save sites (`pages/omni.py` ≈1140 and ≈1235, `services/live_jobs.py` `_real_omni` ≈805) leave `gcsuri`, `original_prompt`, `rewritten_prompt`, `thumbnail_uri`, `generation_time`, `media_type`, `mode`, `duration` and the reference fields empty.
- **Fix:**
  - Fill them the way `services/veo_service.py` (≈178-200) does.
  - Time the call, and extract a first-frame thumbnail.
  - Share one builder function across the three sites.
- **Test:** the saved `MediaItem` has those fields.
- **Done when:** the Raw view of a new Omni video shows no nulls for those fields.

**S3. "From library" opens a proper dialog (Try on, Brand kit, Product 360)**

- **Root cause:** `.gm-demo-card` has `backdrop-filter` (`studio.src.css` ≈1272-1279). That traps the `position:fixed` chooser (`components/library/library_chooser_button.py`) inside the card.
- **Fix:**
  - Add the same exception the composer uses (`studio.src.css` ≈752-754) for `.gm-demo-card`, or portal the dialog out of the card.
  - Also enlarge the chooser's `dialog_style` (65vw × 35vh is cramped).
- **Done when:** From library opens a centred, full-size dialog on Try on (model and clothing), Brand kit and Product 360.

**S4. Demo items get the same hover as other nav items**

- **Where:** `components/side_nav.py` `_item_style` (≈274-288) sets an inline `background="transparent"` that beats the hover rule (`studio.src.css` ≈389).
- **Fix:** drop the inline background for inactive items, or make the hover rule win.
- **Done when:** hovering Fashion, Product 360, Interiors and Brand kit highlights them like Library and Recents.

**S5. Shop the look: catalog settings fit their box**

- **Where:** `components/shop_the_look/config_panel.py` ≈166-184 sets the Base Prompt textarea to `width="1200px"`.
- **Fix:** `width:100%`, `box-sizing:border-box`, `min-width:0`. Also check the other fields in that panel.
- **Done when:** no text runs outside the catalog settings box at 1440 and 390px.

**S6. Shop the look has a clear next step**

- **Where:** the only way forward is a small "Continue" button at the bottom of the article grid (`components/shop_the_look/look_selection.py` ≈377-396). Then comes an icon-only Try On button (`results_display.py` ≈150-163).
- **Fix:**
  - Add a sticky `.gm-demo-bar` (like Try on's), with a primary "Continue", then "Generate", enabled once an item is picked.
  - The steps header shows where you are.
- **Done when:** after picking items there is always a visible Continue / Generate button that produces a result.

**S7. "Create brand kit" works or says why not**

- **Where:** `pages/starter_pack.py` button (≈195) → `on_brand_generate_kit` (≈434) → `_brand_run` (≈396) → `models/starter_pack.py` `generate_starter_pack_from_look` (≈25).
- **Likely causes:**
  - The look picked from the library never sets `look_image_uri` (S3).
  - An empty model result is treated as success.
- **Fix:**
  - Treat an empty URI as an error with a message.
  - Fix S3.
  - Same for "Create the look" in "From a kit" (≈287, `generate_look_from_starter_pack` ≈40).
- **Done when:** Create brand kit produces a kit in mock mode, and a model failure shows an error instead of nothing.

**S8. Film duration is a dropdown**

- **Where:** `components/story_studio/setup_view.py` ≈466-475 uses a free text input, parsed by `parse_duration_text` (`services/story_director.py` ≈228) and capped at 900s.
- **Fix:**
  - An `me.select` with Auto · 15s · 30s · 45s · 60s · 90s · 2 min · 3 min, feeding `duration_text`.
  - Keep the parser for typed ideas such as "a 30 second film".
- **Done when:** duration can only be one of the listed values.

**S9. Changing the film style after going back takes effect**

- **Root cause:** after a style change, `on_generate_scenario` (`pages/story_studio.py` ≈1496-1550) keeps three things from the old style:
  - `story.brief` (only cleared when the idea changes)
  - `story.visual_grammar` (never cleared)
  - the old reference set (`story.set_id = old_set`)
  All three carry the old look into the prompts.
- **Fix:**
  - When `"style"` is in `setup_changes` (`setup_view.py` ≈166), clear `brief` and `visual_grammar`, and rebuild the set.
  - Add a test that a style change resets them.
- **Done when:** Claymation → next → back → Photographic generates a photographic film.

---

## PR 7: Sharing chats and projects

**F1. Share a chat or project with other Creative Studio users by email**

- **Where:**
  - `services/chat_store.py`: Firestore `chats` and `chat_projects` with a single `owner`. Access goes through `_owned` / `_check_write` (≈357-373) and `list_chats` / `list_projects` (≈375-421).
  - The API is `routers/chats_router.py`.
  - Authz is `common/authz.py` `authorize_read` (owner-only; `allow_shared` is all-or-nothing). Read the "Security" section of `AGENTS.md` before touching it.
- **Fix:**
  - Add `shared_with: [emails]` to chats and projects.
  - Reads allow the owner or anyone in `shared_with`. A shared project exposes its chats. Writes stay owner-only (view access only, unless the owner decides otherwise).
  - Add `POST/DELETE /chats/{id}/share` and `/projects/{id}/share`. They check that the email belongs to an existing, active user (`user_store.get`).
  - Add "Shared with me" in the sidebar, using an `array_contains` query.
  - A Share dialog from the chat and project "…" menus: an email field with suggestions from the user list, current people, and Remove.
  - Media in shared chats must load for the viewer: display URLs must not depend on owner-only reads.
  - Add `authorize_read(..., shared_field="shared_with")` without changing the default owner-only behaviour, and never on the Interior Design or Object Rotation load-by-id paths.
- **Tests:**
  - Owner reads, a shared user reads, a stranger is refused.
  - A shared user can't write.
  - Unsharing removes access.
  - Sharing to an unknown email is refused.
- **Done when:** sharing with a colleague's email shows the chat under their "Shared with me", view-only, and removing them takes it away.

---

## Open decisions for the owner

The model rules are decided; see "The owner's rule for models" under PR 2. The default is the newest cost-effective model, updated automatically. A newer, pricier model shows NEW plus a cost warning. The daily refresh runs on the first request after 24 hours.

Ask the remaining questions in one message, before starting the PR that needs them. Each has a recommended answer.

1. **M1 tiers for today's models:** confirm the first tier assignment the code starts from. Recommended:
   - Image: Nano Banana 2 / 2.1 = standard, Pro = premium, Lite = budget.
   - Video: Omni 1.2 Flash = standard, Veo 3.1 = premium, Veo 3.1 Fast = standard.
   - Music: Lyria 3 Clip = standard, Lyria 3 Pro = premium, Lyria 2 = budget.
   - Voice: Flash TTS = standard, Pro TTS = premium, Flash-Lite TTS = budget.
2. **A1:** may the owner account change other admins' roles (a "super admin")? Recommended: yes, one email set by env var.
3. **A2:** mail provider for verification emails. Recommended: the company Google Workspace SMTP relay (free).
4. **A5:** hide the Prompt Templates tab (recommended) or wire the templates into the Image composer.
5. **F1:** view-only sharing (recommended), or also allow editors.

## Coverage map (audit item → ID)

| Audit item | ID |
|---|---|
| Auto only classifies type | C1 |
| Default model / ordering / auto-update / (new) + cost warning | M1, M2, M3 |
| Usage: total + custom dates | U1 |
| Usage: me / everyone / specific users | U2 |
| Price check "no price for" / unpriced | U3 |
| 4 stat cards side by side | U4 |
| Usage needs a revamp | U4, U5, U6 |
| Auto right of + | C3 |
| Line under Add files / Ctrl+U | C4 |
| Industry demos admin-only, per-admin | A3 |
| Chat "…" menu hidden at bottom | C9 |
| Move to project submenu / one-click delete | C10, C11 |
| Jobs panel height, colour, scrollbar | C8 |
| Broken shadow / New chat button | C7, C6 |
| Two star icons | C5 |
| Brands like Library / Save-Cancel | B1 |
| Add colour picker | B2 |
| Remove → X | B3 |
| Share chats and projects | F1 |
| Brand from URL | B4 |
| Animate refuses | C2 |
| 1:8 fails | M4 |
| Voice descriptions | M5 |
| Films not in Library | S1 |
| Recheck JSON | S2 |
| User popup behind Library | C13 |
| About wrong / untranslated | A4 |
| Notify does not work | C12 |
| Admin changes admin role | A1 |
| Email verification | A2 |
| Prompt templates used? | A5 |
| Point of Test Mode? | A6 |
| Try on open library | S3 |
| No hover on new features | S4 |
| Shop the look text overflow | S5 |
| Shop the look no next step | S6 |
| Info button (Product 360) | A7 |
| Create brand kit does nothing | S7 |
| Brand kit on every asset | B5 |
| Film duration dropdown | S8 |
| Film style stays claymation | S9 |
