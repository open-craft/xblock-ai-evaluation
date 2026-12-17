## Introduction

This repository hosts several Open edX XBlocks, including:

1. **Short Answer with AI Evaluation**: This XBlock allows students to submit short answers, which are then evaluated with the help of a large language model (LLM).
2. **Coding with AI Evaluation**: This XBlock allows students to submit code in a text editor. The code is executed via a third-party API (currently using [Judge0](https://judge0.com/)), and both the code and its output are sent to an LLM for feedback.
3. **AI Eval Export (staff tool)**: This XBlock allows course staff to export learner conversations/sessions from supported AI Eval XBlocks as a CSV.

## Screeshots

| ![Short Answer with AI evaluation Xblock](docs/shortanswer-xblock.png) | ![Coding with AI evaluation Xblock](docs/coding-xblock.png) |
|-----------------------------------------------------------------------|----------------------------------------------------------------|
| ![Coding with AI evaluation Xblock HTML](docs/coding-xblock-ai-feedback.png) | ![Coding with AI evaluation Xblock AI feedback](docs/coding-xblock-html.png) |



## Setup

### Using Tutor

1. Add the following line to the `OPENEDX_EXTRA_PIP_REQUIREMENTS` in your Tutor `config.yml` file:
   ```yaml
   OPENEDX_EXTRA_PIP_REQUIREMENTS:
     - git+https://github.com/open-craft/xblock-ai-evaluation
   ```
   You can append  `@vX.Y.Z` to the URL to specify your desired version.

2. Launch Tutor.

3. In the Open edX platform, navigate to `Settings > Advanced Settings` and add `shortanswer_ai_eval` and `coding_ai_eval` to the `Advanced Module List`. If you want the export tool, also add `ai_eval_export`.

4. Add either XBlock using the `Advanced` button in the `Add New Component` section of Studio.

5. Configure the added Xblock and make sure to add correct API keys. You can format your question and prompts using [Markdown](https://marked.js.org/demo/).

### Export Tool (ai_eval_export)

The `ai_eval_export` XBlock is a preconfigured, staff-only tool for exporting learner conversation/session history from supported AI Eval XBlocks in a course.

- Enable it by adding `ai_eval_export` to the course `Advanced Module List`, then add it to a unit via the Studio “Advanced” component picker.
- It only works from the LMS (Studio/CMS uses different Celery queues), and it only renders for course staff.
- Clicking “Start export” generates a CSV and provides a download link when ready.
- The CSV includes a `Course Name` column (human-readable course title) and includes `Location` to identify the specific XBlock usage within the course. It also includes a `Timestamp` column with the stored ISO 8601 time of each message


### PDF transcript downloads

#### Configuration

Admins can optionally provide settings. Settings available:

- `PDF_HEADER_LOGO`: a url to a logo image to use in the header of the PDF transcripts. Defaults to `settings.FOOTER_OPENEDX_LOGO_IMAGE` if available.

Configure this in Django SiteConfiguration site values under the key `ai_eval`. For example:

```json
{
  "ai_eval": {
    "PDF_HEADER_LOGO": "https://picsum.photos/300/70"
  }
}
```

#### Fonts

For emoji support in PDFs, the LMS and CMS backend needs a system font that supports emoji. We suggest `fonts-noto-color-emoji`.

Also, the PDFs are designed to use the "Inter" font. If this font is not available, it will fall back to similar available fonts. However, for the full experience, `fonts-inter` can be installed on the LMS and CMS machines.

An example Tutor plugin to make the above fonts available:

```python
from tutor import hooks

hooks.Filters.ENV_PATCHES.add_item(
    (
        "openedx-dockerfile-minimal",
"""
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt update && apt install -y fonts-inter fonts-noto-color-emoji
"""
    )
)
```

### API Configuration

API keys are configured per model by the operator, never in Studio. The system checks:
1. **Site configuration**: Values can be set globally for all XBlocks using Open edX's Site Configuration.
   To configure values in Site Configuration, navigate to `Django admin > Site Configurations` and add the following keys:
   ```json
    {
        "ai_eval": {
             "GPT4O_API_KEY": "your-openai-api-key",
             "CLAUDE_SONNET_API_KEY": "your-anthropic-api-key",
             "LLAMA_API_URL": "https://your-llama-endpoint"
        }
    }
    ```
2. **Django settings**: Values can be defined in the Django settings.
   To configure in Django settings (e.g., in Tutor), add the following to your configuration:
   ```python
   XBLOCK_SETTINGS = {
       "ai_eval": {
           "GPT4O_API_KEY": "your-openai-api-key",
           "CLAUDE_SONNET_API_KEY": "your-anthropic-api-key",
           "LLAMA_API_URL": "https://your-llama-endpoint"
        }
    }
    ```

API URLs (`model_api_url`) can still be set per block in Studio; the block value wins over the settings above.

#### Note About API URLs

API URLs are only required and used with the LLAMA model (`ollama/llama2`). Other models use their standard endpoints and only require API keys.

#### Migrating from per-block API keys

Earlier versions let course authors type a model API key in Studio (`Chosen model API Key`). That key was stored in
the course content, so it leaked into course exports and was readable by anyone with Studio access. The field has been
removed and **any key stored on a block is now ignored**. Where a site or global key was already configured for the
model, nothing changes: that key always took precedence over the block's key.

If you used per-block keys:

1. Find the affected blocks. This lists every block that still stores a key, and whether its model has an
   operator-level key; it never prints or moves the key itself:
   ```bash
   ./manage.py cms ai_eval_list_block_api_keys [--course course-v1:Org+Course+Run ...]
   ```
   Rows marked `MISSING` will fail to get AI responses until you configure a key for that model.
2. Configure one key per model in Site Configuration or `XBLOCK_SETTINGS` (`<MODEL>_API_KEY`, see above).
   The global configuration holds a single key per model, so blocks that used different keys for the same model
   will all share the operator key.
3. Remove the stored keys from course content, so they stop appearing in new exports:
   ```bash
   ./manage.py cms ai_eval_list_block_api_keys --clear [--course course-v1:Org+Course+Run ...]
   ```
   Blocks that were published and had no other unpublished edits are republished. Blocks with pending author edits
   are left as drafts (publishing would push those edits live): the key stays in their published version until an
   author publishes them.
4. **Rotate every key that was entered in Studio**: it is still present in past exports and course history.

### Short Answer character limit

The Short Answer block limits learner input to 1000 characters by default. Operators can change
this with the `SHORTANSWER_CHARACTER_LIMIT` key in the same `ai_eval` namespace, via Site
Configuration or Django `XBLOCK_SETTINGS` (Site Configuration takes precedence):

```python
XBLOCK_SETTINGS = {
    "ai_eval": {
        "SHORTANSWER_CHARACTER_LIMIT": 2000,
    }
}
```

Caution: the whole conversation is re-sent to the model on every exchange, so a higher limit increases
per-request token usage (and cost) as well as the size of the stored conversation history.
Invalid or non-positive values are ignored with a logged warning, and the default of 1000 is used.

### Learner file uploads

Learners can attach documents to their messages in the Short Answer block and in both Coaching panes
(the workspace and the coach chat). Supported files are PDF (up to 4 MB and 10 pages) and TXT, MD
and CSV (up to 50 KB). PDFs are sent to the model as documents; text files are inlined in the prompt.
Uploads are off by default.

#### Turning uploads on

Uploads need all three of:

- the site switch `LEARNER_UPLOADS_ENABLED`, set by the operator;
- the author's **File Upload** setting on the component (in Coaching, separately for the Workspace and
  Coach Chat tabs). The **Max File Uploads** field next to it sets how many files a learner can upload
  per conversation (default 3);
- a model that can read PDFs. Uploads are never offered with the Custom LLM Service.

The operator can cap every **Max File Uploads** field with `MAX_FILE_UPLOADS_LIMIT` (default 5).
Both keys go in the `ai_eval` namespace, via Site Configuration or Django `XBLOCK_SETTINGS`
(Site Configuration takes precedence):

```python
XBLOCK_SETTINGS = {
    "ai_eval": {
        "LEARNER_UPLOADS_ENABLED": True,
        "MAX_FILE_UPLOADS_LIMIT": 4,
    }
}
```

While the site switch is off, Studio hides the upload fields. Invalid or non-positive
`MAX_FILE_UPLOADS_LIMIT` values are ignored with a logged warning.

#### Migrations

This package includes a Django app (`ai_eval`) with a database table for uploads, registered in both
the LMS and Studio. Run migrations whenever you install or upgrade it. Tutor does this on
`tutor local launch` and `tutor local do init`; otherwise run:

```bash
./manage.py lms migrate ai_eval
```

#### Storage

Uploaded files are stored with Django's storage API. They go to the named storage `ai_eval_uploads` if
you define it in `STORAGES`, and to the default storage otherwise. For example, to keep uploads in a
separate S3 bucket:

```python
STORAGES["ai_eval_uploads"] = {
    "BACKEND": "storages.backends.s3boto3.S3Storage",
    "OPTIONS": {"bucket_name": "my-ai-eval-uploads"},
}
```

Files are stored under the learner's course-specific anonymous ID, never their username. Files that
were never sent are deleted when the learner removes them or resets the activity; files left unsent
for more than 24 hours are deleted the next time the learner uploads to that component. Sent files are
kept.
When a learner's account is retired, all of their files are deleted. The blocks don't offer any way to
download uploaded files: the CSV export and the PDF transcript only list filenames.

Each file's storage path includes a random ID that only the learner who uploaded it can see, so
learners can't reach each other's files. The files are otherwise as private as the storage they're in.
In many deployments the default storage is publicly readable (for example, Tutor's MinIO bucket, which
is public for forum uploads), so anyone who has a file's full path can open it. If uploads must not be
reachable that way, point `ai_eval_uploads` at a private storage.

#### Proxy body limits

Each file is uploaded to the LMS in a single request, so every proxy in front of the LMS must accept
request bodies of at least 5 MB on the upload handler.

Tutor's Caddy limits LMS request bodies to 4,000,000 bytes, which is just under the 4 MB (4 x 1024 x 1024
bytes) PDF limit, so the largest PDFs fail until you raise it. To raise it for the upload handler only, add this patch in a Tutor plugin, for example
`$(tutor plugins printroot)/ai-eval-upload-size.yml`:

```yaml
name: ai-eval-upload-size
version: 0.1.0
patches:
  caddyfile-lms: |
    handle_path /courses/*/xblock/*/handler/upload_file {
        request_body {
            max_size 5MB
        }
    }
```

Then enable it and apply it:

```bash
tutor plugins enable ai-eval-upload-size
tutor config save
tutor local restart caddy
```

On Kubernetes, restart the Caddy deployment instead. Every other LMS path keeps the 4 MB limit. Caddy
counts a megabyte as 1,000,000 bytes, so `5MB` covers the 4 MB PDF limit.

If you use a different proxy, or another proxy sits in front of Caddy, raise its limit for the same
path, for example nginx's `client_max_body_size` or an ingress's
`nginx.ingress.kubernetes.io/proxy-body-size` annotation.

#### Things to know

- The contents of uploaded files are sent to the configured LLM provider.
- Uploaded files are not scanned for viruses. If you need scanning, it is up to the operator to add it
  (for example, at the storage level).
- Cost: every attached file is re-sent to the model with each later message in its pane. The coach
  chat has no turn limit, so its files can be re-sent many times. `MAX_FILE_UPLOADS_LIMIT` caps how many
  files each pane can hold.

### JSON import/export

The **Short Answer** and **Coaching** Studio editors can expose a **JSON** tab that lets authors 
download the current component data, edit it externally, and upload it back. Uploaded data is 
validated before it is saved, and validation errors are shown in the editor.

The feature is opt-in. Enable it in the `ai_eval` XBlock settings namespace:

```python
XBLOCK_SETTINGS = {
    "ai_eval": {
        "enable_json_editing": True,
    }
}
```

The Studio editor reads this setting, so add it to the CMS settings. In Tutor, you can do
this with a plugin that patches `openedx-cms-common-settings`:

```python
from tutor import hooks

hooks.Filters.ENV_PATCHES.add_item(
    (
        "openedx-cms-common-settings",
        """
XBLOCK_SETTINGS.setdefault("ai_eval", {})
XBLOCK_SETTINGS["ai_eval"]["enable_json_editing"] = True
""",
    )
)
```

When the setting is on, the Studio editor shows a **JSON** tab where authors can:

- **Download component data**: save the block's current data as a JSON file. This includes
  edits that are not saved yet.
- **Upload a JSON file**: replace the block's data with the contents of the file. The file
  is validated before it is saved. If it does not match, the editor lists the errors and
  the fields they apply to, and nothing is saved.


### Choosing which AI models are available

When authoring an AI Eval XBlock, the author selects an AI model from a dropdown of built-in models.
An administrator can change which model is offered, and keep activities working when a provider retires a model,
using **Site Configuration** (`Django admin > SiteConfigurations`) under the `ai_eval` namespace.

#### Override the model offered for a slot

Set `<SLOT>_MODEL` to the model id you want the dropdown to offer for that slot. The available
slots and their default models are:

| Site Configuration key | Default model        |
| ---------------------- | -------------------- |
| `GPT4O_MODEL`          | `gpt-4o`             |
| `GPT4O_MINI_MODEL`     | `gpt-4o-mini`        |
| `GEMINI_PRO_MODEL`     | `gemini/gemini-pro`  |
| `CLAUDE_SONNET_MODEL`  | `claude-sonnet-4-6`  |
| `LLAMA_MODEL`          | `ollama/llama2`      |

Only add the slots you want to change; the others keep their defaults. For example, to offer a
newer Claude model:

```json
{
  "ai_eval": {
    "CLAUDE_SONNET_MODEL": "claude-sonnet-4-7"
  }
}
```

Authors editing an activity will then see `claude-sonnet-4-7` in the model dropdown.

#### Configure replacements for deprecated models

When a provider retires a model, activities already configured with that model id would stop
working. To redirect them to a replacement without editing each course, set `DEPRECATED_MODELS`
to a mapping of `retired model id` → `replacement model id`. It is applied automatically at
runtime, so existing activities keep working:

```json
{
  "ai_eval": {
    "DEPRECATED_MODELS": {
      "claude-sonnet-4-20250514": "claude-sonnet-4-6"
    }
  }
}
```

Usually you set both together — point the slot at the new model and redirect the old id to it:

```json
{
  "ai_eval": {
    "CLAUDE_SONNET_MODEL": "claude-sonnet-4-7",
    "DEPRECATED_MODELS": { "claude-sonnet-4-6": "claude-sonnet-4-7" }
  }
}
```

### Custom LLM Service (advanced)

The XBlocks can optionally route all LLM interactions through a custom LLM service instead of the default provider.
To enable a custom service, configure the following **Site Configuration** keys under the `ai_eval` namespace:

```json
{
  "ai_eval": {
    "USE_CUSTOM_LLM_SERVICE": true,
    "CUSTOM_LLM_MODELS_URL": "https://your-custom-service/models",
    "CUSTOM_LLM_COMPLETIONS_URL": "https://your-custom-service/completions",
    "CUSTOM_LLM_TOKEN_URL": "https://your-custom-service/oauth/token"
  }
}
```

Additionally, set your client credentials in Django settings (e.g. via Tutor config):

```python
CUSTOM_LLM_CLIENT_ID = "your-client-id"
CUSTOM_LLM_CLIENT_SECRET = "your-client-secret"
```

Your custom service must implement the expected OAuth2 client‑credentials flow and provide JSON endpoints
for listing models, obtaining completions, and fetching tokens as used by `CustomLLMService`.

#### Optional provider threads (conversation IDs)

For deployments using a custom LLM service, you can enable provider‑side threads to cache context between turns. This is optional and disabled by default. When enabled, the LMS/XBlock remains the canonical chat history as that ensures vendor flexibility and continuity; provider threads are treated as a cache.

- Site configuration (under `ai_eval`):
  - `PROVIDER_SUPPORTS_THREADS`: boolean, default `false`. When `true`, `CustomLLMService` attempts to reuse a provider conversation ID.
- XBlock user state (managed automatically):
  - `thread_map`: a dictionary mapping `tag -> conversation_id`, where `tag = provider:model:prompt_hash`. This allows multiple concurrent provider threads per learner per XBlock, one per distinct prompt/model context.

Reset clears `thread_map`. If a provider ignores threads, behavior remains stateless.

Compatibility and fallback
- Not all vendors/models support `conversation_id`. The default service path (via LiteLLM chat completions) does not use provider threads; calls remain stateless.
- If threads are unsupported or ignored by a provider, the code still works and behaves statelessly.
- With a custom provider that supports threads, the first turn sends full context and later turns send only the latest user input along with the cached `conversation_id`.

### Custom Code Execution Service (advanced)

The Coding XBlock can route code execution to a third‑party service instead of Judge0. The service is expected to be asynchronous, exposing a submit endpoint that returns a submission identifier, and a results endpoint that returns the execution result when available. Configure this via Django settings:

```python
# e.g., in Tutor's extra settings
AI_EVAL_CODE_EXECUTION_BACKEND = {
    'backend': 'custom',
    'custom_config': {
        'submit_endpoint': 'https://code-exec.example.com/api/submit',
        'results_endpoint': 'https://code-exec.example.com/api/results/{submission_id}',
        'languages_endpoint': 'https://code-exec.example.com/api/languages',
        'api_key': 'example-key',
        # For Bearer tokens (default): Authorization: Bearer <token>
        'auth_header_name': 'Authorization',
        'auth_scheme': 'Bearer',
        # Networking
        'timeout': 30,
    },
}
```

Header examples
- Bearer (default): `Authorization: Bearer <API_KEY>` (use `auth_header_name='Authorization'`, `auth_scheme='Bearer'`)
- Vendor header without scheme: `X-API-Key: <API_KEY>` (use `auth_header_name='X-API-Key'`, `auth_scheme=''`)

Notes
- Asynchronous model: `submit_endpoint` should return an identifier (e.g., `submission_id` or `id`) that is later used to poll `results_endpoint`.
- `results_endpoint` must include `{submission_id}` and return execution status and outputs when ready.
- `languages_endpoint` is called during initialization to verify supported languages.
- To use self-hosted Judge0, set `backend='judge0'`.
  - If `AI_EVAL_CODE_EXECUTION_BACKEND` is defined, provide `judge0_config.api_key` in Django settings.
  - If `AI_EVAL_CODE_EXECUTION_BACKEND` is not defined, the per-XBlock `Judge0 API Key` field is used.
  - Optionally set `judge0_config.base_url`; otherwise the default RapidAPI endpoint is used.
- Studio disables the per-XBlock `Judge0 API Key` field when
  `AI_EVAL_CODE_EXECUTION_BACKEND.backend='judge0'` and
  `judge0_config.api_key` is provided in runtime settings.

Example Judge0 configuration
```python
# Self-hosted Judge0 API key and base URL come from Django settings
AI_EVAL_CODE_EXECUTION_BACKEND = {
    'backend': 'judge0',
    'judge0_config': {
        'api_key': 'your-judge0-api-key',
        'base_url': 'https://judge0-ce.p.rapidapi.com',
    },
}
```

## Dependencies
- [Judge0 API](https://judge0.com/)
- [Monaco editor](https://github.com/microsoft/monaco-editor)
- [LiteLLM](https://github.com/BerriAI/litellm)
