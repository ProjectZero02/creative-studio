# Application Environment Variables Explainer

This document details the environment variables used in the application, as defined in `config/default.py`. These variables control infrastructure settings, model versions, storage locations, and feature configurations.

> **Quick Start:** A `dotenv.template` file is provided in the root directory. To set up your local environment, copy this file to `.env` and populate the values:
> ```bash
> cp dotenv.template .env
> ```

## 🌍 Core Infrastructure & Environment
These variables define the fundamental operating context of the application.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`PROJECT_ID`** | *None* (Required) | The Google Cloud Project ID where resources (Gemini Enterprise Agent Platform; Firestore; Storage) are located. |
| **`LOCATION`** | `us-central1` | The default GCP region for most services (Gemini Enterprise Agent Platform, etc.). |
| **`VERTEX_API_VERSION`** | `v1beta1` | The Agent Platform API version used for all `google-genai` client initializations. Override to switch the API surface in one place. |
| **`APP_ENV`** | `""` (Empty) | Defines the environment name (e.g., `dev`, `godemos`). This is used as a metadata tag on the Config page. |
| **`GMCS_OVERRIDE_PATH`** | *None* | **(Development Only)** An absolute path to a directory containing configuration overrides. If a file exists in this path (e.g., `config/about_content.json`), the app will prioritize it over the local version. |
| **`API_BASE_URL`** | `http://localhost:{PORT}` | The base URL for the application's backend APIs. |
| **`PORT`** | `8080` | The port the application server listens on. |
| **`SERVICE_ACCOUNT_EMAIL`** | *None* | The email of the service account used for authentication, if applicable. |
| **`GA_MEASUREMENT_ID`** | *None* | Google Analytics Measurement ID for tracking user interactions. |
| **`REQUIRE_AUTHENTICATED_USER`** | `true` outside local/dev/test, otherwise `false` | Reject non-health requests that do not include a trusted upstream identity header. Set this to `true` behind Netskope NPA/oauth2-proxy or IAP. |
| **`AUTH_EMAIL_HEADERS`** | IAP + oauth2-proxy/Netskope defaults | Comma-separated trusted request headers to inspect for the authenticated user email. Defaults: `X-Goog-Authenticated-User-Email`, `X-Auth-Request-Email`, `X-Forwarded-Email`, `X-Email`, `X-Authenticated-User`. |

## 🔐 App sign-in (optional, `AUTH_MODE=session`)

Turns on the studio's own sign-in page (`/login`), with admin and user roles and a Users page at `/admin/users` (open it from the avatar menu). Leave `AUTH_MODE` unset to keep IAP (deployed) or the local mock identity.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`AUTH_MODE`** | *unset* | Set to `session` to use the app's sign-in. Any other value is ignored; IAP/local still come from `APP_ENV`. |
| **`SESSION_SECRET`** | *None* (required outside local) | Random key that signs the session cookie, at least 32 characters. The app refuses to start without it outside local dev. Keep it in Secret Manager. Changing it signs everyone out. |
| **`SESSION_TTL_HOURS`** | `12` | How long a sign-in lasts. |
| **`BOOTSTRAP_ADMIN_EMAIL`** | *None* | Email of the first admin. Only used when there is no active admin yet. |
| **`BOOTSTRAP_ADMIN_PASSWORD`** | *None* | That admin's first password (at least 10 characters). Keep it in Secret Manager and change it after the first sign-in. |
| **`SUPER_ADMIN_EMAIL`** | *None* | The owner account. Admins can't change, disable or reset another admin; only this email can. |
| **`USER_STORE`** | `file` in local envs, else `firestore` | Where users are kept: Firestore collection `studio_users` (in `GENMEDIA_FIREBASE_DB`), or a JSON file for local dev. |
| **`USER_STORE_PATH`** | `.local/users.json` | The JSON file for `USER_STORE=file` (gitignored). |

## 🧠 Gemini Models (Text & Multimodal)
Controls which versions of the Gemini models are used for various tasks.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`MODEL_ID`** | `gemini-4-neon` | The primary Gemini model used for general text and reasoning tasks throughout the app. |
| **`GEMINI_LOCATION`** | `global` | Region for Gemini 3.x model calls. Gemini 3.x is served only from the `global` endpoint (and the us/eu multi-regions), so this is kept separate from `LOCATION`. |
| **`GEMINI_TTS_LOCATION`** | `global` | Region for Gemini text-to-speech (TTS) model calls. |
| **`GEMINI_IMAGE_GEN_MODEL`** | *(unset)* | Pins the default image model (`gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image` or `gemini-3-pro-image`). Unset, every mode starts on the newest cost-effective model: the newest standard-tier model with a known price (today Nano Banana 2.1). |
| **`MODEL_CATALOG_REFRESH`** | `on` | Once a day the app checks which models the project can use, adds new ones in known families once their price is confirmed and hides retired ones (see System details > Model list). `off` turns the check off. It is always off in demo mode. |
| **`DEFAULT_VOICE_MODEL`** | *(unset)* | Pins the default voice model, such as `gemini-2.5-pro-tts`. Unset, the newest cost-effective one is used (today Gemini 3.8 Flash TTS). |
| **`GEMINI_IMAGE_GEN_LOCATION`** | `global` | The region for the Gemini Image Generation API. |
| **`GEMINI_AUDIO_ANALYSIS_MODEL_ID`** | `gemini-4-neon` | The model used specifically for analyzing audio content. |
| **`GEMINI_WRITERS_WORKSHOP_MODELS`** | `gemini-4-neon,gemini-4-argon,gemini-3.8-flash` | Comma-separated models offered in the Gemini Writers Workshop model picker. |
| **`GEMINI_WRITERS_WORKSHOP_MODEL_ID`** | `gemini-4-neon` | The model preselected in the Gemini Writers Workshop picker (added to the picker if not listed in `GEMINI_WRITERS_WORKSHOP_MODELS`). |
| **`GEMINI_STORYBOARDER_NARRATIVE_MODELS`** | `gemini-4-neon,gemini-3.8-flash,gemini-4-argon,gemini-3.5-flash-lite` | Comma-separated models offered in the Storyboarder "Narrative Writer Model" picker. |
| **`GEMINI_STORYBOARDER_NARRATIVE_MODEL_ID`** | `gemini-4-neon` | The model preselected in the Storyboarder Narrative Writer picker (added to the picker if not listed in `GEMINI_STORYBOARDER_NARRATIVE_MODELS`). |
| **`GEMINI_CRITIQUE_MODEL_ID`** | `gemini-4-neon` | The specific model used for the Imagen critique functionality. |
| **`GEMINI_CRITIQUE_LOCATION`** | `global` | The region for the Gemini image critique model. |
| **`CHARACTER_CONSISTENCY_GEMINI_MODEL`** | `MODEL_ID` | The model used for Character Consistency tasks. |
| **`CHARACTER_CONSISTENCY_GEMINI_LOCATION`** | `global` | The region for the Character Consistency Gemini model. |

## 🎙️ Live voice agent
The "Talk to the studio" call: a Gemini Live session (held by the server at `/api/live`) that makes images and videos in the background and moves around the app. See `docs/LIVE_AGENT_PLAN.md`.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`LIVE_AGENT_ENABLED`** | `true` | Shows the call button and opens `/api/live`. Set `false` to hide the feature. |
| **`LIVE_MODEL`** | `gemini-3.8-live` | Gemini Live model on Gemini Enterprise Agent Platform. |
| **`LIVE_LOCATION`** | `us-central1` | Region for the Live model. |
| **`LIVE_VOICE`** | `Aoede` | The agent's voice (a Gemini Live prebuilt voice name). |
| **`LIVE_AVATAR`** | `Kira` | The Live Avatar preset shown when "Avatar" is on in the call dock. Empty hides the switch. |
| **`LIVE_AVATAR_VOICE`** | `Aoede` | The Live Avatar's voice (a prebuilt voice name). Pick one that matches the avatar. |
| **`LIVE_ASYNC_TOOLS`** | `true` | Job tools are `NON_BLOCKING` and their results arrive at the next pause (`WHEN_IDLE`). Set `false` for Live models that only support blocking tools; results then arrive as text updates. |
| **`LIVE_AGENT_OFFLINE`** | `false` | Use the typed offline agent (no model) instead of Gemini Live. Add `?live=offline` to a page URL to try it for one call. |

## 🎞️ Gemini Omni (Video Generation & Editing)
Configuration for the Gemini Omni Flash multimodal video interaction model.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`DEFAULT_OMNI_MODEL_NAME`** | `gemini-omni-1.2-flash` | The fallback model identifier for Gemini Omni when starting a session. |
| **`OMNI_LOCATION`** | `global` | Region for the Gemini Omni API endpoint. |
| **`OMNI_MODEL_ID`** | `gemini-omni-1.2-flash` | Defined in config but not read by the Omni page; the preselected model comes from `DEFAULT_OMNI_MODEL_NAME`. |
| **`OMNI_PROJECT_ID`** | `PROJECT_ID` | Allows using a different GCP project for Gemini Omni quota if needed. |
| **`OMNI_TIMEOUT_MS`** | `600000` | Client-side HTTP timeout in milliseconds (default 10 minutes) for long-running video generation and editing requests. |

## 🎥 Veo (Video Generation)
Gemini Omni is the default video model on every page (Video Studio, Storyboarder, Shop the Look, Motion Portraits, Retro Games, Character Consistency, the Library's extend dialog and the Live agent). Veo stays available behind these settings; the `VEO_*` model ids below are used only when a Veo model is chosen.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`SHOW_VEO_MODELS`** | `false` | Set `true` to list Veo models in the video model pickers again. A `?veo_model=` deep link to a Veo model works either way. |
| **`DEFAULT_VEO_MODEL_NAME`** | *(unset)* | Pins the default video model for every page (the name is kept so existing deploys still work). Unset, the newest cost-effective model is used (today Gemini Omni 1.2 Flash). A `veo-*` name, such as `veo-3.1-fast-generate-001`, makes Veo the default again. |
| **`CHARACTER_CONSISTENCY_VEO_MODEL`** | `gemini-omni-1.2-flash` | Video model for the Character Consistency workflow. A `veo-*` name switches it back to Veo. |
| **`VEO_LOCATION`** | `us-central1` | Region for GA Veo API calls. |
| **`PREVIEW_LOCATION`** | `global` | Region for Preview Veo API calls (models with "preview" in their name). |
| **`VEO_MODEL_ID`** | `veo-3.1-fast-generate-001` | The standard Veo model version. |
| **`VEO_PROJECT_ID`** | `PROJECT_ID` | Allows using a different project for Veo quota if needed. |
| **`VEO_EXP_MODEL_ID`** | `veo-3.1-generate-001` | The experimental/newer Veo model version. |
| **`VEO_EXP_FAST_MODEL_ID`** | `veo-3.1-fast-generate-001` | The faster, lower-latency experimental Veo model. |
| **`VEO_EXP_PROJECT_ID`** | `PROJECT_ID` | Project ID for experimental Veo models. |

## 🎨 Imagen (Image Generation & Editing)
Settings for Imagen models, including specialized versions for editing and product shots.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`IMAGEN_GENERATED_SUBFOLDER`** | `generated_images` | Subfolder in the GCS bucket where generated images are saved. |
| **`IMAGEN_EDITED_SUBFOLDER`** | `edited_images` | Subfolder for images resulting from editing operations. |

## 🛍️ Virtual Try-On (VTO)
Specific configuration for the Virtual Try-On feature.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`VTO_LOCATION`** | `us-central1` | Region for the VTO API. |
| **`VTO_MODEL_ID`** | `virtual-try-on-001` | The specific VTO model version. |
| **`GENMEDIA_VTO_MODEL_COLLECTION_NAME`** | `genmedia-vto-model` | Firestore collection for VTO model data. |
| **`GENMEDIA_VTO_CATALOG_COLLECTION_NAME`** | `genmedia-vto-catalog` | Firestore collection for VTO product catalog data. |



## 🔄 Object Rotation
Specific configuration for the Object Rotation workflow.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`OBJECT_ROTATION_VIDEO_MODEL`** | `gemini-omni-1.2-flash` | The video model used for 360-degree rotation videos. A `gemini-omni-*` name uses Gemini Omni reference-to-video; a `veo-*` name (for example `veo-3.1-generate-001`) uses Veo. |
| **`OBJECT_ROTATION_IMAGE_MODEL`** | `gemini-nano-banana-2.1` | The specific Gemini image model used for generating multi-angle views. |

## 🛋️ Interior Design
Specific configuration for the Interior Design workflow.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`INTERIOR_DESIGN_VIDEO_MODEL`** | `gemini-omni-1.2-flash` | The video model used for 3D walkthrough video segments. A `gemini-omni-*` name uses Gemini Omni image-to-video; a `veo-*` name (for example `veo-3.1-lite-generate-001`) uses Veo. |
| **`INTERIOR_DESIGN_IMAGE_MODEL`** | `gemini-nano-banana-2.1` | The specific Gemini image model used for floor plan to 3D and styled images. |
| **`INTERIOR_DESIGN_VIDEO_DURATION`** | `6` | The duration in seconds for each generated video segment. |

## 🎬 Film Studio
Sets hold a story's characters (with their voices), locations, props and style, and can be reused across stories. The other `STORY_*` settings are listed in `src/config/default.py`.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`STORY_SETS_COLLECTION_NAME`** | `story_sets` | Firestore collection for saved sets. Each set is owner-only; the list query filters on `owner` alone and sorts in the app, so no composite index is needed. |
| **`STORY_MAX_CLIP_REFERENCES`** | `6` | Most reference images sent with one clip when a story uses a set (storyboard frame, cast faces and fronts, location plate, props). The video model's own `max_reference_images` also caps it, so the lower of the two wins. When over the cap, props are dropped first, then extra character views. |
| **`STORY_MAX_SCENE_SECONDS`** | `30` | Longest scene. Up to the video model's single-clip limit (15 s for Gemini Omni 1.2 Flash) a scene is one clip; a longer scene is that clip plus extension turns in the same Omni thread (3 to 10 s each), joined into one clip. Omni extends up to 30 s in all. |
| **`STORY_SCENARIO_MODEL_ID`** | `MODEL_ID` (`gemini-4-neon`) | Gemini model that writes the Film Studio scenario and its cast, casts older stories on the Set step, rewrites scenes and plans fixes. |
| **`STORY_LIVE_SETTINGS_MODEL`** | `gemini-3.5-flash-lite` | Small Gemini model that reads the film settings (length, scenes, aspect ratio, language, style, who speaks) out of the idea each time typing pauses on the Create step, after a free rules pass. Empty turns the live model off (the rules pass still runs). |
| **`STORY_MAX_SCENES`** | `120` | Maximum number of shots allowed in one film (supports 10–15+ minute multi-sequence films). |
| **`STORY_MAX_FILM_SECONDS`** | `900` | Maximum target/planned film length in seconds (default 15 minutes). |
| **`STORY_SEQUENCE_THRESHOLD_SCENES`** | `10` | Scene count threshold above which scenario generation switches to two-stage hierarchical `Act -> Sequence -> Shot` expansion. |
| **`STORY_VIDEO_MODEL`** | `gemini-omni-1.2-flash` | Default Film Studio video engine (`gemini-omni-1.2-flash`, `3.1-fast`, `3.1`, or `hybrid` routing spoken/>8s shots to Omni and short B-roll to Veo). |
| **`STORY_AUDIO_OVERLAP_SECONDS`** | `0.18` | Ambient L-cut overlap window across visual cuts to prevent silence dips. |
| **`STORY_MUSIC_LOOP_CROSSFADE`** | `2.5` | Equal-power cosine/sine crossfade duration in seconds when looping shorter music tracks across multi-minute films. |
| **`STORY_COLOR_MATCH`** | `true` | Applies subtle boundary luminance matching (`compute_boundary_eq`) across `bridge` joins during timeline rendering. |

## 🎵 Lyria (Music Generation)
Configuration for the Lyria music generation model.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`LYRIA_LOCATION`** | `us-central1` | Region for Lyria API calls. |
| **`LYRIA_MODEL_VERSION`** | `lyria-002` | The Lyria 2 endpoint id (used only when Lyria 2 is picked; Lyria 3 uses the Interactions API). |
| **`LYRIA_DEFAULT_MODEL`** | *(unset)* | Pins the default music model: `3-clip-preview` (Lyria 3 Clip), `3-pro-preview` (Lyria 3 Pro) or `2` (Lyria 2). Unset, the newest cost-effective one is used (today Lyria 3 Clip). |
| **`LYRIA_PROJECT_ID`** | `PROJECT_ID` | Project ID for Lyria quota. |

## 💾 Storage & Database (Firebase/GCS)
Defines where data and media assets are stored.

| Variable | Default | Description |
| :--- | :--- | :--- |
| **`GENMEDIA_FIREBASE_DB`** | `(default)` | The Firestore database ID. |
| **`GENMEDIA_COLLECTION_NAME`** | `genmedia` | The main Firestore collection for storing generation metadata. |
| **`SESSIONS_COLLECTION_NAME`** | `sessions` | Firestore collection for user session data. |
| **`GENMEDIA_BUCKET`** | `{PROJECT_ID}-assets` | The primary GCS bucket for storing generated media. |
| **`VIDEO_BUCKET`** | `{GENMEDIA_BUCKET}/videos` | Specific bucket/path for video files. |
| **`IMAGE_BUCKET`** | `{GENMEDIA_BUCKET}/images` | Specific bucket/path for image files. |
| **`MEDIA_BUCKET`** | `{GENMEDIA_BUCKET}` | Used by Lyria and potentially other legacy components. |
| **`GCS_ASSETS_BUCKET`** | *None* | Bucket for static assets used in the "About" page. |

## ⚙️ Application Logic
| Variable | Default | Description |
| :--- | :--- | :--- |
| **`LIBRARY_MEDIA_PER_PAGE`** | `15` | Controls how many items appear per page in the media library. |
| **`USE_MEDIA_PROXY`** | `true` | If `true`, media URLs are proxied through the app's `/media` route. If `false` and `SERVICE_ACCOUNT_EMAIL` is set, media URLs are cached V4 signed `storage.googleapis.com` URLs (50 minute cache, 60 minute validity) signed by that service account, which needs `roles/iam.serviceAccountTokenCreator` on itself; this works for users who cannot be granted bucket access, such as cross-tenant IAP users. If `false` without a service account, plain `storage.cloud.google.com` links are used. |
| **`SHARED_LIBRARY`** | `true` | If `true`, any authenticated user can open items from the Library's "All Users" view in the detail viewer (read-only). If `false`, Library reads are owner-only and the "All Users" toggle is hidden. Edit, overwrite and delete are always owner-only regardless of this setting. |

## 📦 Build Metadata
The application can display detailed build information on the **Config** page. This is populated from an optional JSON file:

*   **File Path**: `config/build.json` (or via `GMCS_OVERRIDE_PATH`)
*   **Format**:
    ```json
    {
      "commit": "a1b2c3d",
      "date": "2026-01-13 14:30:00"
    }
    ```
*   If present, these values populate the `BUILD_COMMIT` and `BUILD_DATE` fields in the application state.

## 🏗️ Terraform Configuration & Deployment

When deploying this application using Terraform (via `main.tf`), not all environment variables are exposed for configuration. The Terraform setup manages a specific subset of variables, primarily those related to infrastructure and core model IDs.

### 1. Variables Controllable via `variables.tf`
These variables are exposed in `variables.tf` and directly map to environment variables in the Cloud Run service. You can customize these by setting the corresponding Terraform variable during deployment.

| Terraform Variable | Maps to App Env Var | Default in Terraform |
| :--- | :--- | :--- |
| `project_id` | `PROJECT_ID` | *(Required)* |
| `region` | `LOCATION` | `us-central1` |
| `model_id` | `MODEL_ID` | `gemini-4-neon` |
| `gemini_audio_analysis_model_id` | `GEMINI_AUDIO_ANALYSIS_MODEL_ID` | `gemini-4-neon` |
| `gemini_critique_model_id` | `GEMINI_CRITIQUE_MODEL_ID` | `gemini-4-neon` |
| `gemini_critique_location` | `GEMINI_CRITIQUE_LOCATION` | `global` |
| `character_consistency_gemini_location` | `CHARACTER_CONSISTENCY_GEMINI_LOCATION` | `global` |
| `veo_model_id` | `VEO_MODEL_ID` | `veo-3.1-fast-generate-001` |
| `veo_location` | `VEO_LOCATION` | `region` |
| `veo_exp_model_id` | `VEO_EXP_MODEL_ID` | `veo-3.1-generate-001` |
| `lyria_model_id` | `LYRIA_MODEL_VERSION` | `lyria-002` |
| `edit_images_enabled` | `EDIT_IMAGES_ENABLED` | `true` |

### 2. Variables Automatically Managed by Terraform
These variables are computed within `main.tf` based on the resources Terraform creates (e.g., bucket names, service account emails). You generally **cannot** change these via `variables.tf` as they ensure the application correctly connects to the provisioned infrastructure.

| App Env Var | Source in `main.tf` | Value Logic |
| :--- | :--- | :--- |
| `GENMEDIA_BUCKET` | `local.asset_bucket_name` | `creative-studio-{project_id}-assets` |
| `VIDEO_BUCKET` | `local.asset_bucket_name` | Same as above |
| `MEDIA_BUCKET` | `local.asset_bucket_name` | Same as above |
| `IMAGE_BUCKET` | `local.asset_bucket_name` | Same as above |
| `GCS_ASSETS_BUCKET` | `local.asset_bucket_name` | Same as above |
| `GENMEDIA_FIREBASE_DB` | Resource Attribute | Name of the created Firestore DB |
| `SERVICE_ACCOUNT_EMAIL`| Resource Attribute | Email of the created Service Account |
| `LYRIA_PROJECT_ID` | `var.project_id` | Forces Lyria to use the main project ID |

### 3. Variables NOT Set by Terraform (Using Python Defaults)
The following variables are **not** explicitly set in the `main.tf` configuration. This means the application will use the **default values defined in `config/default.py`** when deployed via Terraform.

*   **Gemini Models:** `GEMINI_IMAGE_GEN_MODEL` (defaults to Nano Banana 2.1 `gemini-nano-banana-2.1`), `GEMINI_IMAGE_GEN_LOCATION`, `GEMINI_AUDIO_ANALYSIS_MODEL_ID`
*   **Gemini Omni:** `DEFAULT_OMNI_MODEL_NAME`, `OMNI_LOCATION`, `OMNI_MODEL_ID`, `OMNI_PROJECT_ID`, `OMNI_TIMEOUT_MS`
*   **Veo:** `SHOW_VEO_MODELS`, `DEFAULT_VEO_MODEL_NAME`, `CHARACTER_CONSISTENCY_VEO_MODEL`, `PREVIEW_LOCATION`, `VEO_PROJECT_ID`, `VEO_EXP_FAST_MODEL_ID`, `VEO_EXP_PROJECT_ID`
*   **VTO (Virtual Try-On):** `VTO_LOCATION`, `VTO_MODEL_ID`, `GENMEDIA_VTO_*` collection names.
*   **Imagen:** `MODEL_IMAGEN_PRODUCT_RECONTEXT`, `IMAGEN_GENERATED_SUBFOLDER`, `IMAGEN_EDITED_SUBFOLDER`
*   **Interior Design:** `INTERIOR_DESIGN_VIDEO_MODEL`, `INTERIOR_DESIGN_IMAGE_MODEL`, `INTERIOR_DESIGN_VIDEO_DURATION`
*   **Object Rotation:** `OBJECT_ROTATION_VIDEO_MODEL`, `OBJECT_ROTATION_IMAGE_MODEL`
*   **App Logic:** `APP_ENV`, `API_BASE_URL`, `GA_MEASUREMENT_ID`, `LIBRARY_MEDIA_PER_PAGE`, `USE_MEDIA_PROXY`, `SHARED_LIBRARY`
*   **Auth:** `REQUIRE_AUTHENTICATED_USER`, `AUTH_EMAIL_HEADERS`
*   **Collections:** `GENMEDIA_COLLECTION_NAME`, `SESSIONS_COLLECTION_NAME`

### 🛠️ How to Deploy with Custom Values
To change a variable from **Group 3** (e.g., `GEMINI_IMAGE_GEN_MODEL`) when deploying with Terraform:

1.  **Modify `variables.tf`:** Add a new variable definition.
    ```hcl
    variable "gemini_image_model" {
      description = "Model ID for Gemini Image Generation"
      type        = string
      default     = "gemini-3-pro-image"
    }
    ```
2.  **Modify `main.tf`:** Update the `locals` block to include the new environment variable mapping.
    ```hcl
    locals {
      creative_studio_env_vars = {
        # ... existing vars ...
        GEMINI_IMAGE_GEN_MODEL = var.gemini_image_model
      }
    }
    ```
