# DhyanApp Bot Agents - Documentation

Technical documentation for the DhyanApp bot engagement system.

## Documents

| Document | Description |
|----------|-------------|
| [System Architecture](./system-architecture.md) | High-level architecture, components, and data flow |
| [Post Creation Workflow](./post-creation-workflow.md) | How bot posts and quotes are generated and published |
| [Liking Workflow](./liking-workflow.md) | How bots like posts (both bot-generated and user posts) |
| [Commenting Workflow](./commenting-workflow.md) | How bots generate and post comments |
| [Bot Personas](./bot-personas.md) | Bot account configurations, personas, and rotation |
| [Firestore Schema](./firestore-schema.md) | Database collections, documents, and field definitions |

## Quick Reference

- **Post generation**: dhyan-triggers beat (Mongo primary) -> `run_agent.py` -> Python script -> Firestore
- **Engagement (bot posts)**: Firestore trigger -> Cloud Functions -> Cloud Tasks -> likes/comments
- **Engagement (user posts)**: Local Python script (run manually) -> likes/comments
- **8 bot personas** rotating daily via round-robin
- **2 daily posts**: Quote at 00:30 IST, Content post at 12:30 IST
