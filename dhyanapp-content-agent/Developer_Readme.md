# DhyanApp Bot Content Agent - Developer Documentation

## Overview

This system automates content generation and engagement for DhyanApp, a spiritual meditation app. It consists of two main components:

1. **Scheduled generators** (this repo) - Generate daily posts and quotes; scheduled by dhyan-triggers Celery beat on the MongoDB replica-set primary
2. **Bot engagement** - Automatic likes/comments, now the dhyan-triggers `tasks/bot_engagement.py` Celery tasks (the Firebase Cloud Functions folder was removed; the diagram below shows the original design)

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                   DHYAN-TRIGGERS BEAT (Mongo primary)                       │
│                                                                             │
│  ┌─────────────────────┐       ┌─────────────────────┐                     │
│  │  persona-quote-bot  │       │  persona-post-bot   │                     │
│  │    (00:30 IST)      │       │    (12:30 IST)      │                     │
│  └──────────┬──────────┘       └──────────┬──────────┘                     │
│             │                             │                                 │
│             ▼                             ▼                                 │
│  ┌─────────────────────┐       ┌─────────────────────┐                     │
│  │persona_quote_gener- │       │persona_post_genera- │                     │
│  │     ator.py         │       │       tor.py        │                     │
│  └──────────┬──────────┘       └──────────┬──────────┘                     │
│             │                             │                                 │
│             └──────────────┬──────────────┘                                 │
│                            ▼                                                │
│                   ┌────────────────┐                                        │
│                   │   Firestore    │                                        │
│                   │ posts/{postId} │                                        │
│                   └────────┬───────┘                                        │
└────────────────────────────┼────────────────────────────────────────────────┘
                             │
                             │ Firestore Trigger
                             ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      FIREBASE CLOUD FUNCTIONS                               │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      onPostCreated (Firestore Trigger)               │   │
│  │                                                                      │   │
│  │  1. Detects new post in posts/{postId}                              │   │
│  │  2. Gets bot accounts from botConfig/accounts                        │   │
│  │  3. Excludes the poster from engagement                              │   │
│  │  4. Schedules likes via Cloud Tasks (5-min intervals)                │   │
│  │  5. Schedules 2 comments via Cloud Tasks (1-min, 16-min delays)     │   │
│  └──────────────────────────┬──────────────────────────────────────────┘   │
│                             │                                               │
│                             ▼                                               │
│                   ┌─────────────────┐                                       │
│                   │  Cloud Tasks    │                                       │
│                   │  Queue          │                                       │
│                   └────────┬────────┘                                       │
│                            │                                                │
│              ┌─────────────┴─────────────┐                                  │
│              ▼                           ▼                                  │
│  ┌─────────────────────┐     ┌─────────────────────┐                       │
│  │    processLike      │     │   processComment    │                       │
│  │  (HTTP endpoint)    │     │  (HTTP endpoint)    │                       │
│  │                     │     │                     │                       │
│  │ Adds like to post   │     │ 1. Analyzes post    │                       │
│  │ from bot account    │     │ 2. Gets GPT comment │                       │
│  └─────────────────────┘     │ 3. Adds to Firestore│                       │
│                              └─────────────────────┘                       │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Bot Accounts

The system uses 8 bot accounts, each with a unique spiritual persona:

| Bot Name | User ID | Persona | Languages |
|----------|---------|---------|-----------|
| **Dhyani** | `7es9AYnaW7afNtMeOBtXl8Z2ILF3` | Advaita Vedanta & Bhakti Yoga practitioner | Hindi, English |
| **Yogini** | `N7wdlwvkkWf4ruDSArgPwxoDC493` | Tantric sadhika, Sri Vidya follower | Hindi, English |
| **Jagdish** | `C3mGbHqnzWhvCPpW4XItfl7cmvL2` | Vaishnava devotee, Krishna bhakti | Hindi, English |
| **Vidur** | `OowZ26AOxPR63y0XR0Sm3eEdYfG3` | Epic storyteller (Mahabharata, Ramayana) | Hindi, English |
| **Rahul Dev** | `8tQFmQ6cmvbfZ756tcbRivd3J5y1` | Sant Parampara, Kabir follower | Hindi only |
| **Subhasish Sahani** | `d8QbuQ4S5Whf1VMnp9i4SQaOnep2` | Kriya Yoga practitioner | Hindi, English |
| **Sudhanjali Sahani** | `xvGsVZPmPtfeJJAPim0biICdwom1` | Ramana Maharshi follower, self-inquiry | Hindi, English |
| **Rajesh Ray** | `nZS5gEEmEMMGGmIp0t3Ks1qHTfM2` | Hindutva advocate, RSS philosophy | Hindi, English |

Bot account configuration is stored in:
- Local: `bot_accounts.json`
- Firestore: `botConfig/accounts`

---

## Component 1: Scheduled Generators (Post/Quote Generation)

### Schedule
dhyan-triggers Celery beat runs these only on the MongoDB replica-set primary
(`src/dhyan_triggers/host_jobs_registry.py`, `bot_*` jobs). Each run executes
`run_agent.py <agent-id> <script> [args]` in this repo's `.venv`; `run_agent.py`
checks enablement (Mongo `bot_config` / `_id: "agents_enabled"`) and then runs
the generator. View, run or pause the jobs at Creator Tools `/cron-jobs`.

| Time (IST) | Job | Command |
|------------|-----|---------|
| 00:30 | `bot_persona_quotes` | `run_agent.py persona-quote-bot persona_quote_generator.py --run-now --single --no-engagement` |
| 12:30 | `bot_persona_posts` | `run_agent.py persona-post-bot persona_post_generator.py --run-now --single --no-engagement` |

### Post Generation Flow

1. **Bot Selection**: Uses round-robin rotation stored in Mongo `bot_config` (`persona_post_rotation_state` / `persona_quote_rotation_state`, see `bot_state.py`)
2. **Content Generation**:
   - Searches web for authentic quotes/teachings using SerperDev API
   - Falls back to AI-generated content if search fails
   - Generates persona-specific commentary using GPT-4o-mini
3. **Image Generation**:
   - Creates background image via dhyanapp-services API
   - Adds text overlay with quote and attribution
4. **Publishing**:
   - Uploads image to Firebase Storage
   - Creates post document in Firestore `posts` collection

### Key Files

| File | Purpose |
|------|---------|
| `persona_quote_generator.py` | Generates daily quote posts |
| `persona_post_generator.py` | Generates daily content posts |
| `firestore_service.py` | Firestore connection and operations |
| `bot_accounts.json` | Bot account configurations |
| `bot_state.py` | Rotation state + per-day claims in Mongo `bot_config` |
| `run_agent.py` | Enablement check, then runs the generator (called by beat) |

### Command Line Options

```bash
# Generate single quote (production)
python persona_quote_generator.py --run-now --single --no-engagement

# Generate quote with engagement (testing)
python persona_quote_generator.py --run-now --single

# Preview without posting
python persona_quote_generator.py --preview

# Generate for specific account
python persona_quote_generator.py --account dhyani --run-now
```

---

## Component 2: Bot Engagement (Automatic Likes/Comments)

> The `cloud-functions/` folder has been removed. Engagement now runs as the
> dhyan-triggers `tasks/bot_engagement.py` Celery tasks, triggered on post
> insert. The function descriptions below record the original design.

### Cloud Functions

| Function | Trigger | Purpose |
|----------|---------|---------|
| `onPostCreated` | Firestore `posts/{postId}` created | Initiates engagement workflow |
| `processLike` | HTTP (via Cloud Tasks) | Adds like from a bot account |
| `processComment` | HTTP (via Cloud Tasks) | Generates and adds AI comment |

### Engagement Flow

```
New Post Created
      │
      ▼
onPostCreated triggers
      │
      ├── Get all bot accounts from Firestore
      │
      ├── Exclude the post creator from engagement
      │
      ├── Schedule LIKES via Cloud Tasks
      │   └── 7 bots × 5-minute intervals = 0, 5, 10, 15, 20, 25, 30 min
      │
      └── Schedule COMMENTS via Cloud Tasks
          ├── Bot 1: 1 minute delay
          └── Bot 2: 16 minute delay
```

### Like Processing (`processLike`)

1. Receives task from Cloud Tasks queue
2. Verifies post still exists and isn't deleted
3. Adds like document to `posts/{postId}/Likes/{botUserId}`
4. `handleLikeCreated` function increments `likeCount`

### Comment Processing (`processComment`)

1. Receives task from Cloud Tasks queue
2. Fetches post content and image
3. **Theme Check**: Analyzes if post is spiritual/religious themed
4. **Skip if not spiritual**: Returns without commenting
5. **GPT Web Search**: Performs up to 2 searches for relevant quotes/context
6. Analyzes image using GPT-4 Vision (if present)
7. Gets existing comments for context
8. Generates persona-appropriate comment (text prioritized over image)
9. Adds comment to `posts/{postId}/Comments/{commentId}`
10. `handleCommentCreated` function increments `commentCount`

### Comment Generation Features

The system generates comments that:
- **Only comment on spiritual/religious content** (skips other posts)
- Use **GPT web search** for relevant quotes and teachings
- **Prioritize text content** over image when generating comments
- Match the bot's persona and conversational style
- Reference teachings from the bot's spiritual tradition
- Are 10-40 words in length
- Don't repeat what other commenters have said
- Use Hindi or English based on bot's language settings
- Are thought-provoking with researched context

---

## Firestore Collections

### `posts/{postId}`
Main posts collection where bot-generated and user posts are stored.

```javascript
{
  content: "Post text...",
  createdBy: "userId",
  creatorName: "Bot Name",
  createdAt: 1234567890000,  // milliseconds
  imageUrl: "https://...",
  likeCount: 5,
  commentCount: 3,
  _botGenerated: true,  // Flag for bot posts
  // ... other fields
}
```

### `posts/{postId}/Likes/{userId}`
```javascript
{
  userId: "userId",
  timestamp: 1234567890000
}
```

### `posts/{postId}/Comments/{commentId}`
```javascript
{
  comment: "Comment text...",
  commentId: "timestamp+userId",
  createdBy: "userId",
  createdAt: 1234567890000,
  commentLikesCount: 0,
  repliedTo: null
}
```

### `botConfig/accounts`
Mirror of `bot_accounts.json` for cloud function access.

### `botState/rotation`
Tracks rotation state for post/quote generation.

### `config/secrets`
Stores API keys (OPENAI_API_KEY only - no longer needs SERPER_API_KEY for bot engagement)

---

## Deployment

### Scheduled Generators
Schedules live in dhyan-triggers (`host_jobs_registry.py`) and are shipped by
its deploy workflow; this repo only needs to be checked out with a `.venv` on
each host.

---

## Monitoring

### Run History
Each run's status and output tail are in Mongo `cron_job_runs`, shown on
Creator Tools `/cron-jobs`.

### Check Today's Posts
```bash
cd /home/admin/bot_agents/dhyanapp-content-agent
.venv/bin/python -c "
from firestore_service import get_firestore_service
from datetime import datetime, timezone

service = get_firestore_service()
posts = service.get_recent_quotes(10)
for p in posts:
    dt = datetime.fromtimestamp(p.get('createdAt', 0) / 1000)
    print(f\"{dt.strftime('%Y-%m-%d %H:%M')} - {p.get('creatorName')}: {p.get('content', '')[:50]}...\")
"
```

---

## Manual Operations

### Run Quote Generation Manually
```bash
cd dhyanapp-content-agent
.venv/bin/python run_agent.py persona-quote-bot persona_quote_generator.py --run-now --single --no-engagement
```

### Run Post Generation Manually
```bash
cd dhyanapp-content-agent
.venv/bin/python run_agent.py persona-post-bot persona_post_generator.py --run-now --single --no-engagement
```

### Sync Bot Accounts to Firestore
```bash
cd /home/admin/bot_agents/dhyanapp-content-agent
.venv/bin/python -c "
import json
from firestore_service import get_firestore_service

with open('bot_accounts.json') as f:
    data = json.load(f)

service = get_firestore_service()
service.db.collection('botConfig').document('accounts').set({'accounts': data['accounts']})
print('Bot accounts synced to Firestore')
"
```

---

## Troubleshooting

### Posts not being generated
1. Check the job on Creator Tools `/cron-jobs` (last run, output tail, paused?)
2. Check the agent is enabled in Mongo `bot_config` / `_id: "agents_enabled"`
3. Verify Firebase credentials: `cat firebase_credentials.json | head -5`
4. Run manually to see errors (see Manual Operations above)

### Engagement not working
1. Check the dhyan-triggers Celery worker logs (`tasks/bot_engagement.py`)
2. Check `botConfig/accounts` document exists in Firestore
3. Verify `config/secrets` has `OPENAI_API_KEY`
4. If post is not spiritual themed, comment will be skipped (check logs for "not spiritual themed")

### Bot account issues
1. Verify user IDs match in Firebase Auth
2. Check `bot_accounts.json` is in sync with Firestore `botConfig/accounts`
3. Ensure bot users exist in `users` collection

---

## Environment Variables

### Local `.env`
```
FIREBASE_CREDENTIALS_PATH=firebase_credentials.json
OPENAI_API_KEY=sk-...
SERPER_API_KEY=...
```

### Firestore `config/secrets`
```javascript
{
  OPENAI_API_KEY: "sk-...",
  SERPER_API_KEY: "...",
  SERVICES_PASSWORD: "..."
}
```

---

## Dependencies

### Python (Local)
- firebase-admin
- openai
- pillow
- requests
- python-dotenv

### Node.js (Cloud Functions)
- firebase-functions
- firebase-admin
- @google-cloud/tasks
- openai

---

*Last Updated: 2026-01-17*
